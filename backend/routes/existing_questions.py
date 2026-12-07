"""Endpoint impor soal yang sudah ada dari CSV (/api/existing-questions)."""

from __future__ import annotations

import csv
import io

from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required

from backend.core.normalizer import normalize_answer_display, normalize_for_comparison
from backend.extensions import db
from backend.models import ExistingQuestion
from backend.services.puzzles_sql_loader import get_puzzles_sql_norms

existing_bp = Blueprint(
    "existing_questions", __name__, url_prefix="/api/existing-questions"
)


@existing_bp.get("")
@jwt_required()
def list_existing_questions():
    items = ExistingQuestion.query.order_by(ExistingQuestion.id.desc()).all()
    puzzles_sql_total = len(get_puzzles_sql_norms())
    return (
        jsonify(
            {
                "existing_questions": [i.to_dict() for i in items],
                "total": len(items),
                "puzzles_sql_total": puzzles_sql_total,
            }
        ),
        200,
    )


@existing_bp.post("/import")
@jwt_required()
def import_existing_questions_csv():
    """Impor daftar soal yang sudah ada dari file CSV (multipart 'file') atau body teks/JSON 'csv'."""
    csv_content = ""
    default_paket_id = request.form.get("paket_id", type=int)

    if "file" in request.files:
        uploaded = request.files["file"]
        csv_content = uploaded.read().decode("utf-8-sig")
    elif request.is_json:
        body = request.get_json(silent=True) or {}
        csv_content = str(body.get("csv", ""))
        default_paket_id = body.get("paket_id")
    else:
        csv_content = request.get_data(as_text=True) or ""

    if not csv_content.strip():
        return jsonify({"error": "Isi CSV tidak boleh kosong."}), 400

    reader = csv.DictReader(io.StringIO(csv_content))
    if not reader.fieldnames:
        return jsonify({"error": "Header CSV tidak valid."}), 400

    existing_norms = {
        row[0] for row in db.session.query(ExistingQuestion.jawaban_norm).all()
    }

    imported = 0
    skipped = 0

    for row in reader:
        # Terima kolom 'jawaban', 'jawaban_utama', atau 'answer'
        raw_answer = (
            row.get("jawaban")
            or row.get("jawaban_utama")
            or row.get("answer")
            or ""
        ).strip()
        if not raw_answer:
            skipped += 1
            continue

        jawaban_disp = normalize_answer_display(raw_answer)
        norm = normalize_for_comparison(jawaban_disp)
        if not norm or norm in existing_norms:
            skipped += 1
            continue

        row_paket_id = default_paket_id
        if row.get("paket_id") and str(row["paket_id"]).strip().isdigit():
            row_paket_id = int(str(row["paket_id"]).strip())

        sumber = (row.get("sumber") or "admin").strip() or "admin"
        db.session.add(
            ExistingQuestion(
                jawaban=jawaban_disp,
                jawaban_norm=norm,
                paket_id=row_paket_id,
                sumber=sumber,
            )
        )
        existing_norms.add(norm)
        imported += 1

    db.session.commit()
    return (
        jsonify(
            {
                "status": "berhasil",
                "diimpor": imported,
                "dilewati": skipped,
            }
        ),
        200,
    )
