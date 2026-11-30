"""FileAdminClient: implementasi bawaan berbasis file CSV dan JSON."""

from __future__ import annotations

import csv
import io
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from backend.core.normalizer import normalize_answer_display, normalize_for_comparison
from backend.services.admin.base import AdminClient

EXPORT_COLUMNS = [
    "jawaban_utama",
    "deskripsi_visual",
    "kesulitan",
    "varian_jawaban",
    "petunjuk",
    "penjelasan",
    "gambar",
    "rebus",
    "validasi",
]


def serialize_questions_json(questions: list[dict[str, Any]]) -> str:
    """Serialisasi daftar soal ke teks JSON rapi sesuai format keluaran master prompt."""
    return json.dumps(questions, ensure_ascii=False, indent=2)


def serialize_questions_csv(questions: list[dict[str, Any]]) -> str:
    """Serialisasi daftar soal ke teks CSV dengan kolom yang sama (rebus diserialisasi sebagai teks)."""
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=EXPORT_COLUMNS)
    writer.writeheader()
    for q in questions:
        row = {
            "jawaban_utama": q.get("jawaban_utama", ""),
            "deskripsi_visual": q.get("deskripsi_visual", ""),
            "kesulitan": q.get("kesulitan", ""),
            "varian_jawaban": "\n".join(q.get("varian_jawaban") or []),
            "petunjuk": q.get("petunjuk", ""),
            "penjelasan": q.get("penjelasan", ""),
            "gambar": q.get("gambar") or "",
            "rebus": json.dumps(q.get("rebus") or [], ensure_ascii=False),
            "validasi": json.dumps(q.get("validasi") or {}, ensure_ascii=False),
        }
        writer.writerow(row)
    return buffer.getvalue()


class FileAdminClient(AdminClient):
    """Membaca daftar soal eksisting dari CSV dan menulis hasil soal ke JSON/CSV lokal."""

    def __init__(self, data_dir: str | Path) -> None:
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.existing_csv_path = self.data_dir / "existing_questions.csv"
        self.packages_json_path = self.data_dir / "packages.json"
        self.exports_dir = self.data_dir / "exports"
        self.exports_dir.mkdir(parents=True, exist_ok=True)

    def get_packages(self) -> list[dict[str, Any]]:
        if not self.packages_json_path.exists():
            return []
        with self.packages_json_path.open("r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, list) else []

    def get_existing_questions(
        self, csv_path: str | Path | None = None
    ) -> list[dict[str, Any]]:
        target = Path(csv_path) if csv_path else self.existing_csv_path
        if not target.exists():
            return []

        items: list[dict[str, Any]] = []
        with target.open("r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                jawaban_raw = (
                    row.get("jawaban")
                    or row.get("jawaban_utama")
                    or row.get("answer")
                    or ""
                ).strip()
                if not jawaban_raw:
                    continue
                jawaban_disp = normalize_answer_display(jawaban_raw)
                items.append(
                    {
                        "jawaban": jawaban_disp,
                        "jawaban_norm": normalize_for_comparison(jawaban_disp),
                        "paket_id": int(row["paket_id"])
                        if row.get("paket_id") and str(row["paket_id"]).isdigit()
                        else None,
                        "sumber": (row.get("sumber") or "admin").strip(),
                    }
                )
        return items

    def create_question(self, question: dict[str, Any]) -> dict[str, Any]:
        """Simpan satu soal ke berkas JSONL/JSON lokal sebagai simulasi pengiriman ke admin."""
        ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S_%f")
        out_path = self.exports_dir / f"question_{ts}.json"
        out_path.write_text(
            json.dumps(question, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        return {"status": "tersimpan_file", "path": str(out_path)}

    def send_questions(
        self,
        questions: list[dict[str, Any]],
        batch_name: str | None = None,
        fmt: str = "json",
    ) -> dict[str, Any]:
        """Tulis batch soal yang disetujui ke file JSON dan CSV di direktori exports."""
        ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        slug = (batch_name or f"batch_{ts}").replace(" ", "_")

        json_path = self.exports_dir / f"{slug}.json"
        csv_path = self.exports_dir / f"{slug}.csv"

        json_path.write_text(serialize_questions_json(questions), encoding="utf-8")
        csv_path.write_text(serialize_questions_csv(questions), encoding="utf-8")

        return {
            "mode": "file",
            "terkirim": len(questions),
            "json_path": str(json_path),
            "csv_path": str(csv_path),
        }
