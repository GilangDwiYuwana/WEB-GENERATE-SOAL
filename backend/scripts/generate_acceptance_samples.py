"""Menghasilkan contoh hasil ekspor lengkap (JSON, CSV, ZIP, dan 5 PNG 980x780 gaya merah di latar krem 2x2)."""

from __future__ import annotations

import zipfile
from pathlib import Path

from backend.core.difficulty import assign_difficulties, calculate_difficulty_score
from backend.core.image_renderer import BG_COLOR_CREAM, render_rebus_card
from backend.core.normalizer import slugify_filename
from backend.core.rebus_rules import export_rebus_cells
from backend.core.text_builder import (
    build_explanation,
    build_neutral_visual_description,
)
from backend.core.validator import validate_draft
from backend.seeds.icons_seed import SEED_ICONS
from backend.services.admin.file_client import (
    serialize_questions_csv,
    serialize_questions_json,
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = PROJECT_ROOT / "docs" / "acceptance_export"

ACCEPTANCE_SAMPLES = [
    {
        "urutan": 1,
        "jawaban_utama": "BUNGA KAMBOJA",
        "petunjuk": "Tanaman hias harum berkelopak putih kekuningan yang sering tumbuh di taman.",
        "rebus": [
            {"tipe": "ikon", "kode_hex": "1f338", "kata": "BUNGA", "coret": None},
            {"tipe": "ikon", "kode_hex": "1f410", "kata": "KAMBING", "coret": "ING"},
            {"tipe": "huruf", "teks": "OJA"},
        ],
    },
    {
        "urutan": 2,
        "jawaban_utama": "KUCING BURUK",
        "petunjuk": "Hewan peliharaan berbulu yang tampak lusuh dan kurang terawat.",
        "rebus": [
            {"tipe": "ikon", "kode_hex": "1f431", "kata": "KUCING", "coret": None},
            {"tipe": "ikon", "kode_hex": "1f426", "kata": "BURUNG", "coret": "NG"},
            {"tipe": "huruf", "teks": "K"},
        ],
    },
    {
        "urutan": 3,
        "jawaban_utama": "NASI BUBUR",
        "petunjuk": "Hidangan sarapan berbahan beras yang dimasak hingga sangat lembut.",
        "rebus": [
            {"tipe": "ikon", "kode_hex": "1f35a", "kata": "NASI", "coret": None},
            {"tipe": "ikon", "kode_hex": "1f4d5", "kata": "BUKU", "coret": "KU"},
            {"tipe": "huruf", "teks": "BUR"},
        ],
    },
    {
        "urutan": 4,
        "jawaban_utama": "NASI JADI",
        "petunjuk": "Makanan pokok hangat yang sudah selesai ditanak dan siap disantap.",
        "rebus": [
            {"tipe": "ikon", "kode_hex": "1f409", "kata": "NAGA", "coret": "GA"},
            {"tipe": "huruf", "teks": "SI"},
            {"tipe": "ikon", "kode_hex": "1f446", "kata": "JARI", "coret": "RI"},
            {"tipe": "huruf", "teks": "DI"},
        ],
    },
    {
        "urutan": 5,
        "jawaban_utama": "KATAK TEGUH",
        "petunjuk": "Amfibi hijau kecil yang tetap kokoh bertahan meski hujan deras.",
        "rebus": [
            {"tipe": "ikon", "kode_hex": "1f438", "kata": "KATAK", "coret": None},
            {"tipe": "ikon", "kode_hex": "1f95a", "kata": "TELUR", "coret": "LUR"},
            {"tipe": "huruf", "teks": "GUH"},
        ],
    },
]


def generate_samples() -> Path:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    images_dir = OUT_DIR / "images"
    images_dir.mkdir(parents=True, exist_ok=True)

    # Bersihkan PNG lama agar folder hanya memuat sampel format terbaru
    for old_png in images_dir.glob("*.png"):
        old_png.unlink()

    icons_by_hex = {}
    icons_by_id = {}
    for idx, ic in enumerate(SEED_ICONS, start=1):
        rec = {"id": idx, **ic}
        icons_by_hex[ic["kode_hex"]] = rec
        icons_by_id[idx] = rec

    records = []
    for sample in ACCEPTANCE_SAMPLES:
        rebus_cells = sample["rebus"]
        img_name = slugify_filename(sample["jawaban_utama"])
        img_path = images_dir / img_name

        render_rebus_card(
            rebus_cells,
            icons_by_id,
            img_path,
            jawaban_utama=sample["jawaban_utama"],
            bg_color=BG_COLOR_CREAM,
            icons_by_hex=icons_by_hex,
        )

        desc = build_neutral_visual_description(
            rebus_cells,
            icons_by_id=icons_by_id,
            icons_by_hex=icons_by_hex,
            language="id",
            neutral_mode=True,
        )
        expl = build_explanation(
            rebus_cells,
            sample["jawaban_utama"],
            icons_by_id=icons_by_id,
            icons_by_hex=icons_by_hex,
            language="id",
        )
        score = calculate_difficulty_score(
            rebus_cells, sample["jawaban_utama"], icons_by_hex=icons_by_hex
        )
        val = validate_draft(
            jawaban_utama=sample["jawaban_utama"],
            petunjuk=sample["petunjuk"],
            deskripsi_visual=desc,
            rebus=rebus_cells,
            varian_jawaban=[],
            batas_huruf=17,
            kata_min=2,
            kata_maks=4,
            icons_by_hex=icons_by_hex,
            neutral_mode=True,
            penjelasan=expl,
            kesulitan="Sedang",
        )
        assert val["status"] == "lolos", f"Validasi gagal untuk {sample['jawaban_utama']}: {val}"

        records.append(
            {
                "urutan": sample["urutan"],
                "kesulitan_skor": score,
                "jawaban_utama": sample["jawaban_utama"],
                "deskripsi_visual": desc,
                "kesulitan": "Sedang",
                "varian_jawaban": [],
                "petunjuk": sample["petunjuk"],
                "penjelasan": expl,
                "gambar": img_name,
                "rebus": export_rebus_cells(rebus_cells),
                "validasi": {
                    "huruf": val["huruf"],
                    "kata": val["kata"],
                    "duplikat": val["duplikat"],
                    "bocor": val["bocor"],
                },
            }
        )

    assign_difficulties(records, {"Mudah": 2, "Sedang": 2, "Sulit": 1})

    export_payload = [
        {
            "jawaban_utama": r["jawaban_utama"],
            "deskripsi_visual": r["deskripsi_visual"],
            "kesulitan": r["kesulitan"],
            "varian_jawaban": r["varian_jawaban"],
            "petunjuk": r["petunjuk"],
            "penjelasan": r["penjelasan"],
            "gambar": r["gambar"],
            "rebus": r["rebus"],
            "validasi": r["validasi"],
        }
        for r in records
    ]

    json_text = serialize_questions_json(export_payload)
    csv_text = serialize_questions_csv(export_payload)

    (OUT_DIR / "acceptance_5_questions.json").write_text(json_text, encoding="utf-8")
    (OUT_DIR / "acceptance_5_questions.csv").write_text(csv_text, encoding="utf-8")

    zip_path = OUT_DIR / "acceptance_5_questions.zip"
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("soal_disetujui.json", json_text)
        zf.writestr("soal_disetujui.csv", csv_text)
        attr = PROJECT_ROOT / "ATTRIBUTION"
        if attr.exists():
            zf.writestr("ATTRIBUTION.txt", attr.read_text(encoding="utf-8"))
        for r in export_payload:
            zf.write(images_dir / r["gambar"], arcname=f"images/{r['gambar']}")

    print(f"Contoh ekspor 5 soal (gaya 2x2 merah di latar krem) selesai di: {OUT_DIR}")
    return OUT_DIR


if __name__ == "__main__":
    generate_samples()
