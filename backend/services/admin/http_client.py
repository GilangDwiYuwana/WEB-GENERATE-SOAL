"""HttpAdminClient: kerangka adapter HTTP untuk integrasi dengan web admin yang sudah ada.

CATATAN PENTING:
Struktur API web admin yang sudah ada belum diberikan. Endpoint pada kelas ini
sengaja TIDAK dikarang. Lengkapi seluruh bagian `TODO` setelah dokumentasi resmi
API web admin tersedia.

DAFTAR INFORMASI YANG MASIH DIBUTUHKAN UNTUK MELENGKAPI HttpAdminClient:
1. Base URL produksi/staging dan mekanisme autentikasi (Bearer JWT, API Key header, atau cookie/CSRF).
2. Endpoint & skema respons daftar paket (`get_packages`), termasuk format paginasi jika ada.
3. Endpoint & skema respons daftar soal yang sudah ada (`get_existing_questions`) beserta filter paket.
4. Endpoint pembuatan soal baru (`create_question`), apakah JSON tunggal atau multipart/form-data
   untuk unggahan PNG kartu soal (atau endpoint upload media terpisah yang mengembalikan URL/ID).
5. Pemetaan tepat nama field formulir web admin: jawaban utama, deskripsi visual, tingkat kesulitan
   (termasuk nilai enum pasti seperti "Mudah"/"Sedang"/"Sulit"/"Sangat sulit"), varian jawaban,
   petunjuk, penjelasan, dan ID paket.
6. Format respons error & kode status untuk duplikat/validasi di sisi web admin.
"""

from __future__ import annotations

from typing import Any

from backend.services.admin.base import AdminClient, AdminClientError


class HttpAdminClient(AdminClient):
    """Kerangka klien HTTP ke web admin memakai ADMIN_API_BASE_URL dan ADMIN_API_TOKEN."""

    def __init__(self, base_url: str, token: str, timeout: int = 30) -> None:
        self.base_url = (base_url or "").rstrip("/")
        self.token = token or ""
        self.timeout = timeout

    def _headers(self) -> dict[str, str]:
        # TODO: Sesuaikan skema autentikasi sesuai dokumentasi web admin (Bearer / API-Key / Cookie)
        return {
            "Authorization": f"Bearer {self.token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

    def _ensure_configured(self) -> None:
        if not self.base_url or not self.token:
            raise AdminClientError(
                "ADMIN_API_BASE_URL dan ADMIN_API_TOKEN harus diatur saat menggunakan ADMIN_CLIENT=http."
            )

    def get_packages(self) -> list[dict[str, Any]]:
        """Ambil daftar paket dari API web admin.

        TODO:
        1. Ganti path endpoint sesuai dokumentasi web admin.
        2. Petakan field respons ke format internal:
           {
               "nama": item["<field_nama>"],
               "jumlah_soal": item["<field_jumlah>"],
               "komposisi": item["<field_komposisi>"],
               "batas_huruf": item["<field_batas_huruf>"],
               "kata_min": item["<field_kata_min>"],
               "kata_maks": item["<field_kata_maks>"],
               "bahasa_konten": item["<field_bahasa>"],
           }
        """
        self._ensure_configured()
        raise NotImplementedError(
            "HttpAdminClient.get_packages belum diimplementasikan. "
            "Lengkapi endpoint & pemetaan field sesuai dokumentasi API web admin."
        )

    def get_existing_questions(self) -> list[dict[str, Any]]:
        """Ambil daftar soal yang sudah ada di web admin untuk pencegahan duplikat.

        TODO:
        1. Panggil endpoint daftar soal (perhatikan paginasi bila ada).
        2. Petakan setiap item menjadi:
           {
               "jawaban": item["<field_jawaban>"],
               "paket_id": item.get("<field_paket_id>"),
               "sumber": "admin",
           }
        """
        self._ensure_configured()
        raise NotImplementedError(
            "HttpAdminClient.get_existing_questions belum diimplementasikan. "
            "Lengkapi endpoint & pemetaan field sesuai dokumentasi API web admin."
        )

    def create_question(self, question: dict[str, Any]) -> dict[str, Any]:
        """Kirim satu soal terverifikasi ke formulir/API web admin.

        Contoh pemetaan field yang mungkin diperlukan setelah dokumentasi tersedia:
            payload = {
                "<admin_answer_field>": question["jawaban_utama"],
                "<admin_visual_desc_field>": question["deskripsi_visual"],
                "<admin_difficulty_field>": question["kesulitan"],
                "<admin_variants_field>": "\\n".join(question.get("varian_jawaban", [])),
                "<admin_hint_field>": question["petunjuk"],
                "<admin_explanation_field>": question["penjelasan"],
                # TODO: Unggah file PNG gambar melalui multipart/form-data atau endpoint media
            }
        """
        self._ensure_configured()
        raise NotImplementedError(
            "HttpAdminClient.create_question belum diimplementasikan. "
            "Lengkapi endpoint, pemetaan field, dan mekanisme unggah gambar sesuai dokumentasi API web admin."
        )
