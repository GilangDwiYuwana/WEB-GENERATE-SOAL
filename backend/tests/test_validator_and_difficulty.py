"""Tes validator kriteria mutu baru, rumus skor kesulitan baru, deskripsi netral 2x2, dan komposisi."""

from __future__ import annotations

from backend.core.difficulty import (
    assign_difficulties,
    calculate_difficulty_score,
    compute_target_composition,
    sort_by_difficulty_and_order,
)
from backend.core.normalizer import normalize_for_comparison
from backend.core.text_builder import (
    build_explanation,
    build_neutral_visual_description,
)
from backend.core.validator import (
    validate_answer_format,
    validate_draft,
    validate_duplicate,
    validate_length_and_words,
    validate_no_leak,
    validate_package_composition,
    validate_plain_icons_quota,
    validate_rebus_rules,
    validate_variants,
)


def test_letter_limit_19_fails_when_package_limit_is_17():
    res = validate_length_and_words("KATAK DALAM TEMPURUNG", batas_huruf=17, kata_min=2, kata_maks=4)
    assert res["status"] == "gagal"
    assert res["huruf"] == 19
    assert res["kata"] == 3

    res_ok = validate_length_and_words("KATAK DALAM TEMPURUNG", batas_huruf=19, kata_min=2, kata_maks=4)
    assert res_ok["status"] == "lolos"


def test_duplicate_detection_ignores_spaces_and_hyphens():
    existing = {normalize_for_comparison("BUNGA KAMBOJA")}

    assert validate_duplicate("BUNGA KAMBOJA", existing)["status"] == "gagal"
    assert validate_duplicate("BUNGA-KAMBOJA", existing)["status"] == "gagal"
    assert validate_duplicate("bunga   kamboja", existing)["status"] == "gagal"
    assert validate_duplicate("BUNGAKAMBOJA", existing)["duplikat"] is True
    assert validate_duplicate("NASI BUBUR", existing)["status"] == "lolos"


def test_hint_leak_detection():
    res = validate_no_leak(
        jawaban_utama="BUNGA KAMBOJA",
        petunjuk="Kelopak bunga harum berwarna putih kekuningan.",
        deskripsi_visual="Di kiri atas ada kelopak merah berkelopak lima.",
        neutral_mode=False,
    )
    assert res["status"] == "gagal"
    assert res["bocor"] is True

    res_safe = validate_no_leak(
        jawaban_utama="BUNGA KAMBOJA",
        petunjuk="Tanaman hias harum berkelopak putih kekuningan di taman.",
        deskripsi_visual="Di kiri atas ada kelopak merah berkelopak lima.",
        neutral_mode=False,
    )
    assert res_safe["status"] == "lolos"
    assert res_safe["bocor"] is False


def test_neutral_mode_2x2_visual_description_and_leak_check():
    icons_by_hex = {
        "1f338": {
            "kode_hex": "1f338",
            "kata_utama": "bunga",
            "nama_id": "bunga",
            "ambigu": False,
            "deskripsi_netral": "kelopak merah berkelopak lima dengan pusat kecil di tengah",
        },
        "1f410": {
            "kode_hex": "1f410",
            "kata_utama": "kambing",
            "nama_id": "kambing",
            "ambigu": False,
            "deskripsi_netral": "hewan berkaki empat bertanduk melengkung",
        },
    }
    rebus = [
        {"tipe": "ikon", "kode_hex": "1f338", "kata": "BUNGA", "coret": None},
        {"tipe": "ikon", "kode_hex": "1f410", "kata": "KAMBING", "coret": "ING"},
        {"tipe": "huruf", "teks": "OJA"},
    ]

    desc = build_neutral_visual_description(
        rebus, icons_by_hex=icons_by_hex, language="id", neutral_mode=True
    )
    assert desc.startswith("Di kiri atas ada ")
    assert "Di kanan atas ada " in desc
    assert "balon ucapan berisi huruf ING yang dicoret" in desc
    assert "Di bawah ada tulisan OJA." in desc

    res_ok = validate_no_leak(
        jawaban_utama="BUNGA KAMBOJA",
        petunjuk="Tanaman hias harum berkelopak putih kekuningan.",
        deskripsi_visual=desc,
        rebus=rebus,
        icons_by_hex=icons_by_hex,
        neutral_mode=True,
    )
    assert res_ok["status"] == "lolos"

    # Menyebut nama benda ikon "kambing" pada mode netral -> bocor
    res_leak = validate_no_leak(
        jawaban_utama="BUNGA KAMBOJA",
        petunjuk="Tanaman hias harum berkelopak putih kekuningan.",
        deskripsi_visual="Di kanan atas ada kambing bertanduk dengan balon ucapan berisi huruf ING yang dicoret.",
        rebus=rebus,
        icons_by_hex=icons_by_hex,
        neutral_mode=True,
    )
    assert res_leak["status"] == "gagal"
    assert res_leak["bocor"] is True


