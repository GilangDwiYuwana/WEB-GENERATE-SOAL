"""Penyusun rebus deterministik untuk format 3-4 sel (ikon polos, ikon+coretan, sel huruf)."""

from __future__ import annotations

from typing import Any

from backend.core.difficulty import calculate_difficulty_score
from backend.core.normalizer import normalize_for_comparison, split_words
from backend.core.rebus_rules import (
    has_crossed_icon_followed_by_letter,
    verify_rebus_cells,
)


def _icon_primary_word(icon: dict[str, Any], language: str = "id") -> str:
    if (language or "id").strip().lower() == "en":
        raw = str(icon.get("nama_en") or "")
    else:
        raw = str(icon.get("kata_utama") or icon.get("nama_id") or "")
    return normalize_for_comparison(raw)


def _build_icon_result_index(
    icons: list[dict[str, Any]],
    *,
    allow_ambiguous: bool = False,
    language: str = "id",
    excluded_hexes: set[str] | None = None,
) -> tuple[dict[str, list[dict[str, Any]]], dict[str, list[dict[str, Any]]]]:
    """Bangun indeks cepat dari hasil teks -> daftar opsi sel ikon polos & ikon bercoret (1-3 huruf).

    Mendukung `language`:
    - `'id'` / `'min'`: memakai `kata_utama` / `nama_id`
    - `'en'`: memakai `nama_en`
    - `'mix'`: memasukkan kata Bahasa Indonesia DAN Bahasa Inggris (tiap opsi ditandai `bahasa_ikon`)
    """
    plain_index: dict[str, list[dict[str, Any]]] = {}
    crossed_index: dict[str, list[dict[str, Any]]] = {}
    lang_mode = (language or "id").strip().lower()
    langs_to_index = ("id", "en") if lang_mode == "mix" else (lang_mode,)
    blocked = {h.strip().lower() for h in (excluded_hexes or set()) if h}

    for icon in icons:
        is_ambig = bool(icon.get("ambigu"))
        if is_ambig and not allow_ambiguous:
            continue

        kode_hex = str(icon.get("kode_hex", "")).strip().lower()
        if not kode_hex or kode_hex in blocked:
            continue

        tags = {str(t).lower() for t in (icon.get("tag") or [])}
        base_pen = (0.0 if "populer" in tags else 0.5) + (2.5 if is_ambig else 0.0)

        for entry_lang in langs_to_index:
            kata = _icon_primary_word(icon, language=entry_lang)
            if not kata or len(kata) < 2:
                continue

            # 1. Ikon polos (tanpa coretan)
            plain_index.setdefault(kata, []).append(
                {
                    "tipe": "ikon",
                    "kode_hex": kode_hex,
                    "kata": kata,
                    "coret": None,
                    "ikon_id": icon.get("id"),
                    "bahasa_ikon": entry_lang,
                    "_pen": base_pen,
                }
            )

            # 2. Ikon bercoret (hapus potongan 1-3 huruf, hanya kemunculan pertama)
            seen_for_icon: set[tuple[str, str]] = set()
            for cut_len in (1, 2, 3):
                if cut_len >= len(kata):
                    continue
                for start in range(len(kata) - cut_len + 1):
                    sub = kata[start : start + cut_len]
                    # Pastikan potongan yang dicoret adalah kemunculan pertama agar sesuai aturan
                    if kata.find(sub) != start:
                        continue
                    res = kata.replace(sub, "", 1)
                    if len(res) < 2:
                        continue
                    key = (res, sub)
                    if key in seen_for_icon:
                        continue
                    seen_for_icon.add(key)

                    # Lebih sukai mencoret di ujung (akhir/awal kata) daripada tengah kata
                    is_suffix = start + cut_len == len(kata)
                    is_prefix = start == 0
                    pos_pen = 0.0 if is_suffix else (0.3 if is_prefix else 0.9)
                    crossed_index.setdefault(res, []).append(
                        {
                            "tipe": "ikon",
                            "kode_hex": kode_hex,
                            "kata": kata,
                            "coret": sub,
                            "ikon_id": icon.get("id"),
                            "bahasa_ikon": entry_lang,
                            "_pen": base_pen + 0.6 + 0.35 * cut_len + pos_pen,
                        }
                    )

    # Sortir tiap bucket dan simpan kandidat terbaik per hasil agar pencarian tetap cepat
    bucket_limit = 5 if lang_mode == "mix" else 3
    for idx_map in (plain_index, crossed_index):
        for k in list(idx_map.keys()):
            idx_map[k].sort(key=lambda c: (c["_pen"], c["kata"], c["kode_hex"]))
            idx_map[k] = idx_map[k][:bucket_limit]

    return plain_index, crossed_index


