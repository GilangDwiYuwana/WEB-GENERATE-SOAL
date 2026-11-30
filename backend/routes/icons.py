"""Endpoint pengelolaan katalog ikon (/api/icons)."""

from __future__ import annotations

from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required

from backend.extensions import db
from backend.models import Icon

icons_bp = Blueprint("icons", __name__, url_prefix="/api/icons")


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
