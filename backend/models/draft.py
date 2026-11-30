"""Model tabel drafts."""

from __future__ import annotations

from backend.core.normalizer import count_letters, count_words, slugify_filename
from backend.core.rebus_rules import export_rebus_cells
from backend.extensions import db


class Draft(db.Model):
    __tablename__ = "drafts"

    id = db.Column(db.Integer, primary_key=True)
    job_id = db.Column(
        db.Integer, db.ForeignKey("generation_jobs.id"), nullable=False, index=True
    )
    bab = db.Column(db.Integer, nullable=False, default=1)
    urutan = db.Column(db.Integer, nullable=False, default=1)
    jawaban_utama = db.Column(db.String(255), nullable=False)
    deskripsi_visual = db.Column(db.Text, nullable=False, default="")
    kesulitan = db.Column(db.String(50), nullable=False, default="Mudah")
    kesulitan_skor = db.Column(db.Integer, nullable=False, default=0)
    kesulitan_manual = db.Column(db.Boolean, nullable=False, default=False)
    varian_jawaban = db.Column(db.JSON, nullable=False, default=list)
    petunjuk = db.Column(db.Text, nullable=False, default="")
    penjelasan = db.Column(db.Text, nullable=False, default="")
    rebus = db.Column(db.JSON, nullable=False, default=list)
    gambar_path = db.Column(db.String(255), nullable=True)
    warna_latar = db.Column(db.String(16), nullable=True)
    gambar_status = db.Column(db.String(40), nullable=False, default="otomatis")
    validasi = db.Column(db.JSON, nullable=False, default=dict)
    status = db.Column(db.String(32), nullable=False, default="draf")

    job = db.relationship("GenerationJob", back_populates="drafts")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "job_id": self.job_id,
            "bab": self.bab or 1,
            "urutan": self.urutan,
            "jawaban_utama": self.jawaban_utama,
            "jumlah_huruf": count_letters(self.jawaban_utama or ""),
            "jumlah_kata": count_words(self.jawaban_utama or ""),
            "deskripsi_visual": self.deskripsi_visual,
            "kesulitan": self.kesulitan,
            "kesulitan_skor": self.kesulitan_skor,
            "kesulitan_manual": self.kesulitan_manual,
            "varian_jawaban": self.varian_jawaban or [],
            "petunjuk": self.petunjuk,
            "penjelasan": self.penjelasan,
            "rebus": self.rebus or [],
            "gambar_path": self.gambar_path,
            "gambar_url": f"/api/drafts/{self.id}/image" if self.gambar_path else None,
            "warna_latar": self.warna_latar,
            "gambar_status": self.gambar_status,
            "validasi": self.validasi or {},
            "status": self.status,
        }

    def to_export_dict(self) -> dict:
        """Format JSON keluaran sesuai spesifikasi (struktur sel rebus 2x2 baru)."""
        rebus_export = export_rebus_cells(self.rebus or [])
        val = self.validasi or {}
        validasi_ringkas = {
            "huruf": val.get("huruf", count_letters(self.jawaban_utama or "")),
            "kata": val.get("kata", count_words(self.jawaban_utama or "")),
            "duplikat": bool(val.get("duplikat", False)),
            "bocor": bool(val.get("bocor", False)),
        }
        gambar_nama = (
            None
            if self.gambar_status == "gambar_manual"
            else slugify_filename(self.jawaban_utama or "soal")
        )
        return {
            "jawaban_utama": self.jawaban_utama,
            "deskripsi_visual": self.deskripsi_visual,
            "kesulitan": self.kesulitan,
            "varian_jawaban": self.varian_jawaban or [],
            "petunjuk": self.petunjuk,
            "penjelasan": self.penjelasan,
            "gambar": gambar_nama,
            "rebus": rebus_export,
            "validasi": validasi_ringkas,
        }