def test_quality_criteria_plain_icons_and_ambiguous_icons():
    icons_by_hex = {
        "1f338": {"kode_hex": "1f338", "kata_utama": "bunga", "ambigu": False},
        "1f410": {"kode_hex": "1f410", "kata_utama": "kambing", "ambigu": False},
        "1f431": {"kode_hex": "1f431", "kata_utama": "kucing", "ambigu": False},
        "23f0": {"kode_hex": "23f0", "kata_utama": "jam", "ambigu": True},
    }

    # Semua sel ikon polos dilarang di Sedang/Sulit, hanya boleh di Mudah
    all_plain = [
        {"tipe": "ikon", "kode_hex": "1f338", "kata": "BUNGA", "coret": None},
        {"tipe": "ikon", "kode_hex": "1f410", "kata": "KAMBING", "coret": None},
        {"tipe": "ikon", "kode_hex": "1f431", "kata": "KUCING", "coret": None},
    ]
    assert (
        validate_rebus_rules(
            all_plain, "BUNGA KAMBING KUCING", icons_by_hex=icons_by_hex, kesulitan="Sedang"
        )["status"]
        == "gagal"
    )
    assert (
        validate_rebus_rules(
            all_plain, "BUNGA KAMBING KUCING", icons_by_hex=icons_by_hex, kesulitan="Mudah"
        )["status"]
        == "lolos"
    )

    # Kuota maksimal 1 soal semua-polos per kelompok
    assert validate_plain_icons_quota([(all_plain, "Mudah")])["status"] == "lolos"
    assert (
        validate_plain_icons_quota([(all_plain, "Mudah"), (all_plain, "Mudah")])["status"]
        == "gagal"
    )

    # Ikon ambigu hanya boleh di Sulit
    with_ambig = [
        {"tipe": "ikon", "kode_hex": "23f0", "kata": "JAM", "coret": None},
        {"tipe": "ikon", "kode_hex": "1f410", "kata": "KAMBING", "coret": "ING"},
        {"tipe": "huruf", "teks": "OJA"},
    ]
    assert (
        validate_rebus_rules(
            with_ambig, "JAM KAMBOJA", icons_by_hex=icons_by_hex, kesulitan="Sedang"
        )["status"]
        == "gagal"
    )
    assert (
        validate_rebus_rules(
            with_ambig, "JAM KAMBOJA", icons_by_hex=icons_by_hex, kesulitan="Sulit"
        )["status"]
        == "lolos"
    )


def test_new_difficulty_score_formula():
    # BUNGA KAMBOJA: 3 sel -> (3-2)*3 = 3; coret "ING" (+3); tambah "OJA" (+3); 0 ambigu; 2 kata -> total 9
    rebus = [
        {"tipe": "ikon", "kode_hex": "1f338", "kata": "BUNGA", "coret": None},
        {"tipe": "ikon", "kode_hex": "1f410", "kata": "KAMBING", "coret": "ING"},
        {"tipe": "huruf", "teks": "OJA"},
    ]
    icons_by_hex = {
        "1f338": {"kode_hex": "1f338", "ambigu": False},
        "1f410": {"kode_hex": "1f410", "ambigu": False},
        "23f0": {"kode_hex": "23f0", "ambigu": True},
    }
    assert calculate_difficulty_score(rebus, "BUNGA KAMBOJA", icons_by_hex=icons_by_hex) == 9

    # 4 sel (+6), coret 2 (+2), tambah 2 (+2), 1 ambigu (+2), jawaban >3 kata (+2) -> total 14
    rebus_4 = [
        {"tipe": "ikon", "kode_hex": "23f0", "kata": "JAM", "coret": None},
        {"tipe": "ikon", "kode_hex": "1f338", "kata": "BUNGA", "coret": "GA"},
        {"tipe": "huruf", "teks": "KU"},
        {"tipe": "ikon", "kode_hex": "1f410", "kata": "KAMBING", "coret": None},
    ]
    assert (
        calculate_difficulty_score(
            rebus_4, "JAM BUN KU KAMBING", icons_by_hex=icons_by_hex
        )
        == 14
    )


