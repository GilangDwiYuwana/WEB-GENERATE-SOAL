"""Endpoint paket soal (/api/packages)."""

from __future__ import annotations

from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required

from backend.extensions import db
from backend.models import Package

packages_bp = Blueprint("packages", __name__, url_prefix="/api/packages")


@packages_bp.get("")
@jwt_required()
def list_packages():
    packages = Package.query.order_by(Package.id).all()
    return jsonify({"packages": [p.to_dict() for p in packages]}), 200


@packages_bp.get("/<int:package_id>")
@jwt_required()
def get_package(package_id: int):
    pkg = db.session.get(Package, package_id)
    if not pkg:
        return jsonify({"error": "Paket tidak ditemukan."}), 404
    return jsonify(pkg.to_dict()), 200


@packages_bp.post("")
@jwt_required()
def create_package():
    data = request.get_json(silent=True) or {}
    nama = str(data.get("nama", "")).strip()
    if not nama:
        return jsonify({"error": "Nama paket wajib diisi."}), 400
    if Package.query.filter_by(nama=nama).first():
        return jsonify({"error": f"Paket '{nama}' sudah ada."}), 409

    pkg = Package(
        nama=nama,
        jumlah_soal=int(data.get("jumlah_soal", 10)),
        komposisi=data.get("komposisi") or {"Mudah": 4, "Sedang": 4, "Sulit": 2},
        batas_huruf=int(data.get("batas_huruf", 17)),
        kata_min=int(data.get("kata_min", 2)),
        kata_maks=int(data.get("kata_maks", 4)),
        bahasa_konten=str(data.get("bahasa_konten", "id")).strip().lower(),
        kesulitan_diizinkan=data.get("kesulitan_diizinkan")
        or ["Mudah", "Sedang", "Sulit"],
    )
    db.session.add(pkg)
    db.session.commit()
    return jsonify(pkg.to_dict()), 201
