"""Tes pemblokiran duplikat jawaban dari dump puzzles.sql pada seluruh alur generate."""

from __future__ import annotations

import json

from backend.core.normalizer import normalize_for_comparison
from backend.models import GenerationJob, Package
from backend.services.generator_service import (
    compare_models_generate,
    generate_job_with_drafts,
    regenerate_single_draft,
)
from backend.services.llm.base import LLMProvider
from backend.services.puzzles_sql_loader import (
    clear_puzzles_sql_cache,
    get_puzzles_sql_answers,
    get_puzzles_sql_norms,
)


class _DuplicateProposingLLM(LLMProvider):
    """LLM tiruan yang sengaja mengusulkan jawaban dari puzzles.sql dan mengecek prompt."""

    provider_name = "mock_probe"
    model_name = "probe-v1"
    max_retries = 0

    def __init__(self) -> None:
        super().__init__()
        self.seen_avoid_in_context: list[str] = []
        self.seen_user_prompts: list[str] = []
        self._call_idx = 0

    def _complete_json(self, system_prompt: str, user_prompt: str, context: dict) -> str:
        task = context.get("task")
        if task == "propose_answers":
            self._call_idx += 1
            self.seen_avoid_in_context = list(context.get("avoid_answers") or [])
            self.seen_user_prompts.append(user_prompt)
            # Sengaja usulkan jawaban eksisting di puzzles.sql (termasuk BUAH HATI,
            # READ BETWEEN THE LINES, dan MATA KUCING) bersama jawaban baru.
            candidates = [
                {"jawaban_utama": "BUAH HATI", "usulan_kesulitan": "Mudah"},
                {"jawaban_utama": "READ BETWEEN THE LINES", "usulan_kesulitan": "Sedang"},
                {"jawaban_utama": "MATA KUCING", "usulan_kesulitan": "Mudah"},
                {"jawaban_utama": "BUAH-HATI", "usulan_kesulitan": "Mudah"},
                {"jawaban_utama": "MANGGA MUDA", "usulan_kesulitan": "Mudah"},
                {"jawaban_utama": "MADU ASLI", "usulan_kesulitan": "Mudah"},
                {"jawaban_utama": "TOPI MERAH", "usulan_kesulitan": "Sedang"},
                {"jawaban_utama": "SEPEDA MINI", "usulan_kesulitan": "Sedang"},
            ]
            if self._call_idx > 1:
                candidates = [
                    {"jawaban_utama": "CINCIN EMAS", "usulan_kesulitan": "Mudah"},
                    {"jawaban_utama": "ROKET KERTAS", "usulan_kesulitan": "Sulit"},
                ]
            return json.dumps({"soal": candidates}, ensure_ascii=False)

        if task == "write_question_texts_batch":
            items = context.get("items") or []
            return json.dumps(
                {
                    "items": [
                        {
                            "urutan": int(it["urutan"]),
                            "petunjuk": "Ungkapan visual sederhana tentang benda sehari-hari.",
                            "penjelasan": "Gabungan elemen visual membentuk jawaban.",
                            "deskripsi_visual": str(it.get("deskripsi_bahan") or "Ilustrasi bersih."),
                        }
                        for it in items
                    ]
                },
                ensure_ascii=False,
            )

        if task == "write_question_texts":
            return json.dumps(
                {
                    "petunjuk": "Ungkapan visual sederhana tentang benda sehari-hari.",
                    "penjelasan": "Gabungan elemen visual membentuk jawaban.",
                    "deskripsi_visual": str(context.get("deskripsi_bahan") or "Ilustrasi bersih."),
                },
                ensure_ascii=False,
            )

        return json.dumps({"items": []})


def test_puzzles_sql_loader_reads_real_dump():
    clear_puzzles_sql_cache()
    answers = get_puzzles_sql_answers()
    norms = get_puzzles_sql_norms()

    assert len(norms) >= 1000
    assert len(answers) == len(norms)
    assert normalize_for_comparison("BUAH HATI") in norms
    assert normalize_for_comparison("NAIK DAUN") in norms
    assert normalize_for_comparison("READ BETWEEN THE LINES") in norms
    assert normalize_for_comparison("MATA KUCING") in norms


