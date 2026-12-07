"""Orkestrasi alur generate soal, render PNG otomatis, revalidasi, regenerate, dan ekspor."""

from __future__ import annotations

import io
import logging
import time
import zipfile
from pathlib import Path
from typing import Any

from flask import current_app

from backend.core.difficulty import (
    DEFAULT_DIFFICULTY_WEIGHTS,
    assign_difficulties,
    calculate_difficulty_score,
    compute_target_composition,
    sort_by_difficulty_and_order,
)
from backend.core.image_renderer import (
    BG_COLOR_CREAM,
    DEFAULT_ICON_COLOR_MODE,
    DEFAULT_PASTEL_COLORS,
    ImageRenderError,
    render_rebus_card,
)
from backend.core.normalizer import (
    count_letters,
    count_words,
    normalize_answer_display,
    normalize_for_comparison,
    slugify_filename,
)
from backend.core.rebus_solver import solve_rebus
from backend.core.text_builder import (
    build_explanation,
    build_neutral_visual_description,
)
from backend.core.validator import (
    validate_draft,
    validate_package_composition,
    validate_plain_icons_quota,
)
from backend.extensions import db
from backend.models import Draft, ExistingQuestion, GenerationJob, Icon, Package, Setting
from backend.services.admin import (
    serialize_questions_csv,
    serialize_questions_json,
)
from backend.services.llm.base import LLMError, LLMProvider
from backend.services.llm.factory import (
    get_gemini_fallback_order,
    get_llm_provider,
    list_comparison_models,
)
from backend.services.puzzles_sql_loader import (
    get_puzzles_sql_answers,
    get_puzzles_sql_norms,
)
from backend.services.usage_service import record_llm_usage_summary

logger = logging.getLogger(__name__)
PROJECT_ROOT = Path(__file__).resolve().parents[2]


def get_runtime_settings() -> dict[str, Any]:
    """Ambil pengaturan aktif dari tabel settings dengan fallback nilai bawaan."""
    rows = {s.kunci: s.nilai for s in Setting.query.all()}
    env_provider = str(current_app.config.get("LLM_PROVIDER", "mock")).strip().lower()
    fallback_order = get_gemini_fallback_order(current_app.config)
    configured_gemini_model = (
        str(
            rows.get("gemini_model")
            or current_app.config.get("GEMINI_MODEL")
            or "auto"
        ).strip()
        or "auto"
    )
    rate_limit_enabled_raw = rows.get("rate_limit_enabled")
    rate_limit_enabled = (
        True if rate_limit_enabled_raw is None else bool(rate_limit_enabled_raw)
    )
    active_model = (
        ("Auto (Fallback)" if configured_gemini_model.lower() == "auto" else configured_gemini_model)
        if env_provider == "gemini"
        else str(current_app.config.get("ANTHROPIC_MODEL", ""))
        if env_provider == "anthropic"
        else "mock-deterministic-v1"
    )
    available_gemini_models: list[str] = ["auto"]
    for m in [
        *fallback_order,
        "gemini-3.8-flash",
        "gemini-3.5-flash-lite",
        "gemini-3.6-flash",
        "gemini-2.0-flash",
        "gemini-3.1-flash-lite",
        "gemini-2.5-flash",
    ]:
        if m and m not in available_gemini_models:
            available_gemini_models.append(m)

    return {
        "bobot_skor": rows.get("bobot_skor") or dict(DEFAULT_DIFFICULTY_WEIGHTS),
        "warna_pastel": rows.get("warna_pastel") or list(DEFAULT_PASTEL_COLORS),
        "mode_netral": bool(rows.get("mode_netral", True)),
        "gaya_warna_ikon": str(rows.get("gaya_warna_ikon") or DEFAULT_ICON_COLOR_MODE),
        "kesulitan_diizinkan": rows.get("kesulitan_diizinkan")
        or ["Mudah", "Sedang", "Sulit"],
        "gemini_model": configured_gemini_model,
        "gemini_available_models": available_gemini_models,
        "gemini_fallback_order": fallback_order,
        "llm_provider": env_provider,
        "llm_model": active_model,
        "rate_limit_enabled": rate_limit_enabled,
        "rate_limit_max": int(current_app.config.get("GENERATE_RATE_LIMIT_MAX", 10)),
        "rate_limit_window_seconds": int(
            current_app.config.get("GENERATE_RATE_LIMIT_WINDOW_SECONDS", 60)
        ),
        "token_budget": int(current_app.config.get("TOKEN_BUDGET", 1_000_000)),
        "comparison_models": list_comparison_models(current_app.config),
    }


def load_icon_catalog() -> tuple[list[dict[str, Any]], dict[int, dict[str, Any]]]:
    icons = [ic.to_dict() for ic in Icon.query.order_by(Icon.id).all()]
    by_id = {ic["id"]: ic for ic in icons}
    return icons, by_id


def _image_render_dirs() -> tuple[Path, Path, Path]:
    images_dir = Path(
        current_app.config.get(
            "GENERATED_IMAGES_DIR",
            str(PROJECT_ROOT / "backend" / "data" / "generated_images"),
        )
    )
    cache_dir = Path(
        current_app.config.get(
            "TWEMOJI_CACHE_DIR", str(PROJECT_ROOT / "assets" / "twemoji_cache")
        )
    )
    font_path = Path(
        current_app.config.get(
            "FONT_POPPINS_BOLD_PATH",
            str(PROJECT_ROOT / "assets" / "fonts" / "Poppins-Bold.ttf"),
        )
    )
    return images_dir, cache_dir, font_path


def render_draft_image_if_eligible(
    draft: Draft,
    *,
    icons_by_id: dict[int, dict[str, Any]] | None = None,
    pastel_colors: list[str] | None = None,
    bg_color: str | None = None,
    icon_color_mode: str | None = None,
) -> Path | None:
    """Render PNG 980x780 (kotak 2x2) bila susunan 3-4 sel terverifikasi cocok."""
    if draft.gambar_status == "gambar_manual":
        draft.gambar_path = None
        return None

    rebus = draft.rebus or []
    job_style = (
        getattr(draft.job, "gaya_komposisi", None)
        if getattr(draft, "job", None) is not None
        else None
    )
    is_single_full = job_style == "satu_gambar" or len(rebus) == 1
    if is_single_full:
        if len(rebus) != 1:
            draft.gambar_path = None
            return None
    elif not (3 <= len(rebus) <= 4):
        draft.gambar_path = None
        return None

    if icons_by_id is None:
        _, icons_by_id = load_icon_catalog()

    icons_by_hex = {
        str(ic.get("kode_hex", "")).strip().lower(): ic
        for ic in icons_by_id.values()
    }
    chosen_bg = bg_color or draft.warna_latar or BG_COLOR_CREAM
    chosen_color_mode = icon_color_mode or get_runtime_settings()["gaya_warna_ikon"]

    images_dir, cache_dir, font_path = _image_render_dirs()
    filename = f"draft_{draft.id}_{slugify_filename(draft.jawaban_utama or 'soal')}"
    out_path = images_dir / f"job_{draft.job_id}" / filename

    try:
        render_rebus_card(
            rebus,
            icons_by_id,
            out_path,
            jawaban_utama=draft.jawaban_utama,
            bg_color=chosen_bg,
            cache_dir=cache_dir,
            font_path=font_path,
            icons_by_hex=icons_by_hex,
            icon_color_mode=chosen_color_mode,
            layout_style="satu_gambar" if is_single_full else "grid_2x2",
        )
        draft.gambar_path = str(out_path)
        draft.warna_latar = chosen_bg
        return out_path
    except ImageRenderError as exc:
        logger.warning(
            "Gambar tidak dibuat untuk draft #%s (%s): %s",
            draft.id,
            draft.jawaban_utama,
            exc,
        )
        draft.gambar_path = None
        return None


