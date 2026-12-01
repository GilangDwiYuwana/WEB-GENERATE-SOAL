"""Model tabel generation_jobs."""

from __future__ import annotations

from datetime import datetime, timezone

from backend.extensions import db


class GenerationJob(db.Model):
    __tablename__ = "generation_jobs"

    id = db.Column(db.Integer, primary_key=True)
    paket_id = db.Column(db.Integer, db.ForeignKey("packages.id"), nullable=False)
    tema = db.Column(db.String(200), nullable=False)
    nama_volume = db.Column(db.String(100), nullable=False, default="")
    jumlah = db.Column(db.Integer, nullable=False, default=10)
    jumlah_bab = db.Column(db.Integer, nullable=False, default=1)
    catatan = db.Column(db.Text, nullable=False, default="")
    bahasa = db.Column(db.String(10), nullable=False, default="id")
    program_game = db.Column(db.String(40), nullable=False, default="universal")
    gaya_komposisi = db.Column(db.String(40), nullable=False, default="campuran")
    komposisi = db.Column(db.JSON, nullable=True)
    llm_usage = db.Column(db.JSON, nullable=True)
    status = db.Column(db.String(32), nullable=False, default="selesai")
    dibuat_pada = db.Column(
        db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc)
    )

    paket = db.relationship("Package", back_populates="jobs")
    drafts = db.relationship(
        "Draft",
        back_populates="job",
        cascade="all, delete-orphan",
        order_by="Draft.urutan",
    )

    def to_dict(self, include_drafts: bool = False) -> dict:
        data = {
            "id": self.id,
            "paket_id": self.paket_id,
            "paket_nama": self.paket.nama if self.paket else None,
            "tema": self.tema,
            "nama_volume": self.nama_volume or "",
            "jumlah": self.jumlah,
            "jumlah_bab": self.jumlah_bab or 1,
            "catatan": self.catatan,
            "bahasa": self.bahasa,
            "program_game": self.program_game or "universal",
            "gaya_komposisi": self.gaya_komposisi or "campuran",
            "komposisi": self.komposisi,
            "llm_usage": self.llm_usage,
            "status": self.status,
            "dibuat_pada": self.dibuat_pada.isoformat() if self.dibuat_pada else None,
            "jumlah_draf": len(self.drafts),
        }
        if include_drafts:
            data["drafts"] = [d.to_dict() for d in self.drafts]
        return data
