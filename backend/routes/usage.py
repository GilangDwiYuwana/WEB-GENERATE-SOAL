"""Endpoint pelacakan pemakaian token LLM dan kuota rate limit (/api/usage)."""

from __future__ import annotations

from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required

from backend.services.usage_service import get_usage_snapshot

usage_bp = Blueprint("usage", __name__, url_prefix="/api")


@usage_bp.get("/usage")
@jwt_required()
def get_usage():
    identity = get_jwt_identity() or request.remote_addr
    return jsonify(get_usage_snapshot(user_identity=str(identity))), 200