def cycle_draft_background(
    draft: Draft, requested_color: str | None = None
) -> tuple[Draft, str]:
    """Ubah warna latar pastel draf (ke warna spesifik atau warna berikutnya di palet) lalu render ulang PNG."""
    runtime = get_runtime_settings()
    palette = runtime["warna_pastel"] or list(DEFAULT_PASTEL_COLORS)

    if requested_color and requested_color.strip().startswith("#"):
        next_color = requested_color.strip().upper()
    else:
        current = (draft.warna_latar or "").upper()
        upper_palette = [c.upper() for c in palette]
        if current in upper_palette:
            idx = (upper_palette.index(current) + 1) % len(upper_palette)
            next_color = upper_palette[idx]
        else:
            next_color = upper_palette[0]

    draft.warna_latar = next_color
    render_draft_image_if_eligible(
        draft, pastel_colors=palette, bg_color=next_color
    )
    db.session.commit()
    return draft, next_color


def _prepare_rebus_and_materials(
    *,
    jawaban_raw: str,
    bahasa: str,
    icons: list[dict[str, Any]],
    icons_by_id: dict[int, dict[str, Any]],
    runtime_settings: dict[str, Any],
    excluded_hexes: set[str] | None = None,
    gaya_komposisi: str = "campuran",
    target_difficulty: str | None = None,
) -> dict[str, Any]:
    """Susun rebus deterministik, bahan deskripsi netral, bahan penjelasan, dan skor (tanpa panggil LLM)."""
    jawaban_utama = normalize_answer_display(jawaban_raw)
    neutral_mode = runtime_settings["mode_netral"]
    bobot_skor = runtime_settings["bobot_skor"]

    rebus: list[dict[str, Any]] = []
    icons_by_hex = {
        str(ic.get("kode_hex", "")).strip().lower(): ic
        for ic in icons_by_id.values()
    }
    lang_clean = (bahasa or "id").strip().lower()
    solver_lang = "mix" if lang_clean == "mix" else ("en" if lang_clean == "en" else "id")
    text_lang = "en" if lang_clean == "en" else "id"
    candidates = solve_rebus(
        jawaban_utama,
        icons,
        max_candidates=5,
        weights=bobot_skor,
        allow_ambiguous=(target_difficulty == "Sulit"),
        language=solver_lang,
        excluded_hexes=excluded_hexes,
        composition_style=gaya_komposisi,
        target_difficulty=target_difficulty,
    )
    if candidates:
        rebus = candidates[0]["rebus"]
        gambar_status = "otomatis"
        deskripsi_bahan = build_neutral_visual_description(
            rebus,
            icons_by_id=icons_by_id,
            icons_by_hex=icons_by_hex,
            language=text_lang,
            neutral_mode=neutral_mode,
        )
        penjelasan_bahan = build_explanation(
            rebus,
            jawaban_utama,
            icons_by_id=icons_by_id,
            icons_by_hex=icons_by_hex,
            language=text_lang,
        )
    else:
        gambar_status = "butuh_susunan_manual"
        deskripsi_bahan = ""
        penjelasan_bahan = ""

    skor = calculate_difficulty_score(
        rebus,
        jawaban_utama,
        icons_by_id=icons_by_id,
        icons_by_hex=icons_by_hex,
        weights=bobot_skor,
    )
    return {
        "jawaban_utama": jawaban_utama,
        "rebus": rebus,
        "gambar_status": gambar_status,
        "deskripsi_bahan": deskripsi_bahan,
        "penjelasan_bahan": penjelasan_bahan,
        "kesulitan_skor": skor,
    }


def _build_single_draft_payload(
    *,
    jawaban_raw: str,
    bahasa: str,
    catatan: str,
    icons: list[dict[str, Any]],
    icons_by_id: dict[int, dict[str, Any]],
    runtime_settings: dict[str, Any],
    llm: LLMProvider,
) -> dict[str, Any]:
    """Susun satu draf soal lengkap (rebus deterministik, deskripsi netral, teks AI, skor)."""
    prep = _prepare_rebus_and_materials(
        jawaban_raw=jawaban_raw,
        bahasa=bahasa,
        icons=icons,
        icons_by_id=icons_by_id,
        runtime_settings=runtime_settings,
    )
    texts = llm.write_question_texts(
        jawaban_utama=prep["jawaban_utama"],
        rebus=prep["rebus"],
        deskripsi_bahan=prep["deskripsi_bahan"],
        penjelasan_bahan=prep["penjelasan_bahan"],
        bahasa=bahasa,
        neutral_mode=runtime_settings["mode_netral"],
        catatan=catatan,
    )

    return {
        "jawaban_utama": prep["jawaban_utama"],
        "rebus": prep["rebus"],
        "gambar_status": prep["gambar_status"],
        "gambar_path": None,
        "deskripsi_visual": texts["deskripsi_visual"] or prep["deskripsi_bahan"],
        "petunjuk": texts["petunjuk"],
        "penjelasan": texts["penjelasan"] or prep["penjelasan_bahan"],
        "varian_jawaban": [],
        "kesulitan_skor": prep["kesulitan_skor"],
    }


def _collect_existing_norms() -> set[str]:
    db_norms = {
        row[0] for row in db.session.query(ExistingQuestion.jawaban_norm).all() if row[0]
    }
    return db_norms | get_puzzles_sql_norms()


def _merge_avoid_answers(*answer_groups: list[str]) -> list[str]:
    merged: list[str] = []
    seen: set[str] = set()
    for group in answer_groups:
        for ans in group:
            text = str(ans or "").strip()
            norm = normalize_for_comparison(text)
            if text and norm and norm not in seen:
                seen.add(norm)
                merged.append(text)
    return merged


def _collect_other_job_draft_norms(exclude_job_id: int | None = None) -> set[str]:
    query = db.session.query(Draft.jawaban_utama)
    if exclude_job_id is not None:
        query = query.filter(Draft.job_id != exclude_job_id)
    return {normalize_for_comparison(row[0]) for row in query.all() if row[0]}


