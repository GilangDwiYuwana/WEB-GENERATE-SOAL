"""Tes penerimaan untuk format sel rebus 2x2 (ikon + coretan + sel huruf), solve_rebus, dan katalog ikon."""

from __future__ import annotations

import re

import pytest

from backend.core.rebus_rules import (
    RuleError,
    evaluate_cell,
    export_rebus_cells,
    verify_rebus_cells,
)
from backend.core.rebus_solver import solve_rebus
from backend.seeds.icons_seed import SEED_ICONS


def _seed_icons_with_ids() -> list[dict]:
    return [{"id": idx + 1, **ic} for idx, ic in enumerate(SEED_ICONS)]


ACCEPTANCE_CASES = [
    (
        "BUNGA KAMBOJA",
        [
            {"tipe": "ikon", "kode_hex": "1f338", "kata": "BUNGA", "coret": None},
            {"tipe": "ikon", "kode_hex": "1f410", "kata": "KAMBING", "coret": "ING"},
            {"tipe": "huruf", "teks": "OJA"},
        ],
    ),
    (
        "KUCING BURUK",
        [
            {"tipe": "ikon", "kode_hex": "1f431", "kata": "KUCING", "coret": None},
            {"tipe": "ikon", "kode_hex": "1f426", "kata": "BURUNG", "coret": "NG"},
            {"tipe": "huruf", "teks": "K"},
        ],
    ),
    (
        "NASI BUBUR",
        [
            {"tipe": "ikon", "kode_hex": "1f35a", "kata": "NASI", "coret": None},
            {"tipe": "ikon", "kode_hex": "1f4d5", "kata": "BUKU", "coret": "KU"},
            {"tipe": "huruf", "teks": "BUR"},
        ],
    ),
    (
        "NASI JADI",
        [
            {"tipe": "ikon", "kode_hex": "1f409", "kata": "NAGA", "coret": "GA"},
            {"tipe": "huruf", "teks": "SI"},
            {"tipe": "ikon", "kode_hex": "1f446", "kata": "JARI", "coret": "RI"},
            {"tipe": "huruf", "teks": "DI"},
        ],
    ),
    (
        "KATAK TEGUH",
        [
            {"tipe": "ikon", "kode_hex": "1f438", "kata": "KATAK", "coret": None},
            {"tipe": "ikon", "kode_hex": "1f95a", "kata": "TELUR", "coret": "LUR"},
            {"tipe": "huruf", "teks": "GUH"},
        ],
    ),
]


@pytest.mark.parametrize("jawaban,rebus", ACCEPTANCE_CASES)
def test_acceptance_validator_verifies_cells(jawaban, rebus):
    icons = _seed_icons_with_ids()
    by_hex = {ic["kode_hex"]: ic for ic in icons}
    ok, errors = verify_rebus_cells(
        rebus, jawaban, icons_by_hex=by_hex, kesulitan="Sedang"
    )
    assert ok is True, f"Gagal verifikasi '{jawaban}': {errors}"
    assert errors == []


@pytest.mark.parametrize("jawaban,_expected", ACCEPTANCE_CASES)
def test_acceptance_solve_rebus_finds_valid_solution_from_seed(jawaban, _expected):
    icons = _seed_icons_with_ids()
    by_hex = {ic["kode_hex"]: ic for ic in icons}
    candidates = solve_rebus(jawaban, icons, max_candidates=5)
    assert len(candidates) >= 1, f"solve_rebus tidak menemukan kandidat untuk '{jawaban}'"

    for cand in candidates:
        rebus = cand["rebus"]
        ok, errors = verify_rebus_cells(
            rebus, jawaban, icons_by_hex=by_hex, kesulitan="Sedang"
        )
        assert ok is True, f"Kandidat untuk '{jawaban}' gagal verifikasi: {errors}"
        # Tidak memakai ikon yang sama dua kali dalam satu soal
        hexes = [c["kode_hex"] for c in rebus if c["tipe"] == "ikon"]
        assert len(set(hexes)) == len(hexes)


