"""Endpoint pengelolaan katalog ikon (/api/icons), generate ikon AI/Twemoji, dan unggah SVG custom."""

from __future__ import annotations

import re
from pathlib import Path

from flask import Blueprint, Response, current_app, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required

from backend.core.image_renderer import (
    DEFAULT_CACHE_DIR,
    ImageRenderError,
    get_twemoji_svg,
)
from backend.extensions import db
from backend.models import Icon
from backend.services.generator_service import get_runtime_settings
from backend.services.llm import LLMError, get_llm_provider
from backend.services.usage_service import get_usage_snapshot, record_llm_usage_summary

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
    """Generate otomatis metadata ikon (Twemoji atau kartun SVG AI 512x512) dari nama objek + arahan."""
    data = request.get_json(silent=True) or {}
    query = str(data.get("query", "") or "").strip()
    arahan = str(data.get("arahan", "") or "").strip()
    mode = str(data.get("mode", "twemoji") or "twemoji").strip().lower()
    if not query:
        return jsonify({"error": "Nama benda/ikon wajib diisi."}), 400

    runtime_settings = get_runtime_settings()
    try:
        llm = get_llm_provider(current_app.config, runtime_settings=runtime_settings)
        llm.reset_usage()
        if mode == "ai_svg":
            suggestion = llm.generate_ai_icon_asset(query, arahan=arahan)
        else:
            suggestion = llm.suggest_icon_metadata(query)
        record_llm_usage_summary(llm.get_usage_summary())
    except LLMError as exc:
        return jsonify({"error": f"Gagal generate metadata ikon: {exc}"}), 502

    kode_hex = suggestion.get("kode_hex", "").strip().lower()
    svg_cached = False
    if mode == "ai_svg" and suggestion.get("svg_content"):
        svg_cached = "<svg" in str(suggestion["svg_content"]).lower()
    elif kode_hex and _SAFE_HEX_RE.match(kode_hex):
        try:
            get_twemoji_svg(kode_hex, cache_dir=_cache_dir(), timeout=10)
            svg_cached = True
        except ImageRenderError:
            svg_cached = False

    already_exists = bool(
        kode_hex and Icon.query.filter_by(kode_hex=kode_hex).first()
    )
    identity = str(get_jwt_identity() or request.remote_addr)
    return (
        jsonify(
            {
                "suggestion": suggestion,
                "svg_cached": svg_cached,
                "already_exists": already_exists,
                "mode": mode,
                "token_usage": get_usage_snapshot(
                    user_identity=identity, runtime_settings=runtime_settings
                ),
            }
        ),
        200,
    )