def revalidate_job_drafts(
    job: GenerationJob,
    *,
    reassign_difficulty: bool = True,
    renumber_by_level: bool | None = None,
) -> dict[str, Any]:
    """Hitung ulang skor, pemetaan kesulitan per Bab, penomoran #1..#N per Bab sesuai level, dan validator 7 aturan."""
    package = job.paket
    runtime_settings = get_runtime_settings()
    _, icons_by_id = load_icon_catalog()
    bobot_skor = runtime_settings["bobot_skor"]
    neutral_mode = runtime_settings["mode_netral"]

    drafts = Draft.query.filter_by(job_id=job.id).order_by(Draft.bab, Draft.urutan, Draft.id).all()

    base_comp = job.komposisi or package.komposisi
    target_comp = compute_target_composition(
        len(drafts),
        base_composition=base_comp,
        allowed_levels=package.kesulitan_diizinkan,
    )

    # Hitung ulang skor kesulitan tiap draf dan kelompokkan per Bab
    icons_by_hex = {
        str(ic.get("kode_hex", "")).strip().lower(): ic
        for ic in icons_by_id.values()
    }
    by_bab: dict[int, list[Draft]] = {}
    for d in drafts:
        d.kesulitan_skor = calculate_difficulty_score(
            d.rebus or [],
            d.jawaban_utama,
            icons_by_id=icons_by_id,
            icons_by_hex=icons_by_hex,
            weights=bobot_skor,
        )
        by_bab.setdefault(d.bab or 1, []).append(d)

    # Pemetaan kesulitan dijalankan PER BAB (mengikuti komposisi custom job jika disetel, atau komposisi paket)
    bab_base_comp = job.komposisi if job.komposisi else package.komposisi
    if reassign_difficulty and drafts:
        for bab_num, bab_drafts in sorted(by_bab.items()):
            bab_target = compute_target_composition(
                len(bab_drafts),
                base_composition=bab_base_comp,
                allowed_levels=package.kesulitan_diizinkan,
            )
            bab_dicts = [
                {
                    "id": d.id,
                    "urutan": d.urutan,
                    "kesulitan": d.kesulitan,
                    "kesulitan_skor": d.kesulitan_skor,
                    "kesulitan_manual": d.kesulitan_manual,
                }
                for d in bab_drafts
            ]
            assigned = assign_difficulties(
                bab_dicts,
                bab_target,
                allowed_levels=package.kesulitan_diizinkan,
            )
            assigned_by_id = {a["id"]: a["kesulitan"] for a in assigned}
            for d in bab_drafts:
                if not d.kesulitan_manual:
                    d.kesulitan = assigned_by_id.get(d.id, d.kesulitan)

    # Urutkan soal sesuai level (Mudah -> Sedang -> Sulit) dan nomori ulang #1..#N per Bab
    should_renumber = (
        reassign_difficulty if renumber_by_level is None else bool(renumber_by_level)
    )
    if should_renumber and drafts:
        allowed_order = package.kesulitan_diizinkan or ["Mudah", "Sedang", "Sulit"]
        level_rank = {lvl: idx for idx, lvl in enumerate(allowed_order)}
        for bab_num, bab_drafts in sorted(by_bab.items()):
            bab_drafts.sort(
                key=lambda d: (
                    level_rank.get(d.kesulitan, 99),
                    int(d.kesulitan_skor or 0),
                    int(d.urutan or 0),
                    int(d.id or 0),
                )
            )
            for pos, d in enumerate(bab_drafts, start=1):
                d.urutan = pos

    existing_norms = _collect_existing_norms()
    other_job_norms = _collect_other_job_draft_norms(exclude_job_id=job.id)

    layout_style = (
        "satu_gambar"
        if getattr(job, "gaya_komposisi", None) == "satu_gambar"
        else "grid_2x2"
    )
    for d in drafts:
        sibling_norms = {
            normalize_for_comparison(other.jawaban_utama)
            for other in drafts
            if other.id != d.id and other.jawaban_utama
        }
        all_other_draft_norms = other_job_norms | sibling_norms

        d.validasi = validate_draft(
            jawaban_utama=d.jawaban_utama,
            petunjuk=d.petunjuk,
            deskripsi_visual=d.deskripsi_visual,
            rebus=d.rebus or [],
            varian_jawaban=d.varian_jawaban or [],
            batas_huruf=package.batas_huruf,
            kata_min=package.kata_min,
            kata_maks=package.kata_maks,
            existing_norms=existing_norms,
            other_draft_norms=all_other_draft_norms,
            icons_by_id=icons_by_id,
            icons_by_hex=icons_by_hex,
            neutral_mode=neutral_mode,
            language=job.bahasa or package.bahasa_konten,
            gambar_status=d.gambar_status,
            penjelasan=d.penjelasan,
            kesulitan=d.kesulitan,
            layout_style="satu_gambar" if (layout_style == "satu_gambar" or len(d.rebus or []) == 1) else "grid_2x2",
        )

    db.session.commit()

    active_difficulties = [d.kesulitan for d in drafts if d.status != "ditolak"]
    comp_validation = validate_package_composition(active_difficulties, target_comp)
    approved_difficulties = [d.kesulitan for d in drafts if d.status == "disetujui"]
    approved_comp = validate_package_composition(approved_difficulties, target_comp)

    komposisi_per_bab: dict[str, dict[str, Any]] = {}
    for bab_num, bab_drafts in sorted(by_bab.items()):
        bab_target = compute_target_composition(
            len(bab_drafts),
            base_composition=bab_base_comp,
            allowed_levels=package.kesulitan_diizinkan,
        )
        bab_approved = [d.kesulitan for d in bab_drafts if d.status == "disetujui"]
        plain_quota = (
            {"status": "lolos", "pesan": "Mode satu gambar penuh aktif.", "jumlah_polos": 0}
            if layout_style == "satu_gambar"
            else validate_plain_icons_quota(
                [(d.rebus or [], d.kesulitan) for d in bab_drafts if d.status != "ditolak"]
            )
        )
        komposisi_per_bab[str(bab_num)] = {
            "bab": bab_num,
            "jumlah": len(bab_drafts),
            "disetujui": len(bab_approved),
            "target": bab_target,
            "komposisi_disetujui": validate_package_composition(bab_approved, bab_target),
            "kuota_polos": plain_quota,
        }

    return {
        "target_komposisi": target_comp,
        "komposisi_draf": comp_validation,
        "komposisi_disetujui": approved_comp,
        "komposisi_per_bab": komposisi_per_bab,
    }


def _merge_llm_usage(
    existing: dict[str, Any] | None, delta: dict[str, Any]
) -> dict[str, Any]:
    if not existing:
        return dict(delta)
    return {
        "provider": delta.get("provider") or existing.get("provider"),
        "model": delta.get("model") or existing.get("model"),
        "calls": int(existing.get("calls", 0)) + int(delta.get("calls", 0)),
        "input_tokens": int(existing.get("input_tokens", 0))
        + int(delta.get("input_tokens", 0)),
        "output_tokens": int(existing.get("output_tokens", 0))
        + int(delta.get("output_tokens", 0)),
        "total_tokens": int(existing.get("total_tokens", 0))
        + int(delta.get("total_tokens", 0)),
        "estimasi_biaya_usd": round(
            float(existing.get("estimasi_biaya_usd", 0.0))
            + float(delta.get("estimasi_biaya_usd", 0.0)),
            6,
        ),
    }


