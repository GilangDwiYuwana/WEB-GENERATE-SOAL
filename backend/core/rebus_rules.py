"""Evaluasi dan verifikasi sel rebus gaya baru (3-4 sel, ikon + balon coretan + sel huruf)."""

from __future__ import annotations

import re
from typing import Any

from backend.core.normalizer import normalize_for_comparison

_LETTERS_ONLY_RE = re.compile(r"^[A-Z]+$")


class RuleError(ValueError):
    """Galat struktur atau penerapan sel rebus."""


def evaluate_cell(cell: dict[str, Any]) -> str:
    """Hitung string hasil dari satu sel ('ikon' atau 'huruf')."""
    if not isinstance(cell, dict):
        raise RuleError("Setiap sel rebus harus berupa objek.")

    tipe = str(cell.get("tipe", "")).strip().lower()

    if tipe == "ikon":
        kata = normalize_for_comparison(str(cell.get("kata", "")))
        if not kata or not _LETTERS_ONLY_RE.match(kata):
            raise RuleError("Sel ikon harus memiliki kata sumber huruf A-Z.")
        coret_raw = cell.get("coret")
        if coret_raw is None or str(coret_raw).strip() == "":
            return kata

        coret = normalize_for_comparison(str(coret_raw))
        if not _LETTERS_ONLY_RE.match(coret):
            raise RuleError(f"Coretan '{coret_raw}' harus berupa huruf A-Z.")
        if not (1 <= len(coret) <= 3):
            raise RuleError(
                f"Coretan '{coret}' pada '{kata}' harus 1 sampai 3 huruf (saat ini {len(coret)})."
            )
        if coret not in kata:
            raise RuleError(
                f"Potongan coretan '{coret}' tidak ditemukan pada kata '{kata}'."
            )
        # Hapus hanya kemunculan pertama sesuai spesifikasi
        result = kata.replace(coret, "", 1)
        if not result:
            raise RuleError(
                f"Mencoret '{coret}' dari '{kata}' menghasilkan kata kosong."
            )
        return result

    if tipe == "huruf":
        teks = normalize_for_comparison(str(cell.get("teks", "")))
        if not teks or not _LETTERS_ONLY_RE.match(teks):
            raise RuleError("Sel huruf harus berisi huruf besar A-Z.")
        if not (1 <= len(teks) <= 3):
            raise RuleError(
                f"Sel huruf '{teks}' harus berisi 1 sampai 3 huruf (saat ini {len(teks)})."
            )
        return teks

    raise RuleError(f"Tipe sel tidak dikenal: '{tipe}'. Gunakan 'ikon' atau 'huruf'.")


def is_all_plain_icons(rebus: list[dict[str, Any]]) -> bool:
    """True bila semua sel adalah ikon polos tanpa coretan dan tanpa sel huruf."""
    if not rebus:
        return False
    return all(
        str(c.get("tipe", "")).lower() == "ikon"
        and (c.get("coret") is None or str(c.get("coret")).strip() == "")
        for c in rebus
    )


def has_crossed_icon_followed_by_letter(rebus: list[dict[str, Any]]) -> bool:
    """True bila minimal satu sel ikon punya coretan DAN diikuti sel huruf tambahan."""
    for idx in range(len(rebus) - 1):
        curr = rebus[idx]
        nxt = rebus[idx + 1]
        if (
            str(curr.get("tipe", "")).lower() == "ikon"
            and curr.get("coret") is not None
            and str(curr.get("coret")).strip() != ""
            and str(nxt.get("tipe", "")).lower() == "huruf"
        ):
            return True
    return False


def has_ambiguous_icon(
    rebus: list[dict[str, Any]],
    icons_by_hex: dict[str, dict[str, Any]] | None = None,
    icons_by_id: dict[Any, dict[str, Any]] | None = None,
) -> list[str]:
    """Kembalikan daftar kata ikon yang bertanda ambigu=True dalam susunan rebus."""
    hex_map = icons_by_hex or {}
    id_map = icons_by_id or {}
    found: list[str] = []
    for cell in rebus or []:
        if str(cell.get("tipe", "")).lower() != "ikon":
            continue
        icon = None
        hx = str(cell.get("kode_hex", "")).strip().lower()
        if hx and hx in hex_map:
            icon = hex_map[hx]
        elif cell.get("ikon_id") is not None and cell.get("ikon_id") in id_map:
            icon = id_map[cell["ikon_id"]]
        if icon and bool(icon.get("ambigu")):
            found.append(str(cell.get("kata") or icon.get("kata_utama") or hx).upper())
    return found


