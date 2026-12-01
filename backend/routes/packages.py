"""Endpoint paket soal (/api/packages) dengan deteksi otomatis lanjutan nomor Volume."""

from __future__ import annotations

import re

from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required

from backend.extensions import db
from backend.models import GenerationJob, Package

packages_bp = Blueprint("packages", __name__, url_prefix="/api/packages")

# Volume terakhir yang sudah terbit per seri paket (agar otomatis melanjutkan ke Vol. berikutnya)
BASELINE_PACKAGE_VOLUMES: dict[str, int] = {
    "English - Beginner": 37,
    "Tebak Kata dan Huruf": 4,
    "Tebak Kata Gabungan": 3,
    "Tebak Logika Visual": 7,
    "Tebak Makanan dan Hewan": 5,
    "Tebak Peribahasa Populer": 4,
    "Tebak Sekolah dan Profesi": 3,
    "Tebak Teknologi dan Internet": 5,
    "Tebak Tempat dan Alam": 4,
    "Tebak Ungkapan Sehari-hari": 18,
    "Pilot ilustrasi objek · review privat": 0,
    "Minangkabau — Kata Sehari-hari": 0,
}

_VOL_NUM_RE = re.compile(r"vol\.?\s*(\d+)", re.IGNORECASE)


def _compute_next_volume_for_package(pkg: Package) -> tuple[int, str]:
    baseline = BASELINE_PACKAGE_VOLUMES.get(pkg.nama, 0)
    max_vol = baseline
    rows = (
        db.session.query(GenerationJob.nama_volume)
        .filter(GenerationJob.paket_id == pkg.id)
        .all()
    )
    for (vol_name,) in rows:
        if not vol_name:
            continue
        m = _VOL_NUM_RE.search(str(vol_name))
        if m:
            num = int(m.group(1))
            if num > max_vol:
                max_vol = num
    return max_vol, f"Vol. {max_vol + 1}"


def _serialize_package(pkg: Package) -> dict:
    data = pkg.to_dict()
    latest_vol, next_vol = _compute_next_volume_for_package(pkg)
    data["latest_volume"] = latest_vol
    data["next_volume"] = next_vol
    return data


@packages_bp.get("")
@jwt_required()
def list_packages():
    packages = Package.query.order_by(Package.id).all()
    return jsonify({"packages": [_serialize_package(p) for p in packages]}), 200


@packages_bp.get("/<int:package_id>")
@jwt_required()
def get_package(package_id: int):
    pkg = db.session.get(Package, package_id)
    if not pkg:
        return jsonify({"error": "Paket tidak ditemukan."}), 404
    return jsonify(_serialize_package(pkg)), 200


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