def test_special_characters_and_variants():
    assert validate_answer_format("DON'T GIVE UP")["status"] == "perlu_ditinjau"
    assert validate_answer_format("Bunga Kamboja")["status"] == "gagal"
    assert validate_answer_format("KUPU-KUPU MALAM")["status"] == "lolos"
    assert validate_variants("KUPU-KUPU MALAM", ["KUPU KUPU MALAM"])["status"] == "lolos"
    assert validate_variants("BUNGA KAMBOJA", ["BUNGAKAMBOJA"])["status"] == "gagal"


def test_package_composition_for_full_and_remainders_4_7_8():
    base = {"Mudah": 4, "Sedang": 4, "Sulit": 2}
    assert compute_target_composition(10, base) == {"Mudah": 4, "Sedang": 4, "Sulit": 2}
    assert compute_target_composition(4, base) == {"Mudah": 4, "Sedang": 0, "Sulit": 0}
    assert compute_target_composition(7, base) == {"Mudah": 4, "Sedang": 3, "Sulit": 0}
    assert compute_target_composition(8, base) == {"Mudah": 4, "Sedang": 4, "Sulit": 0}
    assert compute_target_composition(20, base) == {"Mudah": 8, "Sedang": 8, "Sulit": 4}


def test_assign_difficulties_and_full_validate_draft():
    drafts = [
        {"urutan": i + 1, "kesulitan_skor": s}
        for i, s in enumerate([15, 6, 10, 7, 14, 8, 11, 5, 9, 12])
    ]
    target = {"Mudah": 4, "Sedang": 4, "Sulit": 2}
    assigned = assign_difficulties(drafts, target)
    assert validate_package_composition([d["kesulitan"] for d in assigned], target)["terpenuhi"] is True
    ordered = sort_by_difficulty_and_order(assigned)
    mudah_orders = [d["urutan"] for d in ordered if d["kesulitan"] == "Mudah"]
    assert mudah_orders == sorted(mudah_orders)

    icons_by_hex = {
        "1f338": {"kode_hex": "1f338", "kata_utama": "bunga", "ambigu": False, "deskripsi_netral": "kelopak merah berkelopak lima"},
        "1f410": {"kode_hex": "1f410", "kata_utama": "kambing", "ambigu": False, "deskripsi_netral": "hewan berkaki empat bertanduk"},
    }
    rebus = [
        {"tipe": "ikon", "kode_hex": "1f338", "kata": "BUNGA", "coret": None},
        {"tipe": "ikon", "kode_hex": "1f410", "kata": "KAMBING", "coret": "ING"},
        {"tipe": "huruf", "teks": "OJA"},
    ]
    desc = build_neutral_visual_description(rebus, icons_by_hex=icons_by_hex, neutral_mode=True)
    expl = build_explanation(rebus, "BUNGA KAMBOJA", icons_by_hex=icons_by_hex)
    assert "Digabung: BUNGA KAMBOJA." in expl

    report = validate_draft(
        jawaban_utama="BUNGA KAMBOJA",
        petunjuk="Tanaman hias harum berkelopak putih kekuningan di taman.",
        deskripsi_visual=desc,
        rebus=rebus,
        varian_jawaban=[],
        batas_huruf=17,
        kata_min=2,
        kata_maks=4,
        icons_by_hex=icons_by_hex,
        neutral_mode=True,
        penjelasan=expl,
        kesulitan="Sedang",
    )
    assert report["status"] == "lolos"
    assert report["bisa_disetujui"] is True