def _solve_single_full_image(
    jawaban: str,
    icons: list[dict[str, Any]],
    *,
    weights: dict[str, int] | None = None,
    allow_ambiguous: bool = False,
    language: str = "id",
    excluded_hexes: set[str] | None = None,
    max_candidates: int = 5,
) -> list[dict[str, Any]]:
    """Susun kandidat 1 ikon penuh untuk gaya komposisi 'satu_gambar'."""
    target = normalize_for_comparison(jawaban)
    if not target or not icons:
        return []

    blocked = {h.strip().lower() for h in (excluded_hexes or set()) if h}
    words_norm = [normalize_for_comparison(w) for w in split_words(jawaban)]
    words_norm = [w for w in words_norm if w]

    icons_by_hex = {
        str(ic.get("kode_hex", "")).strip().lower(): ic
        for ic in icons
        if ic.get("kode_hex")
    }
    icons_by_id = {ic.get("id"): ic for ic in icons if ic.get("id") is not None}

    matches: list[dict[str, Any]] = []
    for ic in icons:
        if ic.get("ambigu") and not allow_ambiguous:
            continue
        hx = str(ic.get("kode_hex", "")).strip().lower()
        if not hx or hx in blocked:
            continue
        kata = _icon_primary_word(ic, language=language)
        if not kata or len(kata) < 2:
            continue

        # Skor kecocokan: paling tinggi jika sama persis dengan target atau salah satu kata jawaban
        pen = 10.0
        if kata == target:
            pen = 0.0
        elif kata in words_norm:
            pen = 1.0 - min(0.5, len(kata) * 0.05)
        elif kata in target:
            pen = 2.5 - min(0.5, len(kata) * 0.05)
        else:
            continue

        cell = {
            "tipe": "ikon",
            "kode_hex": hx,
            "kata": kata,
            "coret": None,
            "ikon_id": ic.get("id"),
        }
        ok, _ = verify_rebus_cells(
            [cell],
            jawaban,
            icons_by_hex=icons_by_hex,
            icons_by_id=icons_by_id,
            enforce_quality_rules=True,
            layout_style="satu_gambar",
        )
        if not ok:
            continue

        diff_score = calculate_difficulty_score(
            [cell],
            jawaban,
            icons_by_id=icons_by_id,
            icons_by_hex=icons_by_hex,
            weights=weights,
        )
        matches.append(
            {
                "rebus": [cell],
                "penalti": round(pen, 4),
                "kesulitan_skor": diff_score,
            }
        )

    matches.sort(key=lambda x: (x["penalti"], x["rebus"][0]["kode_hex"]))
    return matches[:max_candidates]


