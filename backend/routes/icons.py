"""Endpoint pengelolaan katalog ikon (/api/icons), generate ikon AI/Twemoji, dan unggah SVG custom."""

from __future__ import annotations

import re
from pathlib import Path

from flask import Blueprint, Response, current_app, jsonify, request
from flask_jwt_extended import jwt_required

from backend.core.image_renderer import (
    DEFAULT_CACHE_DIR,
    ImageRenderError,
    get_twemoji_svg,
)
from backend.extensions import db
from backend.models import Icon
from backend.services.llm import LLMError, get_llm_provider

icons_bp = Blueprint("icons", __name__, url_prefix="/api/icons")

_SAFE_HEX_RE = re.compile(r"^[a-z0-9_-]{2,64}$")


def _cache_dir() -> Path:
    return Path(current_app.config.get("TWEMOJI_CACHE_DIR", str(DEFAULT_CACHE_DIR)))


@icons_bp.get("/<string:kode_hex>/svg")
@jwt_required()
def get_icon_svg_file(kode_hex: str):
    """Sajikan berkas SVG lokal (cache Twemoji atau ikon custom yang diunggah)."""
    code = (kode_hex or "").strip().lower()
    if not _SAFE_HEX_RE.match(code):
        return jsonify({"error": "kode_hex tidak valid."}), 400
    svg_file = _cache_dir() / f"{code}.svg"
    if not svg_file.exists():
        try:
            data = get_twemoji_svg(code, cache_dir=_cache_dir(), timeout=10)
            return Response(data, status=200, mimetype="image/svg+xml")
        except ImageRenderError:
            return jsonify({"error": "SVG ikon belum tersedia."}), 404
    return Response(svg_file.read_bytes(), status=200, mimetype="image/svg+xml")


@icons_bp.post("/generate")
@jwt_required()
def generate_icon_suggestion():
    """Generate otomatis metadata ikon (kode_hex Twemoji, nama ID/EN, deskripsi netral) dari nama benda."""
    data = request.get_json(silent=True) or {}
    query = str(data.get("query", "") or "").strip()
    if not query:
        return jsonify({"error": "Nama benda/ikon wajib diisi."}), 400

    try:
        llm = get_llm_provider(current_app.config)
        suggestion = llm.suggest_icon_metadata(query)
    except LLMError as exc:
        return jsonify({"error": f"Gagal generate metadata ikon: {exc}"}), 502

    kode_hex = suggestion.get("kode_hex", "").strip().lower()
    svg_cached = False
    if kode_hex and _SAFE_HEX_RE.match(kode_hex):
        try:
            get_twemoji_svg(kode_hex, cache_dir=_cache_dir(), timeout=10)
            svg_cached = True
        except ImageRenderError:
            svg_cached = False

    already_exists = bool(
        kode_hex and Icon.query.filter_by(kode_hex=kode_hex).first()
    )
    return (
        jsonify(
            {
                "suggestion": suggestion,
                "svg_cached": svg_cached,
                "already_exists": already_exists,
            }
        ),
        200,
    )


@icons_bp.get("")
@jwt_required()
def list_icons():
    q = str(request.args.get("q", "")).strip().lower()
    tag = str(request.args.get("tag", "")).strip().lower()

    icons = Icon.query.order_by(Icon.id).all()
    results = []
    for ic in icons:
        d = ic.to_dict()
        if q:
            haystack = " ".join(
                [d["nama_id"], d["nama_en"], d["kode_hex"]]
                + [str(s) for s in d["sinonim"]]
            ).lower()
            if q not in haystack:
                continue
        if tag and tag not in [str(t).lower() for t in d["tag"]]:
            continue
        results.append(d)

    return jsonify({"icons": results, "total": len(results)}), 200


@icons_bp.post("")
@jwt_required()
def create_icon():
    data = request.get_json(silent=True) or {}
    kode_hex = str(data.get("kode_hex", "")).strip().lower()
    nama_id = str(data.get("nama_id", "")).strip().lower()
    deskripsi_netral = str(data.get("deskripsi_netral", "")).strip()

    if not kode_hex or not nama_id or not deskripsi_netral:
        return (
            jsonify(
                {"error": "kode_hex, nama_id, dan deskripsi_netral wajib diisi."}
            ),
            400,
        )

    if Icon.query.filter_by(kode_hex=kode_hex).first():
        return jsonify({"error": f"Ikon dengan kode_hex '{kode_hex}' sudah ada."}), 409

    svg_content = str(data.get("svg_content", "") or "").strip()
    if svg_content:
        if "<svg" not in svg_content.lower():
            return jsonify({"error": "Berkas SVG custom harus berisi elemen <svg> valid."}), 400
        if not _SAFE_HEX_RE.match(kode_hex):
            return jsonify({"error": "kode_hex hanya boleh berisi huruf kecil, angka, '-', atau '_'."}), 400
        target_dir = _cache_dir()
        target_dir.mkdir(parents=True, exist_ok=True)
        (target_dir / f"{kode_hex}.svg").write_text(svg_content, encoding="utf-8")
    else:
        try:
            get_twemoji_svg(kode_hex, cache_dir=_cache_dir(), timeout=10)
        except ImageRenderError:
            pass

    icon = Icon(
        kode_hex=kode_hex,
        nama_id=nama_id,
        kata_utama=str(data.get("kata_utama") or nama_id).strip().lower(),
        ambigu=bool(data.get("ambigu", False)),
        sinonim=data.get("sinonim") or [],
        nama_en=str(data.get("nama_en", "")).strip().lower(),
        deskripsi_netral=deskripsi_netral,
        deskripsi_netral_en=str(data.get("deskripsi_netral_en", "")).strip(),
        tag=data.get("tag") or [],
    )
    db.session.add(icon)
    db.session.commit()
    return jsonify(icon.to_dict()), 201


@icons_bp.patch("/<int:icon_id>")
@jwt_required()
def update_icon(icon_id: int):
    icon = db.session.get(Icon, icon_id)
    if not icon:
        return jsonify({"error": "Ikon tidak ditemukan."}), 404

    data = request.get_json(silent=True) or {}
    for field in (
        "kode_hex",
        "nama_id",
        "kata_utama",
        "ambigu",
        "sinonim",
        "nama_en",
        "deskripsi_netral",
        "deskripsi_netral_en",
        "tag",
    ):
        if field in data:
            val = bool(data[field]) if field == "ambigu" else data[field]
            setattr(icon, field, val)

    db.session.commit()
    return jsonify(icon.to_dict()), 200


@icons_bp.delete("/<int:icon_id>")
@jwt_required()
def delete_icon(icon_id: int):
    icon = db.session.get(Icon, icon_id)
    if not icon:
        return jsonify({"error": "Ikon tidak ditemukan."}), 404

    db.session.delete(icon)
    db.session.commit()
    return jsonify({"status": "dihapus", "id": icon_id}), 200