def _extract_rebus_hexes(rebus: list[dict[str, Any]] | None) -> set[str]:
    return {
        str(c.get("kode_hex", "")).strip().lower()
        for c in (rebus or [])
        if str(c.get("tipe", "")).strip().lower() == "ikon" and c.get("kode_hex")
    }


def _build_available_icon_words(
    icons: list[dict[str, Any]],
    bahasa: str,
    excluded_hexes: set[str],
) -> list[str]:
    lang_clean = (bahasa or "id").strip().lower()
    raw_words: set[str] = set()
    for ic in icons:
        if ic.get("ambigu"):
            continue
        hx = str(ic.get("kode_hex", "")).strip().lower()
        if hx in excluded_hexes:
            continue
        if lang_clean == "mix":
            w_id = normalize_for_comparison(
                str(ic.get("kata_utama") or ic.get("nama_id") or "")
            )
            w_en = normalize_for_comparison(str(ic.get("nama_en") or ""))
            if w_id:
                raw_words.add(w_id)
            if w_en:
                raw_words.add(w_en)
        elif lang_clean == "en":
            w_en = normalize_for_comparison(str(ic.get("nama_en") or ""))
            if w_en:
                raw_words.add(w_en)
        else:
            w_id = normalize_for_comparison(
                str(ic.get("kata_utama") or ic.get("nama_id") or "")
            )
            if w_id:
                raw_words.add(w_id)
    return sorted(raw_words)


def _collect_valid_candidates(
    *,
    package: Package,
    tema: str,
    jumlah: int,
    bahasa: str,
    catatan: str,
    avoid_answers: list[str],
    icons: list[dict[str, Any]],
    icons_by_id: dict[int, dict[str, Any]],
    runtime_settings: dict[str, Any],
    llm: LLMProvider,
    initial_excluded_hexes: set[str] | None = None,
    program_game: str = "universal",
    gaya_komposisi: str = "campuran",
    target_composition: dict[str, int] | None = None,
) -> list[dict[str, Any]]:
    """Minta kandidat dari LLM lalu saring secara deterministik (panjang huruf, jumlah kata, unik,
    bisa disusun rebus, dan TANPA pengulangan ikon antar soal dalam 1 volume/job).
    """
    used_job_hexes: set[str] = {
        h.strip().lower() for h in (initial_excluded_hexes or set()) if h
    }

    puzzles_sql_answers = get_puzzles_sql_answers()
    puzzles_sql_norms = get_puzzles_sql_norms()
    seen_norms: set[str] = {
        normalize_for_comparison(ans) for ans in avoid_answers if ans
    } | puzzles_sql_norms
    dynamic_avoid: list[str] = _merge_avoid_answers(avoid_answers, puzzles_sql_answers)

    accepted_solvable: list[dict[str, Any]] = []
    fallback_reused_icon: list[dict[str, Any]] = []
    fallback_valid_length: list[dict[str, Any]] = []
    fallback_any: list[dict[str, Any]] = []

    is_mock = getattr(llm, "provider_name", "") == "mock"
    max_rounds = 1 if is_mock else 4

    for round_idx in range(max_rounds):
        needed = jumlah - len(accepted_solvable)
        if needed <= 0:
            break

        available_icon_words = _build_available_icon_words(
            icons, bahasa, used_job_hexes
        )

        if is_mock:
            ask_count = min(27, needed + 7)
        elif round_idx == 0:
            ask_count = min(55, max(jumlah + 15, int(jumlah * 2.4)))
        else:
            ask_count = min(45, max(needed * 3, 14))

        round_note = catatan or ""
        if round_idx > 0:
            round_note = (
                f"{round_note}\n"
                f"PERHATIAN: Pastikan panjang <= {package.batas_huruf} huruf (idealnya 8-13 huruf) "
                "dan HANYA gunakan kata benda dari daftar ikon yang tersisa agar tidak ada ikon yang terulang."
            ).strip()

        try:
            proposed = llm.propose_answers(
                tema=tema,
                jumlah=ask_count,
                batas_huruf=package.batas_huruf,
                kata_min=package.kata_min,
                kata_maks=package.kata_maks,
                bahasa=bahasa,
                avoid_answers=dynamic_avoid,
                catatan=round_note,
                icon_words=available_icon_words,
                program_game=program_game,
                gaya_komposisi=gaya_komposisi,
                target_composition=target_composition,
            )
        except LLMError:
            if (
                accepted_solvable
                or fallback_reused_icon
                or fallback_valid_length
                or fallback_any
            ):
                logger.warning(
                    "Ronde tambahan kandidat #%d gagal; memakai %d kandidat yang sudah terkumpul.",
                    round_idx + 1,
                    len(accepted_solvable) + len(fallback_reused_icon),
                )
                break
            raise

        for item in proposed:
            raw_ans = str(item.get("jawaban_utama", "")).strip()
            jawaban_disp = normalize_answer_display(raw_ans)
            norm = normalize_for_comparison(jawaban_disp)
            if not norm or norm in seen_norms:
                continue

            seen_norms.add(norm)
            dynamic_avoid.append(jawaban_disp)

            huruf = count_letters(jawaban_disp)
            kata = count_words(jawaban_disp)
            length_ok = (
                huruf > 0
                and huruf <= package.batas_huruf
                and package.kata_min <= kata <= package.kata_maks
            )

            usulan_lvl = str(item.get("usulan_kesulitan") or "Mudah")
            sulit_only = bool(
                target_composition
                and int(target_composition.get("Sulit", 0) or 0) > 0
                and int(target_composition.get("Mudah", 0) or 0) == 0
                and int(target_composition.get("Sedang", 0) or 0) == 0
            )
            solver_diff = (
                "Sulit"
                if (sulit_only or usulan_lvl.strip().lower() == "sulit")
                else None
            )

            if length_ok:
                # 1. Prioritas utama: susun rebus HANYA dari ikon yang belum pernah dipakai di job ini
                prep = _prepare_rebus_and_materials(
                    jawaban_raw=jawaban_disp,
                    bahasa=bahasa,
                    icons=icons,
                    icons_by_id=icons_by_id,
                    runtime_settings=runtime_settings,
                    excluded_hexes=used_job_hexes,
                    gaya_komposisi=gaya_komposisi,
                    target_difficulty=solver_diff,
                )
                prep["usulan_kesulitan"] = usulan_lvl
                if prep["rebus"]:
                    used_job_hexes.update(_extract_rebus_hexes(prep["rebus"]))
                    accepted_solvable.append(prep)
                    if len(accepted_solvable) >= jumlah:
                        break
                else:
                    # Simpan cadangan bila memang butuh ikon ulang (hanya dipakai jika katalog habis)
                    prep_any_icon = _prepare_rebus_and_materials(
                        jawaban_raw=jawaban_disp,
                        bahasa=bahasa,
                        icons=icons,
                        icons_by_id=icons_by_id,
                        runtime_settings=runtime_settings,
                        excluded_hexes=None,
                        gaya_komposisi=gaya_komposisi,
                        target_difficulty=solver_diff,
                    )
                    prep_any_icon["usulan_kesulitan"] = prep["usulan_kesulitan"]
                    if prep_any_icon["rebus"]:
                        fallback_reused_icon.append(prep_any_icon)
                    else:
                        fallback_valid_length.append(prep)
            else:
                fallback_any.append(
                    {
                        "jawaban_utama": jawaban_disp,
                        "usulan_kesulitan": usulan_lvl,
                    }
                )

    result = list(accepted_solvable[:jumlah])
    if len(result) < jumlah and fallback_reused_icon:
        result.extend(fallback_reused_icon[: jumlah - len(result)])
    if len(result) < jumlah and fallback_valid_length:
        result.extend(fallback_valid_length[: jumlah - len(result)])
    if len(result) < jumlah and fallback_any:
        for raw_item in fallback_any[: jumlah - len(result)]:
            prep = _prepare_rebus_and_materials(
                jawaban_raw=raw_item["jawaban_utama"],
                bahasa=bahasa,
                icons=icons,
                icons_by_id=icons_by_id,
                runtime_settings=runtime_settings,
                excluded_hexes=used_job_hexes,
                gaya_komposisi=gaya_komposisi,
            )
            prep["usulan_kesulitan"] = raw_item["usulan_kesulitan"]
            result.append(prep)

    logger.info(
        "Penyaringan kandidat selesai: diminta=%d, ikon_unik=%d, total_ikon_terpakai=%d, fallback_ikon=%d, fallback_panjang=%d",
        jumlah,
        len(accepted_solvable),
        len(used_job_hexes),
        len(fallback_reused_icon),
        len(fallback_valid_length),
    )
    return result