def solve_rebus(
    jawaban: str,
    icons: list[dict[str, Any]],
    max_candidates: int = 5,
    weights: dict[str, int] | None = None,
    allow_ambiguous: bool = False,
    language: str = "id",
    excluded_hexes: set[str] | None = None,
    composition_style: str = "campuran",
    target_difficulty: str | None = None,
) -> list[dict[str, Any]]:
    """Susun kandidat rebus 3-4 sel deterministik sesuai aturan merah di latar krem.

    Semua kandidat (untuk grid 2x2):
    - Memiliki 3 atau 4 sel.
    - Memiliki minimal 1 sel ikon bercoret yang diikuti sel huruf (1-3 huruf).
    - Tidak memakai ikon (`kode_hex`) yang sama dua kali (dan menghindari `excluded_hexes`).
    - Gabungan hasil semua sel sama persis dengan jawaban (tanpa spasi/tanda hubung).
    """
    effective_allow_ambiguous = allow_ambiguous or (target_difficulty == "Sulit")
    if composition_style == "satu_gambar":
        return _solve_single_full_image(
            jawaban,
            icons,
            weights=weights,
            allow_ambiguous=effective_allow_ambiguous,
            language=language,
            excluded_hexes=excluded_hexes,
            max_candidates=max_candidates,
        )

    target = normalize_for_comparison(jawaban)
    if not target or len(target) < 4 or not icons:
        return []

    icons_by_hex = {
        str(ic.get("kode_hex", "")).strip().lower(): ic
        for ic in icons
        if ic.get("kode_hex")
    }
    icons_by_id = {ic.get("id"): ic for ic in icons if ic.get("id") is not None}

    # Hitung batas indeks kata untuk memberi bonus peringkat pada pemotongan di batas kata alami
    word_boundaries: set[int] = {0}
    acc = 0
    for w in split_words(jawaban):
        acc += len(normalize_for_comparison(w))
        word_boundaries.add(acc)

    plain_index, crossed_index = _build_icon_result_index(
        icons,
        allow_ambiguous=effective_allow_ambiguous,
        language=language,
        excluded_hexes=excluded_hexes,
    )

    n = len(target)
    solutions: list[dict[str, Any]] = []
    seen_sigs: set[tuple[Any, ...]] = set()

    # Bangun daftar transisi yang mungkin dari posisi `pos` pada string `target`:
    # Setiap transisi adalah (next_pos, list_of_cells, penalty)
    transitions: list[list[tuple[int, list[dict[str, Any]], float]]] = [
        [] for _ in range(n)
    ]

    for pos in range(n):
        at_word_start = pos in word_boundaries

        # A. 1 sel: Ikon polos
        for end in range(pos + 2, min(n, pos + 12) + 1):
            seg = target[pos:end]
            boundary_pen = 0.0 if (at_word_start and end in word_boundaries) else 1.4
            if seg in plain_index:
                for opt in plain_index[seg]:
                    transitions[pos].append((end, [opt], opt["_pen"] + boundary_pen))

            # B. 1 sel: Ikon bercoret (tanpa langsung diikuti huruf di transisi ini;
            # bisa diikuti huruf pada transisi berikutnya!)
            if seg in crossed_index:
                for opt in crossed_index[seg]:
                    # 1-sel ikon bercoret sendiri
                    transitions[pos].append(
                        (end, [opt], opt["_pen"] + boundary_pen + 0.5)
                    )
                    # C. 2 sel gabungan utama: Ikon bercoret + Sel huruf (1-3 huruf)
                    for add_len in (1, 2, 3):
                        end2 = end + add_len
                        if end2 > n:
                            continue
                        teks = target[end:end2]
                        # Hindari mencoret huruf X lalu langsung menambah huruf X yang sama persis
                        if opt["coret"] == teks and opt["kata"].endswith(teks):
                            continue
                        b2_pen = (
                            0.0
                            if (at_word_start and end2 in word_boundaries)
                            else 1.2
                        )
                        huruf_cell = {
                            "tipe": "huruf",
                            "teks": teks,
                            "_pen": 0.4 + 0.25 * add_len,
                        }
                        transitions[pos].append(
                            (
                                end2,
                                [opt, huruf_cell],
                                opt["_pen"] + huruf_cell["_pen"] + b2_pen - 0.8,
                            )
                        )

        # D. 1 sel: Sel huruf murni (1-3 huruf)
        for add_len in (1, 2, 3):
            end = pos + add_len
            if end > n:
                continue
            teks = target[pos:end]
            b_pen = 0.2 if (at_word_start and end in word_boundaries) else 1.1
            transitions[pos].append(
                (
                    end,
                    [{"tipe": "huruf", "teks": teks, "_pen": 1.2 + 0.3 * add_len}],
                    1.2 + 0.3 * add_len + b_pen,
                )
            )

    is_mix = (language or "id").strip().lower() == "mix"
    # Sortir transisi tiap posisi agar cabang terbaik dijelajahi lebih dulu
    trans_limit = 36 if is_mix else 24
    for pos in range(n):
        transitions[pos].sort(key=lambda t: t[2])
        transitions[pos] = transitions[pos][:trans_limit]

    max_explored = 7000 if is_mix else 4000
    explored = 0

    def _dfs(
        pos: int,
        cells: list[dict[str, Any]],
        used_hex: set[str],
        total_pen: float,
        icon_count: int,
    ) -> None:
        nonlocal explored
        if explored >= max_explored:
            return
        if len(cells) > 4:
            return

        if pos == n:
            if not (3 <= len(cells) <= 4):
                return
            if icon_count < 2:
                # Minimal 2 ikon agar terasa sebagai kuis tebak gambar, bukan tumpukan teks
                return
            if is_mix:
                langs_used = {
                    c.get("bahasa_ikon")
                    for c in cells
                    if c.get("tipe") == "ikon" and c.get("bahasa_ikon")
                }
                if langs_used != {"id", "en"}:
                    return
            if not has_crossed_icon_followed_by_letter(cells):
                return

            clean_cells: list[dict[str, Any]] = []
            for c in cells:
                if c["tipe"] == "ikon":
                    cell_obj: dict[str, Any] = {
                        "tipe": "ikon",
                        "kode_hex": c["kode_hex"],
                        "kata": c["kata"],
                        "coret": c["coret"],
                        "ikon_id": c.get("ikon_id"),
                    }
                    if is_mix and c.get("bahasa_ikon"):
                        cell_obj["bahasa_ikon"] = c["bahasa_ikon"]
                    clean_cells.append(cell_obj)
                else:
                    clean_cells.append({"tipe": "huruf", "teks": c["teks"]})

            ok, _ = verify_rebus_cells(
                clean_cells,
                jawaban,
                icons_by_hex=icons_by_hex,
                icons_by_id=icons_by_id,
                kesulitan="Sulit" if effective_allow_ambiguous else "Sedang",
                enforce_quality_rules=True,
            )
            if not ok:
                return

            sig = tuple(
                (
                    c["tipe"],
                    c.get("kode_hex"),
                    c.get("coret"),
                    c.get("teks"),
                )
                for c in clean_cells
            )
            if sig in seen_sigs:
                return
            seen_sigs.add(sig)

            diff_score = calculate_difficulty_score(
                clean_cells,
                jawaban,
                icons_by_id=icons_by_id,
                icons_by_hex=icons_by_hex,
                weights=weights,
            )
            # Sedikit preferensi 3 sel dibanding 4 sel bila sama bagusnya
            cell_count_pen = 0.0 if len(clean_cells) == 3 else 0.4
            letter_count = sum(1 for c in clean_cells if c["tipe"] == "huruf")
            style_pen = 0.0
            if composition_style == "simbol_visual":
                # Utamakan komposisi yang lebih banyak memakai ikon/simbol
                style_pen = letter_count * 0.45 - icon_count * 0.3
            elif composition_style == "teks_warna":
                # Utamakan komposisi yang memadukan elemen teks/huruf lebih menonjol
                style_pen = -letter_count * 0.35
            solutions.append(
                {
                    "rebus": clean_cells,
                    "penalti": round(total_pen + cell_count_pen + style_pen, 4),
                    "kesulitan_skor": diff_score,
                }
            )
            return

        rem_cells = 4 - len(cells)
        if rem_cells <= 0:
            return

        # Pruning ringan: sisa huruf tak mungkin dipenuhi oleh sisa sel
        if n - pos > rem_cells * 11:
            return

        for next_pos, step_cells, step_pen in transitions[pos]:
            if len(cells) + len(step_cells) > 4:
                continue
            # Hindari 2 sel huruf bersebelahan tanpa ikon di antaranya
            if (
                cells
                and cells[-1]["tipe"] == "huruf"
                and step_cells[0]["tipe"] == "huruf"
            ):
                continue
            # Hindari mencoret akhir kata X lalu langsung menambah huruf X yang sama persis
            if (
                cells
                and cells[-1]["tipe"] == "ikon"
                and step_cells[0]["tipe"] == "huruf"
                and cells[-1].get("coret") == step_cells[0].get("teks")
                and str(cells[-1].get("kata", "")).endswith(str(step_cells[0].get("teks", "")))
            ):
                continue

            new_hexes: list[str] = []
            dup = False
            added_icons = 0
            for sc in step_cells:
                if sc["tipe"] == "ikon":
                    added_icons += 1
                    hx = sc["kode_hex"]
                    if hx in used_hex or hx in new_hexes:
                        dup = True
                        break
                    new_hexes.append(hx)
            if dup:
                continue

            explored += 1
            for hx in new_hexes:
                used_hex.add(hx)
            cells.extend(step_cells)

            _dfs(
                next_pos,
                cells,
                used_hex,
                total_pen + step_pen,
                icon_count + added_icons,
            )

            for _ in step_cells:
                cells.pop()
            for hx in new_hexes:
                used_hex.remove(hx)

            if explored >= max_explored:
                return

    _dfs(0, [], set(), 0.0, 0)

    if target_difficulty == "Sulit":
        # Untuk level Sulit: prioritaskan komposisi 4 sel & skor kesulitan tinggi namun tetap rapi (penalti rendah)
        solutions.sort(
            key=lambda x: (
                -min(x["kesulitan_skor"], 14),
                x["penalti"],
                -len(x["rebus"]),
            )
        )
    else:
        solutions.sort(
            key=lambda x: (
                x["penalti"],
                x["kesulitan_skor"],
                len(x["rebus"]),
            )
        )
    return solutions[:max_candidates]
