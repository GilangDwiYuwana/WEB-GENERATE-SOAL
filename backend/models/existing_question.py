"""Model tabel existing_questions untuk deteksi duplikat."""

from __future__ import annotations

from backend.extensions import db


class ExistingQuestion(db.Model):
    __tablename__ = "existing_questions"

    id = db.Column(db.Integer, primary_key=True)
    jawaban = db.Column(db.String(255), nullable=False)
    jawaban_norm = db.Column(db.String(255), nullable=False, index=True)
    paket_id = db.Column(db.Integer, db.ForeignKey("packages.id"), nullable=True)
    sumber = db.Column(db.String(32), nullable=False, default="admin")

    paket = db.relationship("Package", back_populates="existing_questions")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "jawaban": self.jawaban,
            "jawaban_norm": self.jawaban_norm,
            "paket_id": self.paket_id,
            "sumber": self.sumber,
        }
