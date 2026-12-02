"""Endpoint generate, detail job, ekspor JSON/CSV, dan kirim ke web admin."""

from __future__ import annotations

from flask import Blueprint, Response, current_app, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required

from backend.core.difficulty import compute_target_composition
from backend.core.normalizer import normalize_answer_display, normalize_for_comparison
from backend.core.rate_limiter import generate_rate_limiter
from backend.core.validator import validate_package_composition
from backend.extensions import db
from backend.models import ExistingQuestion, GenerationJob, Package
from backend.services.admin import (
    AdminClientError,
    get_admin_client,
    serialize_questions_csv,
    serialize_questions_json,
)
from backend.services.generator_service import (
    build_job_export_zip,
    compare_models_generate,
    generate_job_with_drafts,
    get_runtime_settings,
    get_sorted_approved_export_data,
    rerender_job_images,
)
from backend.services.llm import LLMError, get_llm_provider
from backend.services.usage_service import get_usage_snapshot

jobs_bp = Blueprint("jobs", __name__, url_prefix="/api")


def _check_generate_rate_limit(runtime_settings: dict) -> Response | None:
    """Periksa rate limiter bila mode Pakai Limit aktif; kembalikan Response 429 jika terlampaui."""
    rate_limit_enabled = bool(runtime_settings.get("rate_limit_enabled", True))
    max_req = int(current_app.config.get("GENERATE_RATE_LIMIT_MAX", 10))
    window_sec = int(current_app.config.get("GENERATE_RATE_LIMIT_WINDOW_SECONDS", 60))
    if rate_limit_enabled and max_req > 0:
        limiter_key = f"user:{get_jwt_identity() or request.remote_addr}"
        allowed, _remaining, retry_after = generate_rate_limiter.check(
            limiter_key, max_requests=max_req, window_seconds=window_sec
        )
        if not allowed:
            resp = jsonify(
                {
                    "error": f"Terlalu banyak permintaan generate. Silakan coba lagi dalam {retry_after} detik.",
                    "retry_after": retry_after,
                }
            )
            resp.status_code = 429
            resp.headers["Retry-After"] = str(retry_after)
            return resp
    return None


def _parse_generate_request(data: dict):
    """Validasi dan normalisasi payload permintaan generate / compare."""
    paket_id = data.get("paket_id")
    if not paket_id:
        return None, (jsonify({"error": "paket_id wajib diisi."}), 400)

    package = db.session.get(Package, int(paket_id))
    if not package:
        return None, (jsonify({"error": "Paket tidak ditemukan."}), 404)

    tema = str(data.get("tema", "") or "").strip() or package.nama
    jumlah = int(data.get("jumlah") or package.jumlah_soal or 10)
    if jumlah < 1 or jumlah > 50:
        return None, (jsonify({"error": "jumlah harus antara 1 sampai 50 soal."}), 400)

    jumlah_bab = int(data.get("jumlah_bab") or 1)
    if jumlah_bab < 1 or jumlah_bab > 10:
        return None, (jsonify({"error": "jumlah_bab harus antara 1 sampai 10 bab."}), 400)

    program_game = str(data.get("program_game") or "universal").strip().lower()
    if program_game not in ("game_solo", "bermain_bersama", "daily_challenge", "universal"):
        return None, (
            jsonify(
                {
                    "error": "program_game harus 'game_solo', 'bermain_bersama', 'daily_challenge', atau 'universal'."
                }
            ),
            400,
        )

    gaya_komposisi = str(data.get("gaya_komposisi") or "campuran").strip().lower()
    if gaya_komposisi not in ("simbol_visual", "teks_warna", "campuran", "satu_gambar"):
        return None, (
            jsonify(
                {
                    "error": "gaya_komposisi harus 'simbol_visual', 'teks_warna', 'campuran', atau 'satu_gambar'."
                }
            ),
            400,
        )

    return {
        "package": package,
        "tema": tema,
        "jumlah": jumlah,
        "jumlah_bab": jumlah_bab,
        "nama_volume": str(data.get("nama_volume", "") or "").strip(),
        "catatan": str(data.get("catatan", "") or ""),
        "bahasa": data.get("bahasa"),
        "komposisi_override": data.get("komposisi"),
        "gaya_warna_ikon": data.get("gaya_warna_ikon"),
        "program_game": program_game,
        "gaya_komposisi": gaya_komposisi,
    }, None