def test_generate_and_regenerate_block_puzzles_sql_and_prompt_exceeds_120(
    app, client, auth_headers, tmp_path
):
    clear_puzzles_sql_cache()
    custom_sql = tmp_path / "puzzles_custom.sql"
    # Buat 135 entri agar membuktikan prompt tidak lagi terpotong di 120 item
    values_parts = []
    for i in range(130):
        values_parts.append(
            f"('id_{i}', 'pack_1', 'key_{i}', {i+1}, 'easy', 'composition', '[]', NULL, 'SOAL LAMA {i}', '[\"SOAL LAMA {i}\"]', 'c', 'h', 'e', 'published', 1, '{{}}')"
        )
    values_parts.append(
        "('id_x1', 'pack_1', 'key_x1', 200, 'easy', 'composition', '[]', NULL, 'BUAH HATI', '[\"BUAH HATI\", \"HATI BUAH\"]', 'c', 'h', 'e', 'published', 1, '{}')"
    )
    values_parts.append(
        "('id_x2', 'pack_1', 'key_x2', 201, 'medium', 'composition', '[]', NULL, 'READ BETWEEN THE LINES', '[\"READ BETWEEN THE LINES\"]', 'c', 'h', 'e', 'published', 1, '{}')"
    )
    values_parts.append(
        "('id_x3', 'pack_1', 'key_x3', 202, 'easy', 'composition', '[]', NULL, 'MATA KUCING', '[\"MATA KUCING\"]', 'c', 'h', 'e', 'published', 1, '{}')"
    )
    sql_body = (
        "INSERT INTO `puzzles` (`id`, `pack_id`, `stable_key`, `sort_order`, `difficulty`, "
        "`render_type`, `composition_json`, `asset_path`, `primary_answer`, `accepted_answers`, "
        "`clue`, `hint`, `explanation`, `publication_status`, `version`, `license`) VALUES\n"
        + ",\n".join(values_parts)
        + ";\n"
    )
    custom_sql.write_text(sql_body, encoding="utf-8")

    app.config["PUZZLES_SQL_PATH"] = str(custom_sql)
    clear_puzzles_sql_cache()

    with app.app_context():
        pkg = Package.query.filter_by(bahasa_konten="id").first()
        probe = _DuplicateProposingLLM()
        job, _summary = generate_job_with_drafts(
            package=pkg,
            tema="Bebas",
            jumlah=3,
            catatan="",
            bahasa="id",
            komposisi_override={"Mudah": 2, "Sedang": 1, "Sulit": 0},
            llm=probe,
            jumlah_bab=1,
        )

        draft_norms = {normalize_for_comparison(d.jawaban_utama) for d in job.drafts}
        blocked_norms = get_puzzles_sql_norms()
        assert len(draft_norms) == 3
        assert draft_norms.isdisjoint(blocked_norms)
        assert "HATI BUAH" not in {d.jawaban_utama for d in job.drafts}

        # Prompt wajib memuat entri puzzles.sql setelah indeks 120 sekalipun
        assert "MATA KUCING" in probe.seen_user_prompts[0]
        assert "HATI BUAH" in probe.seen_user_prompts[0]

        # Uji regenerate_single_draft juga tetap memblokir jawaban puzzles.sql
        target_draft = job.drafts[0]
        probe_regen = _DuplicateProposingLLM()
        updated, _ = regenerate_single_draft(target_draft, probe_regen)
        assert normalize_for_comparison(updated.jawaban_utama) not in blocked_norms

        # Uji Bandingkan Model (compare_models_generate) dengan Mock tidak memunculkan jawaban custom_sql
        cmp_res = compare_models_generate(
            package=pkg,
            models=["mock"],
            tema="Alam",
            jumlah=4,
            catatan="",
            bahasa="id",
            komposisi_override={"Mudah": 2, "Sedang": 2, "Sulit": 0},
            jumlah_bab=1,
        )
        cmp_answers = {
            normalize_for_comparison(d["jawaban_utama"])
            for d in cmp_res["results"][0]["drafts"]
        }
        assert cmp_answers.isdisjoint(blocked_norms)

    # Uji GET /api/existing-questions ikut melaporkan total puzzles.sql
    list_resp = client.get("/api/existing-questions", headers=auth_headers)
    assert list_resp.status_code == 200
    assert list_resp.get_json()["puzzles_sql_total"] == 134
