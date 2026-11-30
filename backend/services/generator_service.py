"""Orkestrasi alur generate soal, render PNG otomatis, revalidasi, regenerate, dan ekspor."""

from __future__ import annotations

import io
import logging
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

logger = logging.getLogger(__name__)
PROJECT_ROOT = Path(__file__).resolve().parents[2]


def get_runtime_settings() -> dict[str, Any]:
    """Ambil pengaturan aktif dari tabel settings dengan fallback nilai bawaan."""
    rows = {s.kunci: s.nilai for s in Setting.query.all()}
    return {
        "bobot_skor": rows.get("bobot_skor") or dict(DEFAULT_DIFFICULTY_WEIGHTS),
        "warna_pastel": rows.get("warna_pastel") or list(DEFAULT_PASTEL_COLORS),
        "mode_netral": bool(rows.get("mode_netral", True)),
        "kesulitan_diizinkan": rows.get("kesulitan_diizinkan")
        or ["Mudah", "Sedang", "Sulit"],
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
) -> Path | None:
    """Render PNG 980x780 (gaya merah di latar krem 2x2) bila susunan 3-4 sel terverifikasi cocok."""
    if draft.gambar_status == "gambar_manual":
        draft.gambar_path = None
        return None

    rebus = draft.rebus or []
    if not (3 <= len(rebus) <= 4):
        draft.gambar_path = None
        return None

    if icons_by_id is None:
        _, icons_by_id = load_icon_catalog()

    icons_by_hex = {
        str(ic.get("kode_hex", "")).strip().lower(): ic
        for ic in icons_by_id.values()
    }
    chosen_bg = bg_color or draft.warna_latar or BG_COLOR_CREAM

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
    if bahasa == "en":
        gambar_status = "gambar_manual"
        deskripsi_bahan = (
            "Text-based English Rebus visual layout (manual image creation required)."
        )
        penjelasan_bahan = f"Visual text arrangement forming the phrase: {jawaban_utama}."
    else:
        candidates = solve_rebus(
            jawaban_utama,
            icons,
            max_candidates=5,
            weights=bobot_skor,
            allow_ambiguous=False,
        )
        if candidates:
            rebus = candidates[0]["rebus"]
            gambar_status = "otomatis"
            deskripsi_bahan = build_neutral_visual_description(
                rebus,
                icons_by_id=icons_by_id,
                icons_by_hex=icons_by_hex,
                language="id",
                neutral_mode=neutral_mode,
            )
            penjelasan_bahan = build_explanation(
                rebus,
                jawaban_utama,
                icons_by_id=icons_by_id,
                icons_by_hex=icons_by_hex,
                language="id",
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
    return {row[0] for row in db.session.query(ExistingQuestion.jawaban_norm).all()}


def _collect_other_job_draft_norms(exclude_job_id: int | None = None) -> set[str]:
    query = db.session.query(Draft.jawaban_utama)
    if exclude_job_id is not None:
        query = query.filter(Draft.job_id != exclude_job_id)
    return {normalize_for_comparison(row[0]) for row in query.all() if row[0]}


def revalidate_job_drafts(
    job: GenerationJob, *, reassign_difficulty: bool = True
) -> dict[str, Any]:
    """Hitung ulang skor, pemetaan kesulitan per Bab & total, dan validator 7 aturan."""
    package = job.paket
    runtime_settings = get_runtime_settings()
    _, icons_by_id = load_icon_catalog()
    bobot_skor = runtime_settings["bobot_skor"]
    neutral_mode = runtime_settings["mode_netral"]

    drafts = Draft.query.filter_by(job_id=job.id).order_by(Draft.bab, Draft.urutan).all()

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

    # Pemetaan kesulitan dijalankan PER BAB (mis. 2 bab x 10 soal -> tiap bab 4/4/2)
    if reassign_difficulty and drafts:
        for bab_num, bab_drafts in sorted(by_bab.items()):
            bab_target = compute_target_composition(
                len(bab_drafts),
                base_composition=package.komposisi if (job.jumlah_bab or 1) > 1 else base_comp,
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

    existing_norms = _collect_existing_norms()
    other_job_norms = _collect_other_job_draft_norms(exclude_job_id=job.id)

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
            base_composition=package.komposisi if (job.jumlah_bab or 1) > 1 else base_comp,
            allowed_levels=package.kesulitan_diizinkan,
        )
        bab_approved = [d.kesulitan for d in bab_drafts if d.status == "disetujui"]
        plain_quota = validate_plain_icons_quota(
            [(d.rebus or [], d.kesulitan) for d in bab_drafts if d.status != "ditolak"]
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
) -> list[dict[str, Any]]:
    """Minta kandidat dari LLM lalu saring secara deterministik (panjang huruf, jumlah kata, unik, dan bisa disusun rebus).

    Mengambil kandidat ekstra (oversampling) per panggilan agar tetap hemat kuota RPM Gemini
    sekaligus memastikan jawaban yang melebihi batas huruf paket atau tidak bisa disusun
    menjadi 3-4 sel rebus otomatis langsung tersingkir sebelum menjadi draf.
    """
    icon_words = sorted(
        {
            normalize_for_comparison(str(ic.get("kata_utama") or ic.get("nama_id") or ""))
            for ic in icons
            if not ic.get("ambigu")
            and normalize_for_comparison(str(ic.get("kata_utama") or ic.get("nama_id") or ""))
        }
    )

    seen_norms: set[str] = {
        normalize_for_comparison(ans) for ans in avoid_answers if ans
    }
    dynamic_avoid: list[str] = list(avoid_answers)

    accepted_solvable: list[dict[str, Any]] = []
    fallback_valid_length: list[dict[str, Any]] = []
    fallback_any: list[dict[str, Any]] = []

    is_mock = getattr(llm, "provider_name", "") == "mock"
    max_rounds = 1 if is_mock else 3

    for round_idx in range(max_rounds):
        needed = jumlah - len(accepted_solvable)
        if needed <= 0:
            break

        if is_mock:
            ask_count = needed
        elif round_idx == 0:
            ask_count = min(55, max(jumlah + 12, int(jumlah * 2.2)))
        else:
            ask_count = min(45, max(needed * 3, 12))

        round_note = catatan or ""
        if round_idx > 0:
            round_note = (
                f"{round_note}\n"
                f"PERHATIAN: Beberapa usulan sebelumnya melebihi {package.batas_huruf} huruf "
                "atau sulit disusun dari katalog ikon. Berikan frasa lebih pendek (8-13 huruf) "
                "yang erat dengan kata benda katalog ikon."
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
                icon_words=icon_words,
            )
        except LLMError:
            if accepted_solvable or fallback_valid_length or fallback_any:
                logger.warning(
                    "Ronde tambahan kandidat #%d gagal; memakai %d kandidat yang sudah terkumpul.",
                    round_idx + 1,
                    len(accepted_solvable) + len(fallback_valid_length),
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

            if length_ok:
                prep = _prepare_rebus_and_materials(
                    jawaban_raw=jawaban_disp,
                    bahasa=bahasa,
                    icons=icons,
                    icons_by_id=icons_by_id,
                    runtime_settings=runtime_settings,
                )
                prep["usulan_kesulitan"] = str(item.get("usulan_kesulitan") or "Mudah")
                if bahasa == "en" or prep["rebus"]:
                    accepted_solvable.append(prep)
                    if len(accepted_solvable) >= jumlah:
                        break
                else:
                    fallback_valid_length.append(prep)
            else:
                fallback_any.append(
                    {
                        "jawaban_utama": jawaban_disp,
                        "usulan_kesulitan": str(item.get("usulan_kesulitan") or "Mudah"),
                    }
                )

    result = list(accepted_solvable[:jumlah])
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
            )
            prep["usulan_kesulitan"] = raw_item["usulan_kesulitan"]
            result.append(prep)

    logger.info(
        "Penyaringan kandidat selesai: diminta=%d, lolos_rebus=%d, fallback_panjang=%d, fallback_lain=%d",
        jumlah,
        len(accepted_solvable),
        len(fallback_valid_length),
        len(fallback_any),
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
    existing_drafts = [row[0] for row in db.session.query(Draft.jawaban_utama).all()]
    avoid_answers = list(dict.fromkeys(existing_answers + existing_drafts))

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
    )

    job = GenerationJob(
        paket_id=package.id,
        tema=tema,
        nama_volume=(nama_volume or "").strip(),
        jumlah=jumlah,
        jumlah_bab=safe_bab,
        catatan=catatan or "",
        bahasa=lang,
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

    for draft in created_drafts:
        render_draft_image_if_eligible(
            draft, icons_by_id=icons_by_id, pastel_colors=palette
        )

    job.llm_usage = llm.get_usage_summary()
    db.session.commit()
    summary = revalidate_job_drafts(job, reassign_difficulty=True)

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
                        "urutan": d.urutan,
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
                    if d.urutan in repaired_map:
                        d.petunjuk = repaired_map[d.urutan]
                job.llm_usage = llm.get_usage_summary()
            except LLMError as exc:
                logger.warning("Auto-repair petunjuk bocor gagal: %s", exc)
                break

        db.session.commit()
        summary = revalidate_job_drafts(job, reassign_difficulty=False)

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
    all_draft_answers = [row[0] for row in db.session.query(Draft.jawaban_utama).all()]
    avoid_answers = list(dict.fromkeys(existing_answers + all_draft_answers))

    catatan = job.catatan
    if catatan_tambahan:
        catatan = f"{catatan}\n{catatan_tambahan}".strip()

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
    job.llm_usage = _merge_llm_usage(job.llm_usage, llm.get_usage_summary())

    db.session.commit()
    summary = revalidate_job_drafts(job, reassign_difficulty=True)
    return draft, summary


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
