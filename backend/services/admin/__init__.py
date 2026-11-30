"""Adapter integrasi web admin (FileAdminClient dan HttpAdminClient)."""

from backend.services.admin.base import AdminClient, AdminClientError
from backend.services.admin.factory import get_admin_client
from backend.services.admin.file_client import (
    EXPORT_COLUMNS,
    FileAdminClient,
    serialize_questions_csv,
    serialize_questions_json,
)
from backend.services.admin.http_client import HttpAdminClient

__all__ = [
    "AdminClient",
    "AdminClientError",
    "EXPORT_COLUMNS",
    "FileAdminClient",
    "HttpAdminClient",
    "get_admin_client",
    "serialize_questions_csv",
    "serialize_questions_json",
]