def _job_composition_summary(job: GenerationJob) -> dict:
    package = job.paket
    base_comp = job.komposisi or (package.komposisi if package else None)
    target_comp = compute_target_composition(
        len(job.drafts),
        base_composition=base_comp,
        allowed_levels=package.kesulitan_diizinkan if package else None,
    )
    active_levels = [d.kesulitan for d in job.drafts if d.status != "ditolak"]
    approved_levels = [d.kesulitan for d in job.drafts if d.status == "disetujui"]

    by_bab: dict[int, list] = {}
    for d in job.drafts:
        by_bab.setdefault(d.bab or 1, []).append(d)

    komposisi_per_bab = {}
    for bab_num, bab_drafts in sorted(by_bab.items()):
        bab_target = compute_target_composition(
            len(bab_drafts),
            base_composition=(
                package.komposisi if (job.jumlah_bab or 1) > 1 and package else base_comp
            ),
            allowed_levels=package.kesulitan_diizinkan if package else None,
        )
        bab_approved = [d.kesulitan for d in bab_drafts if d.status == "disetujui"]
        komposisi_per_bab[str(bab_num)] = {
            "bab": bab_num,
            "jumlah": len(bab_drafts),
            "disetujui": len(bab_approved),
            "target": bab_target,
            "komposisi_disetujui": validate_package_composition(bab_approved, bab_target),
        }

    return {
        "target_komposisi": target_comp,
        "komposisi_draf": validate_package_composition(active_levels, target_comp),
        "komposisi_disetujui": validate_package_composition(approved_levels, target_comp),
        "komposisi_per_bab": komposisi_per_bab,
        "jumlah_disetujui": len(approved_levels),
        "jumlah_total": len(job.drafts),
    }


@jobs_bp.post("/generate")
@jwt_required()
def generate_questions():
    runtime_settings = get_runtime_settings()
    rate_resp = _check_generate_rate_limit(runtime_settings)
    if rate_resp is not None:
        return rate_resp

    data = request.get_json(silent=True) or {}
    parsed, err_resp = _parse_generate_request(data)
    if err_resp is not None:
        return err_resp

    try:
        llm = get_llm_provider(current_app.config, runtime_settings=runtime_settings)
        job, summary = generate_job_with_drafts(
            package=parsed["package"],
            tema=parsed["tema"],
            jumlah=parsed["jumlah"],
            catatan=parsed["catatan"],
            bahasa=parsed["bahasa"],
            komposisi_override=parsed["komposisi_override"],
            llm=llm,
            jumlah_bab=parsed["jumlah_bab"],
            nama_volume=parsed["nama_volume"],
            gaya_warna_ikon=(
                str(parsed["gaya_warna_ikon"]).strip()
                if parsed["gaya_warna_ikon"]
                else None
            ),
            program_game=parsed["program_game"],
            gaya_komposisi=parsed["gaya_komposisi"],
        )
    except LLMError as exc:
        return jsonify({"error": f"Gagal memanggil AI: {exc}"}), 502

    identity = str(get_jwt_identity() or request.remote_addr)
    return (
        jsonify(
            {
                "job": job.to_dict(include_drafts=True),
                "ringkasan": summary,
                "token_usage": get_usage_snapshot(
                    user_identity=identity, runtime_settings=runtime_settings
                ),
            }
        ),
        201,
    )


@jobs_bp.post("/generate/compare")
@jwt_required()
def compare_generate_models():
    """Jalankan input yang sama ke 2+ model untuk membandingkan hasil, struktur, token, dan durasi."""
    runtime_settings = get_runtime_settings()
    rate_resp = _check_generate_rate_limit(runtime_settings)
    if rate_resp is not None:
        return rate_resp

    data = request.get_json(silent=True) or {}
    raw_models = data.get("models")
    if not isinstance(raw_models, list):
        return jsonify({"error": "models wajib berupa daftar minimal 2 model."}), 400
    models = [str(m).strip() for m in raw_models if str(m).strip()]
    if len(models) < 2:
        return jsonify({"error": "Pilih minimal 2 model untuk dibandingkan."}), 400

    parsed, err_resp = _parse_generate_request(data)
    if err_resp is not None:
        return err_resp

    comp_result = compare_models_generate(
        models=models,
        package=parsed["package"],
        tema=parsed["tema"],
        jumlah=parsed["jumlah"],
        catatan=parsed["catatan"],
        bahasa=parsed["bahasa"],
        komposisi_override=parsed["komposisi_override"],
        jumlah_bab=parsed["jumlah_bab"],
        program_game=parsed["program_game"],
        gaya_komposisi=parsed["gaya_komposisi"],
    )
    identity = str(get_jwt_identity() or request.remote_addr)
    return (
        jsonify(
            {
                **comp_result,
                "token_usage": get_usage_snapshot(
                    user_identity=identity, runtime_settings=runtime_settings
                ),
            }
        ),
        200,
    )


@jobs_bp.get("/jobs")
@jwt_required()
def list_jobs():
    jobs = GenerationJob.query.order_by(GenerationJob.id.desc()).limit(50).all()
    return jsonify({"jobs": [j.to_dict() for j in jobs]}), 200