@icons_bp.post("/generate-batch")
@jwt_required()
def generate_icon_batch():
    """Generate hingga 50 ikon/aset AI baru (random atau tema/daftar) dan pastikan belum ada di katalog."""
    data = request.get_json(silent=True) or {}
    query = str(data.get("query", "") or "").strip()
    count = max(1, min(50, int(data.get("count") or 50)))
    use_ai_svg = bool(data.get("use_ai_svg", False))

    runtime_settings = get_runtime_settings()
    try:
        llm = get_llm_provider(current_app.config, runtime_settings=runtime_settings)
        llm.reset_usage()
    except LLMError as exc:
        return jsonify({"error": f"Gagal menyiapkan provider AI: {exc}"}), 502

    existing_rows = Icon.query.all()
    existing_hexes: set[str] = {
        str(ic.kode_hex or "").strip().lower() for ic in existing_rows if ic.kode_hex
    }
    existing_names: set[str] = set()
    for ic in existing_rows:
        for val in (ic.nama_id, ic.kata_utama, ic.nama_en):
            clean_val = str(val or "").strip().lower()
            if clean_val:
                existing_names.add(clean_val)

    target_dir = _cache_dir()
    target_dir.mkdir(parents=True, exist_ok=True)

    created: list[dict] = []
    skipped = 0
    explicit_tokens = [t.strip() for t in query.split(",") if t.strip()]
    is_explicit_list = len(explicit_tokens) > 1
    max_rounds = 1 if is_explicit_list else max(3, (count // 6) + 3)

    for _round_idx in range(max_rounds):
        remaining = count - len(created)
        if remaining <= 0:
            break

        chunk_size = (
            min(remaining, len(explicit_tokens))
            if is_explicit_list
            else (min(8, remaining + 2) if use_ai_svg else min(15, remaining + 4))
        )

        try:
            if use_ai_svg:
                suggestions = llm.generate_ai_icon_asset_batch(
                    query,
                    count=chunk_size,
                    avoid_names=sorted(existing_names),
                    avoid_hexes=sorted(existing_hexes),
                )
            else:
                suggestions = llm.suggest_icon_batch(
                    query,
                    count=chunk_size,
                    avoid_names=sorted(existing_names),
                    avoid_hexes=sorted(existing_hexes),
                )
        except LLMError as exc:
            if created:
                break
            return jsonify({"error": f"Gagal generate batch ikon AI: {exc}"}), 502

        if not suggestions:
            break

        added_in_round = 0
        for s in suggestions:
            if len(created) >= count:
                break
            kode_hex = str(s.get("kode_hex", "")).strip().lower()
            nama_id = str(s.get("nama_id", "")).strip().lower()
            kata_utama = str(s.get("kata_utama") or nama_id).strip().lower()
            nama_en = str(s.get("nama_en", "")).strip().lower()
            deskripsi_netral = str(s.get("deskripsi_netral", "")).strip()

            if not kode_hex or not nama_id or not deskripsi_netral:
                skipped += 1
                continue
            if not _SAFE_HEX_RE.match(kode_hex):
                skipped += 1
                continue
            if (
                kode_hex in existing_hexes
                or nama_id in existing_names
                or kata_utama in existing_names
            ):
                skipped += 1
                continue

            svg_content = str(s.get("svg_content", "") or "").strip()
            if svg_content and "<svg" in svg_content.lower():
                (target_dir / f"{kode_hex}.svg").write_text(svg_content, encoding="utf-8")
            else:
                try:
                    get_twemoji_svg(kode_hex, cache_dir=target_dir, timeout=10)
                except ImageRenderError:
                    # Fallback ke aset SVG AI jika kode Twemoji belum tersedia (404/offline)
                    try:
                        ai_fallback = llm.generate_ai_icon_asset(nama_id)
                        fb_svg = str(ai_fallback.get("svg_content", "") or "").strip()
                        if fb_svg and "<svg" in fb_svg.lower():
                            kode_hex = f"ai_{re.sub(r'[^a-z0-9]+', '_', nama_id).strip('_') or 'asset'}"[:64]
                            if kode_hex in existing_hexes:
                                kode_hex = f"{kode_hex}_{len(existing_hexes) + 1}"[:64]
                            (target_dir / f"{kode_hex}.svg").write_text(fb_svg, encoding="utf-8")
                        else:
                            skipped += 1
                            continue
                    except LLMError:
                        skipped += 1
                        continue

            icon = Icon(
                kode_hex=kode_hex,
                nama_id=nama_id,
                kata_utama=kata_utama,
                ambigu=bool(s.get("ambigu", False)),
                sinonim=s.get("sinonim") or [],
                nama_en=nama_en,
                deskripsi_netral=deskripsi_netral,
                deskripsi_netral_en=str(s.get("deskripsi_netral_en", "")).strip(),
                tag=s.get("tag") or [],
            )
            db.session.add(icon)
            existing_hexes.add(kode_hex)
            existing_names.add(nama_id)
            existing_names.add(kata_utama)
            if nama_en:
                existing_names.add(nama_en)
            created.append(icon.to_dict())
            added_in_round += 1

        db.session.commit()
        if added_in_round == 0 and is_explicit_list:
            break

    if created:
        record_llm_usage_summary(llm.get_usage_summary())
    identity = str(get_jwt_identity() or request.remote_addr)
    return (
        jsonify(
            {
                "created": [ic["nama_id"] for ic in created],
                "created_count": len(created),
                "skipped_count": skipped,
                "token_usage": get_usage_snapshot(
                    user_identity=identity, runtime_settings=runtime_settings
                ),
            }
        ),
        201,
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
