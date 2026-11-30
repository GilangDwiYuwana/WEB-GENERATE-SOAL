"""Factory pemilihan AdminClient berdasarkan variabel ADMIN_CLIENT=file|http."""

from __future__ import annotations

from typing import Mapping

from backend.services.admin.base import AdminClient, AdminClientError
from backend.services.admin.file_client import FileAdminClient
from backend.services.admin.http_client import HttpAdminClient


def get_admin_client(config: Mapping[str, object]) -> AdminClient:
    mode = str(config.get("ADMIN_CLIENT", "file")).strip().lower()
    if mode == "file":
        data_dir = str(config.get("FILE_ADMIN_DATA_DIR", "data/admin_files"))
        return FileAdminClient(data_dir=data_dir)
    if mode == "http":
        return HttpAdminClient(
            base_url=str(config.get("ADMIN_API_BASE_URL", "")),
            token=str(config.get("ADMIN_API_TOKEN", "")),
        )
    raise AdminClientError(
        f"ADMIN_CLIENT '{mode}' tidak dikenali. Pilih 'file' atau 'http'."
    )
