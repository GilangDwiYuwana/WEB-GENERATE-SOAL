"""Endpoint pengaturan sistem (/api/settings)."""

from __future__ import annotations

from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required

from backend.extensions import db
from backend.models import Setting
from backend.services.generator_service import get_runtime_settings

settings_bp = Blueprint("settings", __name__, url_prefix="/api/settings")


ALLOWED_MUTABLE_SETTINGS = {
    "bobot_skor",
    "warna_pastel",
    "mode_netral",
    "gaya_warna_ikon",
    "kesulitan_diizinkan",
    "gemini_model",
    "rate_limit_enabled",
}


@settings_bp.get("")
@jwt_required()
def get_settings():
    return jsonify({"settings": get_runtime_settings()}), 200


@settings_bp.patch("")
@jwt_required()
def update_settings():
    data = request.get_json(silent=True) or {}
    if not isinstance(data, dict) or not data:
        return jsonify({"error": "Body JSON pengaturan tidak valid."}), 400

    for kunci, nilai in data.items():
        key_str = str(kunci)
        if key_str not in ALLOWED_MUTABLE_SETTINGS:
            continue
        if key_str == "rate_limit_enabled":
            nilai = bool(nilai)
        elif key_str == "gemini_model":
            nilai = str(nilai or "").strip()
        row = db.session.get(Setting, key_str)
        if row:
            row.nilai = nilai
        else:
            db.session.add(Setting(kunci=key_str, nilai=nilai))

    db.session.commit()
    return jsonify({"settings": get_runtime_settings()}), 200
