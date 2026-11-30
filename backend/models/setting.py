"""Model tabel settings untuk menyimpan konfigurasi aplikasi yang bisa diubah."""

from __future__ import annotations

from backend.extensions import db


class Setting(db.Model):
    __tablename__ = "settings"

    kunci = db.Column(db.String(100), primary_key=True)
    nilai = db.Column(db.JSON, nullable=False)

    def to_dict(self) -> dict:
        return {"kunci": self.kunci, "nilai": self.nilai}