def export_rebus_cells(rebus: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Format bersih susunan rebus untuk ekspor JSON/CSV sesuai spesifikasi."""
    exported: list[dict[str, Any]] = []
    for cell in rebus or []:
        tipe = str(cell.get("tipe", "")).strip().lower()
        if tipe == "ikon":
            coret_raw = cell.get("coret")
            coret_val = (
                normalize_for_comparison(str(coret_raw))
                if coret_raw is not None and str(coret_raw).strip()
                else None
            )
            exported.append(
                {
                    "tipe": "ikon",
                    "kode_hex": str(cell.get("kode_hex", "")).strip().lower(),
                    "kata": normalize_for_comparison(str(cell.get("kata", ""))),
                    "coret": coret_val,
                }
            )
        elif tipe == "huruf":
            exported.append(
                {
                    "tipe": "huruf",
                    "teks": normalize_for_comparison(str(cell.get("teks", ""))),
                }
            )
    return exported


def verify_rebus_cells(
    rebus: list[dict[str, Any]],
    jawaban_utama: str,
    *,
    icons_by_hex: dict[str, dict[str, Any]] | None = None,
    icons_by_id: dict[Any, dict[str, Any]] | None = None,
    kesulitan: str | None = None,
    enforce_quality_rules: bool = True,
    layout_style: str = "grid_2x2",
) -> tuple[bool, list[str]]:
    """Verifikasi susunan sel rebus 3-4 sel (atau 1 sel penuh untuk gaya satu_gambar)."""
    errors: list[str] = []
    if not isinstance(rebus, list) or len(rebus) == 0:
        return False, ["Susunan rebus masih kosong."]

    is_single_full = layout_style == "satu_gambar"
    if is_single_full:
        if len(rebus) != 1 or str(rebus[0].get("tipe", "")).strip().lower() != "ikon":
            return False, ["Gaya 'Satu Full Gambar' wajib berisi tepat 1 sel ikon penuh."]
        try:
            kata_ikon = evaluate_cell(rebus[0])
        except RuleError as exc:
            return False, [f"Sel ke-1: {exc}"]
        target_norm = normalize_for_comparison(jawaban_utama)
        if not target_norm:
            return False, ["Jawaban utama tidak boleh kosong."]
        if kata_ikon not in target_norm and target_norm not in kata_ikon:
            return False, [
                f"Ikon '{kata_ikon}' tidak merepresentasikan kata pada jawaban '{target_norm}'."
            ]
        return True, []

    if not (3 <= len(rebus) <= 4):
        errors.append(
            f"Jumlah sel rebus harus 3 atau 4 (saat ini {len(rebus)})."
        )

    parts: list[str] = []
    for idx, cell in enumerate(rebus, start=1):
        try:
            parts.append(evaluate_cell(cell))
        except RuleError as exc:
            errors.append(f"Sel ke-{idx}: {exc}")

    if not errors:
        joined = "".join(parts)
        target_norm = normalize_for_comparison(jawaban_utama)
        if joined != target_norm:
            errors.append(
                f"Gabungan hasil semua sel ('{joined}') tidak sama dengan jawaban ('{target_norm}')."
            )

    if enforce_quality_rules and not errors:
        all_plain = is_all_plain_icons(rebus)
        if all_plain:
            if kesulitan and kesulitan != "Mudah":
                errors.append(
                    "Soal dengan semua sel ikon polos hanya diperbolehkan untuk kesulitan 'Mudah'."
                )
        else:
            if not has_crossed_icon_followed_by_letter(rebus):
                errors.append(
                    "Minimal satu sel ikon harus memiliki coretan dan diikuti sel huruf tambahan."
                )

        # Ikon bertanda ambigu hanya boleh dipakai pada kesulitan Sulit
        if kesulitan is not None and kesulitan != "Sulit":
            ambiguous_used = has_ambiguous_icon(
                rebus, icons_by_hex=icons_by_hex, icons_by_id=icons_by_id
            )
            if ambiguous_used:
                errors.append(
                    f"Ikon ambigu ({', '.join(ambiguous_used)}) hanya boleh dipakai pada kesulitan 'Sulit'."
                )

    return len(errors) == 0, errors