def test_evaluate_cell_rules_and_first_occurrence_only():
    # Coret hanya kemunculan pertama: KAPAK coret KA -> PAK
    assert (
        evaluate_cell({"tipe": "ikon", "kode_hex": "1fa93", "kata": "KAPAK", "coret": "KA"})
        == "PAK"
    )
    # BURUNG coret NG -> BURU
    assert (
        evaluate_cell({"tipe": "ikon", "kode_hex": "1f426", "kata": "BURUNG", "coret": "NG"})
        == "BURU"
    )
    # KAMBING coret ING -> KAMB, ditambah OJA -> KAMBOJA
    assert (
        evaluate_cell({"tipe": "ikon", "kode_hex": "1f410", "kata": "KAMBING", "coret": "ING"})
        + evaluate_cell({"tipe": "huruf", "teks": "OJA"})
        == "KAMBOJA"
    )
    # Ikon polos
    assert (
        evaluate_cell({"tipe": "ikon", "kode_hex": "1f338", "kata": "BUNGA", "coret": None})
        == "BUNGA"
    )


def test_invalid_cells_raise_error():
    # Coret > 3 huruf ditolak
    with pytest.raises(RuleError):
        evaluate_cell({"tipe": "ikon", "kode_hex": "1f43b", "kata": "BERUANG", "coret": "UANG"})
    # Sel huruf > 3 huruf ditolak
    with pytest.raises(RuleError):
        evaluate_cell({"tipe": "huruf", "teks": "SATU"})
    # Potongan tidak ada
    with pytest.raises(RuleError):
        evaluate_cell({"tipe": "ikon", "kode_hex": "1f426", "kata": "BURUNG", "coret": "ZZ"})


def test_export_rebus_cells_matches_spec_shape():
    raw = [
        {"tipe": "ikon", "kode_hex": "1f338", "kata": "bunga", "coret": None, "ikon_id": 126},
        {"tipe": "ikon", "kode_hex": "1f410", "kata": "kambing", "coret": "ing", "ikon_id": 28},
        {"tipe": "huruf", "teks": "oja"},
    ]
    assert export_rebus_cells(raw) == [
        {"tipe": "ikon", "kode_hex": "1f338", "kata": "BUNGA", "coret": None},
        {"tipe": "ikon", "kode_hex": "1f410", "kata": "KAMBING", "coret": "ING"},
        {"tipe": "huruf", "teks": "OJA"},
    ]


def test_solve_rebus_returns_empty_when_unsolvable():
    icons = _seed_icons_with_ids()
    assert solve_rebus("QXZWV KLMNP", icons) == []


def test_seed_icons_have_kata_utama_ambigu_and_clean_neutral_descriptions():
    assert len(SEED_ICONS) >= 115

    hex_codes = [ic["kode_hex"] for ic in SEED_ICONS]
    assert len(set(hex_codes)) == len(hex_codes), "Ada kode_hex duplikat di SEED_ICONS"
    assert "1f338" in hex_codes  # bunga
    assert "1f410" in hex_codes  # kambing

    for ic in SEED_ICONS:
        assert isinstance(ic.get("kata_utama"), str) and ic["kata_utama"]
        assert isinstance(ic.get("ambigu"), bool)

        desc = ic["deskripsi_netral"]
        for term in [ic["kata_utama"], ic["nama_id"], *(ic.get("sinonim") or [])]:
            t_clean = term.strip().lower()
            if len(t_clean) < 3:
                continue
            assert not re.search(rf"\b{re.escape(t_clean)}\b", desc, flags=re.IGNORECASE), (
                f"Deskripsi netral ikon '{ic['nama_id']}' ({ic['kode_hex']}) membocorkan '{t_clean}': {desc}"
            )
