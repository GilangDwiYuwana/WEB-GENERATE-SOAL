"""Model tabel packages."""

from __future__ import annotations

from backend.extensions import db


class Package(db.Model):
    __tablename__ = "packages"

    id = db.Column(db.Integer, primary_key=True)
    nama = db.Column(db.String(150), unique=True, nullable=False)
    jumlah_soal = db.Column(db.Integer, nullable=False, default=10)
    komposisi = db.Column(
        db.JSON, nullable=False, default=lambda: {"Mudah": 4, "Sedang": 4, "Sulit": 2}
    )
    batas_huruf = db.Column(db.Integer, nullable=False, default=17)
    kata_min = db.Column(db.Integer, nullable=False, default=2)
    kata_maks = db.Column(db.Integer, nullable=False, default=4)
    bahasa_konten = db.Column(db.String(10), nullable=False, default="id")
    kesulitan_diizinkan = db.Column(
        db.JSON, nullable=False, default=lambda: ["Mudah", "Sedang", "Sulit"]
    )

    existing_questions = db.relationship(
        "ExistingQuestion", back_populates="paket", lazy="dynamic"
    )
    jobs = db.relationship("GenerationJob", back_populates="paket", lazy="dynamic")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "nama": self.nama,
            "jumlah_soal": self.jumlah_soal,
            "komposisi": self.komposisi or {"Mudah": 4, "Sedang": 4, "Sulit": 2},
            "batas_huruf": self.batas_huruf,
            "kata_min": self.kata_min,
            "kata_maks": self.kata_maks,
            "bahasa_konten": self.bahasa_konten,
            "kesulitan_diizinkan": self.kesulitan_diizinkan
            or ["Mudah", "Sedang", "Sulit"],
        }