@jobs_bp.get("/jobs/<int:job_id>")
@jwt_required()
def get_job(job_id: int):
    job = db.session.get(GenerationJob, job_id)
    if not job:
        return jsonify({"error": "Job tidak ditemukan."}), 404

    return (
        jsonify(
            {
                "job": job.to_dict(include_drafts=True),
                "ringkasan": _job_composition_summary(job),
            }
        ),
        200,
    )


@jobs_bp.post("/jobs/<int:job_id>/rerender-images")
@jwt_required()
def rerender_job_all_images(job_id: int):
    job = db.session.get(GenerationJob, job_id)
    if not job:
        return jsonify({"error": "Job tidak ditemukan."}), 404

    data = request.get_json(silent=True) or {}
    mode = str(data.get("gaya_warna_ikon") or "").strip().lower() or None
    if mode and mode not in ("natural", "red_monochrome"):
        return jsonify({"error": "gaya_warna_ikon harus 'natural' atau 'red_monochrome'."}), 400

    count = rerender_job_images(job, icon_color_mode=mode)
    return (
        jsonify(
            {
                "rendered": count,
                "gaya_warna_ikon": mode,
                "job": job.to_dict(include_drafts=True),
                "ringkasan": _job_composition_summary(job),
            }
        ),
        200,
    )


@jobs_bp.get("/jobs/<int:job_id>/export")
@jwt_required()
def export_job(job_id: int):
    job = db.session.get(GenerationJob, job_id)
    if not job:
        return jsonify({"error": "Job tidak ditemukan."}), 404

    fmt = str(request.args.get("format", "json")).strip().lower()
    if fmt not in ("json", "csv", "zip", "zip_json", "zip_csv"):
        return (
            jsonify(
                {
                    "error": "Parameter format harus 'json', 'csv', 'zip', 'zip_json', atau 'zip_csv'."
                }
            ),
            400,
        )

    approved_items = get_sorted_approved_export_data(job)

    if fmt == "json":
        payload = serialize_questions_json(approved_items)
        return Response(
            payload,
            status=200,
            mimetype="application/json; charset=utf-8",
            headers={
                "Content-Disposition": f'attachment; filename="job_{job.id}_approved.json"'
            },
        )

    if fmt == "csv":
        csv_text = serialize_questions_csv(approved_items)
        return Response(
            csv_text,
            status=200,
            mimetype="text/csv; charset=utf-8",
            headers={
                "Content-Disposition": f'attachment; filename="job_{job.id}_approved.csv"'
            },
        )

    # Ekspor ZIP berisi JSON atau CSV + seluruh gambar PNG soal disetujui + ATTRIBUTION
    data_format = str(request.args.get("data_format", "")).strip().lower()
    if fmt == "zip_csv" or data_format == "csv":
        chosen_data = "csv"
    else:
        chosen_data = "json"

    zip_bytes = build_job_export_zip(job, data_format=chosen_data)
    return Response(
        zip_bytes,
        status=200,
        mimetype="application/zip",
        headers={
            "Content-Disposition": f'attachment; filename="job_{job.id}_approved_{chosen_data}.zip"'
        },
    )


@jobs_bp.post("/jobs/<int:job_id>/send-to-admin")
@jwt_required()
def send_job_to_admin(job_id: int):
    job = db.session.get(GenerationJob, job_id)
    if not job:
        return jsonify({"error": "Job tidak ditemukan."}), 404

    approved_items = get_sorted_approved_export_data(job)
    if not approved_items:
        return (
            jsonify(
                {"error": "Belum ada draf berstatus 'disetujui' untuk dikirim ke web admin."}
            ),
            400,
        )

    try:
        client = get_admin_client(current_app.config)
        result = client.send_questions(approved_items, batch_name=f"job_{job.id}")
    except (AdminClientError, NotImplementedError) as exc:
        return jsonify({"error": str(exc)}), 501

    # Catat soal yang sudah dikirim ke existing_questions (sumber="generator") agar tidak duplikat lagi
    existing_norms = {
        row[0] for row in db.session.query(ExistingQuestion.jawaban_norm).all()
    }
    added_existing = 0
    for item in approved_items:
        jawaban_disp = normalize_answer_display(item["jawaban_utama"])
        norm = normalize_for_comparison(jawaban_disp)
        if norm and norm not in existing_norms:
            db.session.add(
                ExistingQuestion(
                    jawaban=jawaban_disp,
                    jawaban_norm=norm,
                    paket_id=job.paket_id,
                    sumber="generator",
                )
            )
            existing_norms.add(norm)
            added_existing += 1
    db.session.commit()

    return (
        jsonify(
            {
                "status": "berhasil",
                "hasil_admin": result,
                "ditambahkan_ke_existing": added_existing,
            }
        ),
        200,
    )
