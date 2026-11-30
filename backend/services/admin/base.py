"""Antarmuka AdminClient untuk membaca dan mengirim soal ke web admin."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class AdminClientError(RuntimeError):
    """Galat saat berkomunikasi dengan adapter web admin."""


class AdminClient(ABC):
    """Antarmuka adapter web admin dengan dua implementasi: FileAdminClient dan HttpAdminClient."""

    @abstractmethod
    def get_packages(self) -> list[dict[str, Any]]:
        """Ambil daftar paket soal dari sumber admin."""

    @abstractmethod
    def get_existing_questions(self) -> list[dict[str, Any]]:
        """Ambil daftar soal yang sudah ada dari sumber admin."""

    @abstractmethod
    def create_question(self, question: dict[str, Any]) -> dict[str, Any]:
        """Kirim atau simpan satu soal terverifikasi ke web admin."""

    def send_questions(
        self, questions: list[dict[str, Any]], batch_name: str | None = None
    ) -> dict[str, Any]:
        """Kirim sekumpulan soal sekaligus (default memanggil create_question satu per satu)."""
        results = [self.create_question(q) for q in questions]
        return {
            "terkirim": len(results),
            "batch": batch_name,
            "detail": results,
        }