def generate_job_with_drafts(
    *,
    package: Package,
    tema: str,
    jumlah: int,
    catatan: str,
    bahasa: str | None,
    komposisi_override: dict[str, int] | None,
    llm: LLMProvider,
    jumlah_bab: int = 1,
    nama_volume: str = "",
    gaya_warna_ikon: str | None = None,
    program_game: str = "universal",
    gaya_komposisi: str = "campuran",
) -> tuple[GenerationJob, dict[str, Any]]:
    """Alur lengkap generate (mendukung 1 Volume = N Bab x 10 soal & batch LLM hemat kuota)."""
    lang = (bahasa or package.bahasa_konten or "id").strip().lower()
    safe_bab = max(1, min(10, int(jumlah_bab or 1)))
    runtime_settings = get_runtime_settings()
    palette = runtime_settings["warna_pastel"] or list(DEFAULT_PASTEL_COLORS)
    icons, icons_by_id = load_icon_catalog()

    llm.reset_usage()
    logger.info(
        "Memulai generate job: paket=%s, volume='%s', tema='%s', jumlah=%d, bab=%d, bahasa=%s",
        package.nama,
        nama_volume,
        tema,
        jumlah,
        safe_bab,
        lang,
    )

    existing_answers = [
        row[0] for row in db.session.query(ExistingQuestion.jawaban).all()
    ]
    existing_drafts = [
        row[0]
        for row in db.session.query(Draft.jawaban_utama)
        .order_by(Draft.id.desc())
        .all()
    ]
    avoid_answers = _merge_avoid_answers(
        existing_drafts, existing_answers, get_puzzles_sql_answers()
    )

    target_comp = compute_target_composition(
        jumlah,
        base_composition=komposisi_override or package.komposisi,
        allowed_levels=package.kesulitan_diizinkan,
    )

    prepared_list = _collect_valid_candidates(
        package=package,
        tema=tema,
        jumlah=jumlah,
        bahasa=lang,
        catatan=catatan,
        avoid_answers=avoid_answers,
        icons=icons,
        icons_by_id=icons_by_id,
        runtime_settings=runtime_settings,
        llm=llm,
        program_game=program_game,
        gaya_komposisi=gaya_komposisi,
        target_composition=target_comp,
    )

    job = GenerationJob(
        paket_id=package.id,
        tema=tema,
        nama_volume=(nama_volume or "").strip(),
        jumlah=jumlah,
        jumlah_bab=safe_bab,
        catatan=catatan or "",
        bahasa=lang,
        program_game=program_game,
        gaya_komposisi=gaya_komposisi,
        komposisi=komposisi_override,
        status="selesai",
    )
    db.session.add(job)
    db.session.flush()

    # Pembagian bab untuk seluruh soal yang lolos penyaringan
    per_bab = max(1, (len(prepared_list) + safe_bab - 1) // safe_bab)
    for idx, prep in enumerate(prepared_list, start=1):
        bab_num = min(safe_bab, ((idx - 1) // per_bab) + 1)
        prep["urutan"] = idx
        prep["bab"] = bab_num

    # Panggil LLM secara batch per kelompok 10 soal (hemat RPM Free Tier Gemini!)
    texts_by_urutan: dict[int, dict[str, str]] = {}
    batch_size = 10
    for start in range(0, len(prepared_list), batch_size):
        chunk = prepared_list[start : start + batch_size]
        try:
            batch_res = llm.write_question_texts_batch(
                items=chunk,
                bahasa=lang,
                neutral_mode=runtime_settings["mode_netral"],
                catatan=catatan or "",
            )
            texts_by_urutan.update(batch_res)
        except LLMError as exc:
            logger.warning(
                "Batch teks LLM gagal (%s); beralih ke panggilan per soal.", exc
            )

    created_drafts: list[Draft] = []
    for prep in prepared_list:
        idx = prep["urutan"]
        texts = texts_by_urutan.get(idx)
        if not texts:
            texts = llm.write_question_texts(
                jawaban_utama=prep["jawaban_utama"],
                rebus=prep["rebus"],
                deskripsi_bahan=prep["deskripsi_bahan"],
                penjelasan_bahan=prep["penjelasan_bahan"],
                bahasa=lang,
                neutral_mode=runtime_settings["mode_netral"],
                catatan=catatan or "",
            )

        bg = BG_COLOR_CREAM
        draft = Draft(
            job_id=job.id,
            bab=prep["bab"],
            urutan=idx,
            jawaban_utama=prep["jawaban_utama"],
            deskripsi_visual=texts["deskripsi_visual"] or prep["deskripsi_bahan"],
            kesulitan=prep["usulan_kesulitan"],
            kesulitan_skor=prep["kesulitan_skor"],
            kesulitan_manual=False,
            varian_jawaban=[],
            petunjuk=texts["petunjuk"],
            penjelasan=texts["penjelasan"] or prep["penjelasan_bahan"],
            rebus=prep["rebus"],
            gambar_path=None,
            warna_latar=bg,
            gambar_status=prep["gambar_status"],
            validasi={},
            status="draf",
        )
        db.session.add(draft)
        created_drafts.append(draft)

    db.session.flush()

    chosen_icon_color = (
        gaya_warna_ikon or runtime_settings.get("gaya_warna_ikon") or DEFAULT_ICON_COLOR_MODE
    )
    for draft in created_drafts:
        render_draft_image_if_eligible(
            draft,
            icons_by_id=icons_by_id,
            pastel_colors=palette,
            icon_color_mode=chosen_icon_color,
        )

    job.llm_usage = llm.get_usage_summary()
    db.session.commit()
    summary = revalidate_job_drafts(job, reassign_difficulty=True, renumber_by_level=True)

    # Auto-repair otomatis bila ada draf dengan petunjuk bocor atau deskripsi netral bocor
    for _repair_round in range(2):
        leaked_payload = []
        fixed_desc = False
        for d in created_drafts:
            kebocoran = (d.validasi or {}).get("aturan", {}).get("kebocoran_teks", {})
            if kebocoran.get("status") != "gagal":
                continue
            alasan = " ".join(kebocoran.get("alasan") or [])
            # Bila deskripsi visual mode netral bocor karena AI mengubahnya, kembalikan ke bahan kode
            if "Deskripsi visual" in alasan and d.rebus:
                d.deskripsi_visual = build_neutral_visual_description(
                    d.rebus,
                    icons_by_id,
                    language="en" if lang == "en" else "id",
                    neutral_mode=runtime_settings["mode_netral"],
                )
                fixed_desc = True
            if "Petunjuk membocorkan" in alasan:
                forbidden = [
                    w
                    for w in d.jawaban_utama.replace("-", " ").split()
                    if len(w) >= 4
                ]
                leaked_payload.append(
                    {
                        "urutan": d.id,
                        "jawaban_utama": d.jawaban_utama,
                        "petunjuk_lama": d.petunjuk,
                        "kata_terlarang": forbidden,
                    }
                )

        if not leaked_payload and not fixed_desc:
            break

        if leaked_payload:
            try:
                repaired_map = llm.repair_leaked_hints(
                    leaked_items=leaked_payload, bahasa=lang
                )
                for d in created_drafts:
                    if d.id in repaired_map:
                        d.petunjuk = repaired_map[d.id]
                job.llm_usage = llm.get_usage_summary()
            except LLMError as exc:
                logger.warning("Auto-repair petunjuk bocor gagal: %s", exc)
                break

        db.session.commit()
        summary = revalidate_job_drafts(
            job, reassign_difficulty=False, renumber_by_level=False
        )

    record_llm_usage_summary(job.llm_usage)

    logger.info(
        "Job #%d selesai: %d draf (%d bab), panggilan LLM=%s, token=%s",
        job.id,
        len(created_drafts),
        safe_bab,
        job.llm_usage.get("calls"),
        job.llm_usage.get("total_tokens"),
    )
    return job, summary


def regenerate_single_draft(
    draft: Draft, llm: LLMProvider, catatan_tambahan: str = ""
) -> tuple[Draft, dict[str, Any]]:
    """Buat ulang satu soal sambil menghindari jawaban eksisting dan draf lain."""
    job = draft.job
    package = job.paket
    lang = job.bahasa or package.bahasa_konten or "id"
    runtime_settings = get_runtime_settings()
    palette = runtime_settings["warna_pastel"] or list(DEFAULT_PASTEL_COLORS)
    icons, icons_by_id = load_icon_catalog()

    llm.reset_usage()
    existing_answers = [
        row[0] for row in db.session.query(ExistingQuestion.jawaban).all()
    ]
    same_job_answers = [
        row[0]
        for row in db.session.query(Draft.jawaban_utama)
        .filter(Draft.job_id == job.id)
        .order_by(Draft.id.desc())
        .all()
    ]
    other_draft_answers = [
        row[0]
        for row in db.session.query(Draft.jawaban_utama)
        .filter(Draft.job_id != job.id)
        .order_by(Draft.id.desc())
        .all()
    ]
    avoid_answers = _merge_avoid_answers(
        same_job_answers,
        other_draft_answers,
        existing_answers,
        get_puzzles_sql_answers(),
    )

    catatan = job.catatan
    if catatan_tambahan:
        catatan = f"{catatan}\n{catatan_tambahan}".strip()

    sibling_hexes: set[str] = set()
    for other in job.drafts:
        if other.id != draft.id:
            sibling_hexes.update(_extract_rebus_hexes(other.rebus))

    candidates = _collect_valid_candidates(
        package=package,
        tema=job.tema,
        jumlah=1,
        bahasa=lang,
        catatan=catatan,
        avoid_answers=avoid_answers,
        icons=icons,
        icons_by_id=icons_by_id,
        runtime_settings=runtime_settings,
        llm=llm,
        initial_excluded_hexes=sibling_hexes,
    )
    if not candidates:
        raise LLMError("AI tidak menghasilkan kandidat pengganti yang baru.")

    prep = candidates[0]
    texts = llm.write_question_texts(
        jawaban_utama=prep["jawaban_utama"],
        rebus=prep["rebus"],
        deskripsi_bahan=prep["deskripsi_bahan"],
        penjelasan_bahan=prep["penjelasan_bahan"],
        bahasa=lang,
        neutral_mode=runtime_settings["mode_netral"],
        catatan=catatan,
    )

    draft.jawaban_utama = prep["jawaban_utama"]
    draft.rebus = prep["rebus"]
    draft.gambar_status = prep["gambar_status"]
    draft.gambar_path = None
    draft.deskripsi_visual = texts["deskripsi_visual"] or prep["deskripsi_bahan"]
    draft.petunjuk = texts["petunjuk"]
    draft.penjelasan = texts["penjelasan"] or prep["penjelasan_bahan"]
    draft.varian_jawaban = []
    draft.kesulitan_skor = prep["kesulitan_skor"]
    draft.kesulitan_manual = False
    draft.status = "draf"

    render_draft_image_if_eligible(
        draft, icons_by_id=icons_by_id, pastel_colors=palette
    )
    call_summary = llm.get_usage_summary()
    job.llm_usage = _merge_llm_usage(job.llm_usage, call_summary)

    db.session.commit()
    record_llm_usage_summary(call_summary)
    summary = revalidate_job_drafts(job, reassign_difficulty=True, renumber_by_level=True)
    return draft, summary


def move_draft_position(
    draft: Draft,
    *,
    direction: str | None = None,
    target_bab: int | None = None,
) -> tuple[Draft, dict[str, Any]]:
    """Pindahkan posisi soal (naik/turun urutan dalam bab atau pindah ke bab lain) dan rapikan nomor #1..#N per bab."""
    job = draft.job
    if not job:
        raise ValueError("Job untuk draf tidak ditemukan.")

    current_bab = int(draft.bab or 1)
    if target_bab is not None and int(target_bab) != current_bab:
        new_bab = max(1, min(10, int(target_bab)))
        if new_bab > (job.jumlah_bab or 1):
            job.jumlah_bab = new_bab
        draft.bab = new_bab
        draft.urutan = 9999
        db.session.commit()
        summary = revalidate_job_drafts(
            job, reassign_difficulty=False, renumber_by_level=True
        )
        db.session.refresh(draft)
        return draft, summary

    dir_clean = (direction or "").strip().lower()
    if dir_clean in ("up", "down"):
        siblings = (
            Draft.query.filter_by(job_id=job.id, bab=current_bab)
            .order_by(Draft.urutan, Draft.id)
            .all()
        )
        idx = next((i for i, d in enumerate(siblings) if d.id == draft.id), -1)
        if idx != -1:
            swap_idx = idx - 1 if dir_clean == "up" else idx + 1
            if 0 <= swap_idx < len(siblings):
                siblings[idx], siblings[swap_idx] = siblings[swap_idx], siblings[idx]
                for pos, d in enumerate(siblings, start=1):
                    d.urutan = pos
                db.session.commit()

    summary = revalidate_job_drafts(
        job, reassign_difficulty=False, renumber_by_level=False
    )
    db.session.refresh(draft)
    return draft, summary


def rerender_job_images(
    job: GenerationJob, *, icon_color_mode: str | None = None
) -> int:
    """Render ulang seluruh PNG kartu soal dalam satu job (mis. saat mengganti gaya warna ikon)."""
    _, icons_by_id = load_icon_catalog()
    runtime = get_runtime_settings()
    chosen_mode = icon_color_mode or runtime.get("gaya_warna_ikon") or DEFAULT_ICON_COLOR_MODE
    rendered_count = 0
    for draft in job.drafts:
        out = render_draft_image_if_eligible(
            draft,
            icons_by_id=icons_by_id,
            pastel_colors=runtime["warna_pastel"],
            icon_color_mode=chosen_mode,
        )
        if out is not None:
            rendered_count += 1
    db.session.commit()
    return rendered_count


def _sorted_approved_drafts(job: GenerationJob) -> list[Draft]:
    approved = [d for d in job.drafts if d.status == "disetujui"]
    sorted_items = sort_by_difficulty_and_order(
        [
            {"draft": d, "kesulitan": d.kesulitan, "urutan": d.urutan}
            for d in approved
        ],
        allowed_levels=job.paket.kesulitan_diizinkan if job.paket else None,
    )
    return [item["draft"] for item in sorted_items]


def get_sorted_approved_export_data(job: GenerationJob) -> list[dict[str, Any]]:
    """Ambil draf berstatus 'disetujui' terurut per tingkat kesulitan lalu urutan pembuatan."""
    return [d.to_export_dict() for d in _sorted_approved_drafts(job)]


def build_job_export_zip(
    job: GenerationJob, data_format: str = "json"
) -> bytes:
    """Bangun arsip ZIP berisi berkas JSON atau CSV + seluruh gambar PNG soal disetujui + ATTRIBUTION."""
    approved_drafts = _sorted_approved_drafts(job)
    export_items = [d.to_export_dict() for d in approved_drafts]
    _, icons_by_id = load_icon_catalog()
    palette = get_runtime_settings()["warna_pastel"]

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        if data_format == "csv":
            zf.writestr("soal_disetujui.csv", serialize_questions_csv(export_items))
        else:
            zf.writestr("soal_disetujui.json", serialize_questions_json(export_items))

        # Sertakan berkas atribusi Twemoji CC-BY 4.0
        attr_file = PROJECT_ROOT / "ATTRIBUTION"
        if attr_file.exists():
            zf.writestr("ATTRIBUTION.txt", attr_file.read_text(encoding="utf-8"))

        # Sertakan gambar PNG tiap soal disetujui
        used_names: set[str] = set()
        for draft, exp in zip(approved_drafts, export_items):
            if draft.gambar_status == "gambar_manual":
                continue

            img_path = Path(draft.gambar_path) if draft.gambar_path else None
            if not img_path or not img_path.exists():
                rendered = render_draft_image_if_eligible(
                    draft, icons_by_id=icons_by_id, pastel_colors=palette
                )
                if rendered:
                    db.session.commit()
                    img_path = rendered

            if img_path and img_path.exists():
                arc_name = exp.get("gambar") or slugify_filename(draft.jawaban_utama)
                # Pastikan nama unik di dalam folder images/
                if arc_name in used_names:
                    stem = Path(arc_name).stem
                    arc_name = f"{stem}_{draft.id}.png"
                used_names.add(arc_name)
                zf.write(img_path, arcname=f"images/{arc_name}")

    return buf.getvalue()


def compare_models_generate(
    *,
    models: list[str],
    package: Package,
    tema: str,
    jumlah: int,
    catatan: str,
    bahasa: str | None,
    komposisi_override: dict[str, int] | None,
    jumlah_bab: int = 1,
    program_game: str = "universal",
    gaya_komposisi: str = "campuran",
) -> dict[str, Any]:
    """Jalankan input yang sama ke beberapa model secara terisolasi (1 model gagal tidak menghentikan yang lain)."""
    lang = (bahasa or package.bahasa_konten or "id").strip().lower()
    safe_bab = max(1, min(10, int(jumlah_bab or 1)))
    runtime_settings = get_runtime_settings()
    icons, icons_by_id = load_icon_catalog()
    icons_by_hex = {
        str(ic.get("kode_hex", "")).strip().lower(): ic
        for ic in icons_by_id.values()
    }

    existing_answers = [
        row[0] for row in db.session.query(ExistingQuestion.jawaban).all()
    ]
    existing_drafts = [
        row[0]
        for row in db.session.query(Draft.jawaban_utama)
        .order_by(Draft.id.desc())
        .all()
    ]
    avoid_answers = _merge_avoid_answers(
        existing_drafts, existing_answers, get_puzzles_sql_answers()
    )
    existing_norms = _collect_existing_norms()
    other_job_norms = _collect_other_job_draft_norms()

    target_comp = compute_target_composition(
        jumlah,
        base_composition=komposisi_override or package.komposisi,
        allowed_levels=package.kesulitan_diizinkan,
    )
    bab_base_comp = komposisi_override or package.komposisi
    layout_style = "satu_gambar" if gaya_komposisi == "satu_gambar" else "grid_2x2"

    results: list[dict[str, Any]] = []
    for model_id in models:
        clean_model = str(model_id or "").strip()
        if not clean_model:
            continue
        t0 = time.perf_counter()
        try:
            llm = get_llm_provider(
                current_app.config,
                runtime_settings=runtime_settings,
                model_override=clean_model,
            )
            llm.reset_usage()
            prepared_list = _collect_valid_candidates(
                package=package,
                tema=tema,
                jumlah=jumlah,
                bahasa=lang,
                catatan=catatan,
                avoid_answers=avoid_answers,
                icons=icons,
                icons_by_id=icons_by_id,
                runtime_settings=runtime_settings,
                llm=llm,
                program_game=program_game,
                gaya_komposisi=gaya_komposisi,
                target_composition=target_comp,
            )

            per_bab = max(1, (len(prepared_list) + safe_bab - 1) // safe_bab) if prepared_list else 1
            for idx, prep in enumerate(prepared_list, start=1):
                prep["urutan"] = idx
                prep["bab"] = min(safe_bab, ((idx - 1) // per_bab) + 1)

            texts_by_urutan: dict[int, dict[str, str]] = {}
            for start in range(0, len(prepared_list), 10):
                chunk = prepared_list[start : start + 10]
                try:
                    texts_by_urutan.update(
                        llm.write_question_texts_batch(
                            items=chunk,
                            bahasa=lang,
                            neutral_mode=runtime_settings["mode_netral"],
                            catatan=catatan or "",
                        )
                    )
                except LLMError:
                    pass

            # Petakan kesulitan per bab & validasi tiap soal
            by_bab: dict[int, list[dict[str, Any]]] = {}
            for prep in prepared_list:
                by_bab.setdefault(prep["bab"], []).append(prep)

            drafts_out: list[dict[str, Any]] = []
            bab_check_errors: list[str] = []
            for bab_num, bab_items in sorted(by_bab.items()):
                bab_target = compute_target_composition(
                    len(bab_items),
                    base_composition=bab_base_comp,
                    allowed_levels=package.kesulitan_diizinkan,
                )
                assigned = assign_difficulties(
                    [dict(x) for x in bab_items],
                    bab_target,
                    allowed_levels=package.kesulitan_diizinkan,
                )
                bab_comp_check = validate_package_composition(
                    [a["kesulitan"] for a in assigned], bab_target
                )
                if not bab_comp_check.get("terpenuhi"):
                    bab_check_errors.append(
                        f"Bab {bab_num}: {bab_comp_check.get('pesan')}"
                    )

                for item in assigned:
                    idx = item["urutan"]
                    texts = texts_by_urutan.get(idx) or {}
                    petunjuk = texts.get("petunjuk") or "Petunjuk singkat soal tebak gambar."
                    penjelasan = texts.get("penjelasan") or item["penjelasan_bahan"]
                    deskripsi_visual = texts.get("deskripsi_visual") or item["deskripsi_bahan"]
                    val = validate_draft(
                        jawaban_utama=item["jawaban_utama"],
                        petunjuk=petunjuk,
                        deskripsi_visual=deskripsi_visual,
                        rebus=item["rebus"],
                        varian_jawaban=[],
                        batas_huruf=package.batas_huruf,
                        kata_min=package.kata_min,
                        kata_maks=package.kata_maks,
                        existing_norms=existing_norms,
                        other_draft_norms=other_job_norms,
                        icons_by_id=icons_by_id,
                        icons_by_hex=icons_by_hex,
                        neutral_mode=runtime_settings["mode_netral"],
                        language=lang,
                        gambar_status=item["gambar_status"],
                        penjelasan=penjelasan,
                        kesulitan=item["kesulitan"],
                        layout_style=(
                            "satu_gambar"
                            if (layout_style == "satu_gambar" or len(item["rebus"]) == 1)
                            else "grid_2x2"
                        ),
                    )
                    drafts_out.append(
                        {
                            "bab": bab_num,
                            "urutan": idx,
                            "jawaban_utama": item["jawaban_utama"],
                            "kesulitan": item["kesulitan"],
                            "kesulitan_skor": item["kesulitan_skor"],
                            "petunjuk": petunjuk,
                            "penjelasan": penjelasan,
                            "rebus": item["rebus"],
                            "validasi_status": val["status"],
                        }
                    )

            total_comp_check = validate_package_composition(
                [d["kesulitan"] for d in drafts_out], target_comp
            )
            count_ok = len(drafts_out) == jumlah
            struktur_lolos = (
                count_ok
                and bool(total_comp_check.get("terpenuhi"))
                and len(bab_check_errors) == 0
            )
            if struktur_lolos:
                struktur_pesan = (
                    f"Lolos ({len(drafts_out)} soal · {safe_bab} bab · "
                    + ", ".join(f"{k} {v}" for k, v in target_comp.items())
                    + ")"
                )
            else:
                reasons = []
                if not count_ok:
                    reasons.append(f"jumlah {len(drafts_out)}/{jumlah}")
                if not total_comp_check.get("terpenuhi"):
                    reasons.append(str(total_comp_check.get("pesan") or "komposisi tidak cocok"))
                reasons.extend(bab_check_errors)
                struktur_pesan = "Tidak lolos: " + "; ".join(reasons)

            usage_sum = llm.get_usage_summary()
            wall_ms = int(round((time.perf_counter() - t0) * 1000))
            if not usage_sum.get("duration_ms"):
                usage_sum["duration_ms"] = wall_ms
            record_llm_usage_summary(usage_sum)

            is_na = bool(usage_sum.get("tokens_na")) or usage_sum.get("provider") == "mock"
            aktual_comp: dict[str, int] = {}
            for d in drafts_out:
                lvl = d["kesulitan"]
                aktual_comp[lvl] = aktual_comp.get(lvl, 0) + 1

            results.append(
                {
                    "model": usage_sum.get("model") or clean_model,
                    "requested_model": clean_model,
                    "provider": usage_sum.get("provider"),
                    "status": "sukses",
                    "error": None,
                    "jumlah_soal": len(drafts_out),
                    "struktur_lolos": struktur_lolos,
                    "struktur_pesan": struktur_pesan,
                    "komposisi_aktual": aktual_comp,
                    "input_tokens": None if is_na else usage_sum.get("input_tokens"),
                    "output_tokens": None if is_na else usage_sum.get("output_tokens"),
                    "total_tokens": None if is_na else usage_sum.get("total_tokens"),
                    "tokens_na": is_na,
                    "duration_ms": wall_ms,
                    "drafts": drafts_out,
                }
            )
        except Exception as exc:
            wall_ms = int(round((time.perf_counter() - t0) * 1000))
            logger.warning("Bandingkan model '%s' gagal: %s", clean_model, exc)
            results.append(
                {
                    "model": clean_model,
                    "requested_model": clean_model,
                    "provider": "mock" if clean_model == "mock" else ("gemini" if clean_model.startswith("gemini") else "anthropic"),
                    "status": "error",
                    "error": str(exc),
                    "jumlah_soal": 0,
                    "struktur_lolos": False,
                    "struktur_pesan": "Gagal dijalankan",
                    "komposisi_aktual": {},
                    "input_tokens": None,
                    "output_tokens": None,
                    "total_tokens": None,
                    "tokens_na": False,
                    "duration_ms": wall_ms,
                    "drafts": [],
                }
            )

    return {
        "target_komposisi": target_comp,
        "results": results,
    }
