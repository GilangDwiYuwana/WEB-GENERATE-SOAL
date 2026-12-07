"""Tes antarmuka LLMProvider (validasi JSON & retry maks 2x) serta AdminClient."""

from __future__ import annotations

import csv
import io
import json
from typing import Any

import pytest

from backend.services.admin import (
    AdminClientError,
    EXPORT_COLUMNS,
    FileAdminClient,
    HttpAdminClient,
)
from backend.services.llm import (
    AnthropicProvider,
    GeminiProvider,
    LLMError,
    LLMProvider,
    LLMValidationError,
    MockLLMProvider,
)


class FlakyLLMProvider(LLMProvider):
    """Provider tiruan untuk menguji mekanisme validasi skema saat max_retries disetel eksplisit."""

    max_retries = 2

    def __init__(self, responses: list[str]) -> None:
        super().__init__()
        self.responses = list(responses)
        self.calls: list[str] = []

    def _complete_json(
        self, system_prompt: str, user_prompt: str, context: dict[str, Any]
    ) -> str:
        self.calls.append(user_prompt)
        return self.responses.pop(0)


def test_llm_retries_up_to_2_times_and_succeeds_on_third_attempt():
    valid_json = json.dumps({"soal": [{"jawaban_utama": "NASI JADI BUBUR"}]})
    provider = FlakyLLMProvider(
        responses=[
            "bukan json sama sekali",
            json.dumps({"salah_key": []}),  # gagal validasi skema
            valid_json,                     # lolos pada retry ke-2 (percobaan ke-3)
        ]
    )

    result = provider.propose_answers(
        tema="Peribahasa",
        jumlah=1,
        batas_huruf=17,
        kata_min=2,
        kata_maks=4,
    )
    assert len(provider.calls) == 3
    assert "PERBAIKAN WAJIB" in provider.calls[1]
    assert "PERBAIKAN WAJIB" in provider.calls[2]
    assert result[0]["jawaban_utama"] == "NASI JADI BUBUR"


def test_llm_raises_validation_error_after_max_2_retries():
    provider = FlakyLLMProvider(
        responses=[
            "invalid 1",
            "invalid 2",
            "invalid 3",
        ]
    )
    with pytest.raises(LLMValidationError):
        provider.propose_answers(
            tema="Peribahasa",
            jumlah=1,
            batas_huruf=17,
            kata_min=2,
            kata_maks=4,
        )
    # 1 percobaan awal + 2 kali coba ulang = 3 panggilan
    assert len(provider.calls) == 3


def test_mock_llm_provider_avoids_existing_answers():
    provider = MockLLMProvider()
    items = provider.propose_answers(
        tema="Peribahasa",
        jumlah=5,
        batas_huruf=17,
        kata_min=2,
        kata_maks=4,
        avoid_answers=["PAGAR MAKAN TANAMAN", "NASI JADI BUBUR"],
    )
    answers = [i["jawaban_utama"] for i in items]
    assert len(answers) == 5
    assert "PAGAR MAKAN TANAMAN" not in answers
    assert "NASI JADI BUBUR" not in answers


def test_file_admin_client_read_and_write(tmp_path):
    client = FileAdminClient(tmp_path)
    # Tulis existing_questions.csv
    csv_file = tmp_path / "existing_questions.csv"
    csv_file.write_text(
        "jawaban,paket_id,sumber\n"
        "Pagar Makan Tanaman,1,admin\n"
        "Nasi-Jadi-Bubur,1,admin\n",
        encoding="utf-8",
    )

    existing = client.get_existing_questions()
    assert len(existing) == 2
    assert existing[0]["jawaban"] == "PAGAR MAKAN TANAMAN"
    assert existing[0]["jawaban_norm"] == "PAGARMAKANTANAMAN"
    assert existing[1]["jawaban_norm"] == "NASIJADIBUBUR"

    sample_export = [
        {
            "jawaban_utama": "PAGAR MAKAN TANAMAN",
            "deskripsi_visual": "Deskripsi netral",
            "kesulitan": "Sulit",
            "varian_jawaban": [],
            "petunjuk": "Orang yang dipercaya malah merusak.",
            "penjelasan": "Digabung: PAGAR MAKAN TANAMAN.",
            "gambar": "pagar_makan_tanaman.png",
            "rebus": [
                {"sumber": "PASIR", "aturan": "SI=GA", "hasil": "PAGAR"},
                {"sumber": "MANGGA", "aturan": "NGGA=KAN", "hasil": "MAKAN"},
                {"sumber": "TANGAN", "aturan": "NG=NAM", "hasil": "TANAMAN"},
            ],
            "validasi": {"huruf": 17, "kata": 3, "duplikat": False, "bocor": False},
        }
    ]
    res = client.send_questions(sample_export, batch_name="uji_batch")
    assert res["terkirim"] == 1

    with open(res["json_path"], encoding="utf-8") as f:
        loaded_json = json.load(f)
    assert loaded_json == sample_export

    with open(res["csv_path"], encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        assert reader.fieldnames == EXPORT_COLUMNS
        rows = list(reader)
        assert len(rows) == 1
        assert json.loads(rows[0]["rebus"]) == sample_export[0]["rebus"]


def test_http_admin_client_skeleton():
    unconfigured = HttpAdminClient(base_url="", token="")
    with pytest.raises(AdminClientError):
        unconfigured.get_packages()

    configured = HttpAdminClient(base_url="https://admin.example.test", token="secret-token")
    with pytest.raises(NotImplementedError):
        configured.get_packages()
    with pytest.raises(NotImplementedError):
        configured.get_existing_questions()
    with pytest.raises(NotImplementedError):
        configured.create_question({"jawaban_utama": "NASI JADI BUBUR"})


def test_gemini_provider_requires_key_and_parses_rest_response(monkeypatch):
    with pytest.raises(LLMError):
        GeminiProvider(api_key="")

    class FakeResponse:
        status_code = 200
        text = ""

        def json(self):
            return {
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {
                                    "text": json.dumps(
                                        {"soal": [{"jawaban_utama": "NASI JADI BUBUR"}]}
                                    )
                                }
                            ]
                        }
                    }
                ],
                "usageMetadata": {
                    "promptTokenCount": 120,
                    "candidatesTokenCount": 35,
                    "totalTokenCount": 155,
                },
            }

    import builtins
    import requests

    orig_import = builtins.__import__

    def no_genai_import(name, *args, **kwargs):
        if name == "google" or name.startswith("google.genai"):
            raise ImportError("mock no google-genai")
        return orig_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", no_genai_import)
    monkeypatch.setattr(requests, "post", lambda *a, **kw: FakeResponse())

    provider = GeminiProvider(api_key="dummy-key-for-unit-test", model="gemini-2.5-flash")
    assert provider.max_retries == 0
    result = provider.propose_answers(
        tema="Peribahasa", jumlah=1, batas_huruf=17, kata_min=2, kata_maks=4
    )
    assert result[0]["jawaban_utama"] == "NASI JADI BUBUR"
    usage = provider.get_usage_summary()
    assert usage["provider"] == "gemini"
    assert usage["input_tokens"] == 120
    assert usage["output_tokens"] == 35
    assert usage["total_tokens"] == 155


def test_gemini_and_anthropic_no_auto_retry_and_parse_headers(monkeypatch):
    called_urls: list[str] = []

    class FakeErrResp:
        status_code = 503
        text = '{"error":{"code":503,"message":"high demand","status":"UNAVAILABLE"}}'

    import builtins
    import requests

    orig_import = builtins.__import__

    def no_sdks_import(name, *args, **kwargs):
        if name in ("google", "anthropic") or name.startswith("google.genai"):
            raise ImportError("mock no sdk")
        return orig_import(name, *args, **kwargs)

    def fake_gemini_post(url, *args, **kwargs):
        called_urls.append(url)
        return FakeErrResp()

    monkeypatch.setattr(builtins, "__import__", no_sdks_import)
    monkeypatch.setattr(requests, "post", fake_gemini_post)

    provider = GeminiProvider(
        api_key="dummy-key-for-unit-test",
        model="gemini-3.1-flash-lite",
    )
    with pytest.raises(LLMError):
        provider.propose_answers(
            tema="Tebak Kata", jumlah=1, batas_huruf=17, kata_min=2, kata_maks=4
        )
    # Tidak ada retry otomatis -> hanya 1 kali panggilan
    assert len(called_urls) == 1

    # Uji Anthropic parsing usage + header ratelimit-tokens-remaining
    class FakeAnthropicResp:
        status_code = 200
        headers = {"ratelimit-tokens-remaining": "87500"}

        def raise_for_status(self):
            return None

        def json(self):
            return {
                "usage": {"input_tokens": 210, "output_tokens": 45},
                "content": [
                    {
                        "type": "text",
                        "text": json.dumps({"soal": [{"jawaban_utama": "BUAH TANGAN"}]}),
                    }
                ],
            }

    monkeypatch.setattr(requests, "post", lambda *a, **kw: FakeAnthropicResp())
    anth = AnthropicProvider(api_key="dummy-anth-key", model="claude-sonnet-4-20250514")
    assert anth.max_retries == 0
    res = anth.propose_answers(
        tema="Peribahasa", jumlah=1, batas_huruf=17, kata_min=2, kata_maks=4
    )
    assert res[0]["jawaban_utama"] == "BUAH TANGAN"
    anth_usage = anth.get_usage_summary()
    assert anth_usage["input_tokens"] == 210
    assert anth_usage["output_tokens"] == 45
    assert anth_usage["total_tokens"] == 255
    assert anth_usage["remaining_tokens_provider"] == 87500


def _disable_google_genai_sdk(monkeypatch):
    import builtins

    orig_import = builtins.__import__

    def no_genai_import(name, *args, **kwargs):
        if name == "google" or name.startswith("google.genai"):
            raise ImportError("mock no google-genai")
        return orig_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", no_genai_import)


def test_gemini_auto_fallback_order_and_cooldown(monkeypatch):
    from datetime import datetime, timedelta, timezone
    import requests
    from backend.services.llm.gemini_client import gemini_cooldown_manager

    gemini_cooldown_manager.reset()
    _disable_google_genai_sdk(monkeypatch)

    called_models: list[str] = []
    responses_by_model: dict[str, tuple[int, dict[str, Any]]] = {
        "gemini-3.5-flash": (
            429,
            {"error": {"code": 429, "message": "Quota exceeded", "status": "RESOURCE_EXHAUSTED"}},
        ),
        "gemini-3.5-flash-lite": (
            503,
            {"error": {"code": 503, "message": "Model overloaded", "status": "UNAVAILABLE"}},
        ),
        "gemini-3.1-flash-lite": (
            200,
            {
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {"text": json.dumps({"soal": [{"jawaban_utama": "BUAH HATI"}]})}
                            ]
                        }
                    }
                ],
                "usageMetadata": {
                    "promptTokenCount": 50,
                    "candidatesTokenCount": 20,
                    "totalTokenCount": 70,
                },
            },
        ),
    }

    class FakeResp:
        def __init__(self, status_code: int, payload: dict[str, Any]):
            self.status_code = status_code
            self._payload = payload
            self.text = json.dumps(payload)

        def json(self):
            return self._payload

    def fake_post(url, *args, **kwargs):
        model_id = url.split("/models/")[1].split(":")[0]
        called_models.append(model_id)
        code, payload = responses_by_model[model_id]
        return FakeResp(code, payload)

    monkeypatch.setattr(requests, "post", fake_post)

    order = ["gemini-3.5-flash", "gemini-3.5-flash-lite", "gemini-3.1-flash-lite"]
    provider = GeminiProvider(
        api_key="dummy-key-for-unit-test",
        model="auto",
        fallback_models=order,
        cooldown_minutes=60,
    )
    assert provider.auto_fallback is True
    assert provider.max_retries == 0

    # Request 1: 429 -> 503 -> 200 OK di model ke-3 (1 percobaan per model)
    res1 = provider.propose_answers(
        tema="Keluarga", jumlah=1, batas_huruf=17, kata_min=2, kata_maks=4
    )
    assert res1[0]["jawaban_utama"] == "BUAH HATI"
    assert called_models == ["gemini-3.5-flash", "gemini-3.5-flash-lite", "gemini-3.1-flash-lite"]
    usage1 = provider.get_usage_summary()
    assert usage1["model"] == "gemini-3.1-flash-lite"
    assert usage1["fallback_from"] == "gemini-3.5-flash"

    status_list = gemini_cooldown_manager.get_status(order)
    assert [s["status"] for s in status_list] == ["cooldown", "cooldown", "aktif"]
    assert status_list[0]["cooldown_until"] is not None

    # Request 2: lompat langsung ke gemini-3.1-flash-lite tanpa membuang request ke model cooldown
    called_models.clear()
    res2 = provider.propose_answers(
        tema="Keluarga", jumlah=1, batas_huruf=17, kata_min=2, kata_maks=4
    )
    assert res2[0]["jawaban_utama"] == "BUAH HATI"
    assert called_models == ["gemini-3.1-flash-lite"]
    usage2 = provider.get_usage_summary()
    assert usage2["model"] == "gemini-3.1-flash-lite"
    assert usage2["fallback_from"] == "gemini-3.5-flash"

    # Setelah cooldown berakhir, kembali mulai dari model tertinggi
    past = datetime.now(timezone.utc) - timedelta(minutes=1)
    with gemini_cooldown_manager._lock:
        gemini_cooldown_manager._cooldowns["gemini-3.5-flash"] = past
    responses_by_model["gemini-3.5-flash"] = responses_by_model["gemini-3.1-flash-lite"]

    called_models.clear()
    res3 = provider.propose_answers(
        tema="Keluarga", jumlah=1, batas_huruf=17, kata_min=2, kata_maks=4
    )
    assert res3[0]["jawaban_utama"] == "BUAH HATI"
    assert called_models == ["gemini-3.5-flash"]
    usage3 = provider.get_usage_summary()
    assert usage3["model"] == "gemini-3.5-flash"
    assert usage3["fallback_from"] is None
    gemini_cooldown_manager.reset()


def test_gemini_non_quota_error_does_not_fallback_and_all_exhausted(monkeypatch):
    import requests
    from backend.services.llm.gemini_client import gemini_cooldown_manager

    gemini_cooldown_manager.reset()
    _disable_google_genai_sdk(monkeypatch)

    called_models: list[str] = []
    mode = {"type": "invalid_key"}

    class FakeResp:
        def __init__(self, status_code: int, payload: dict[str, Any]):
            self.status_code = status_code
            self._payload = payload
            self.text = json.dumps(payload)

        def json(self):
            return self._payload

    def fake_post(url, *args, **kwargs):
        model_id = url.split("/models/")[1].split(":")[0]
        called_models.append(model_id)
        if mode["type"] == "invalid_key":
            return FakeResp(
                400,
                {
                    "error": {
                        "code": 400,
                        "message": "API_KEY_INVALID: API key not valid.",
                        "status": "INVALID_ARGUMENT",
                    }
                },
            )
        return FakeResp(
            429,
            {"error": {"code": 429, "message": "Quota exhausted", "status": "RESOURCE_EXHAUSTED"}},
        )

    monkeypatch.setattr(requests, "post", fake_post)
    order = ["gemini-3.5-flash", "gemini-3.1-flash-lite"]
    provider = GeminiProvider(
        api_key="dummy-key-for-unit-test",
        model="auto",
        fallback_models=order,
    )

    # Error non-kuota (API key salah / prompt ditolak) tidak boleh fallback
    with pytest.raises(LLMError) as exc_non_quota:
        provider.propose_answers(
            tema="Tes", jumlah=1, batas_huruf=17, kata_min=2, kata_maks=4
        )
    assert "API_KEY_INVALID" in str(exc_non_quota.value)
    assert called_models == ["gemini-3.5-flash"]
    assert all(s["status"] == "aktif" for s in gemini_cooldown_manager.get_status(order))

    # Semua model habis kuota -> pesan jelas + kedua model masuk cooldown
    called_models.clear()
    mode["type"] = "quota"
    with pytest.raises(LLMError) as exc_exhausted:
        provider.propose_answers(
            tema="Tes", jumlah=1, batas_huruf=17, kata_min=2, kata_maks=4
        )
    assert "Semua model Gemini sedang habis kuota" in str(exc_exhausted.value)
    assert called_models == ["gemini-3.5-flash", "gemini-3.1-flash-lite"]

    # Request berikutnya saat semua masih cooldown -> langsung gagal tanpa memanggil API
    called_models.clear()
    with pytest.raises(LLMError) as exc_cached:
        provider.propose_answers(
            tema="Tes", jumlah=1, batas_huruf=17, kata_min=2, kata_maks=4
        )
    assert "Semua model Gemini sedang habis kuota" in str(exc_cached.value)
    assert called_models == []
    gemini_cooldown_manager.reset()


def test_api_usage_fallback_status_and_compare_override_no_fallback(
    app, client, auth_headers
):
    from backend.services.llm.factory import get_llm_provider
    from backend.services.llm.gemini_client import gemini_cooldown_manager

    app.config["LLM_PROVIDER"] = "gemini"
    app.config["GEMINI_API_KEY"] = "dummy-key-for-unit-test"
    app.config["GEMINI_MODEL"] = "auto"

    # Mode Bandingkan Model (model_override) tidak menggunakan Auto Fallback
    override_provider = get_llm_provider(app.config, model_override="gemini-3.8-flash")
    assert isinstance(override_provider, GeminiProvider)
    assert override_provider.auto_fallback is False
    assert override_provider.model == "gemini-3.8-flash"

    # Settings default menyertakan 'auto' dan 4 model anti-limit
    settings_resp = client.get("/api/settings", headers=auth_headers)
    assert settings_resp.status_code == 200
    settings_data = settings_resp.get_json()
    assert settings_data["settings"]["gemini_available_models"][0] == "auto"
    assert settings_data["settings"]["gemini_fallback_order"] == [
        "gemini-3.8-flash",
        "gemini-3.5-flash-lite",
        "gemini-3.6-flash",
        "gemini-2.0-flash",
    ]

    # Status urutan fallback terekspos di GET /api/usage
    gemini_cooldown_manager.mark_cooldown("gemini-3.8-flash", minutes=30)
    usage_resp = client.get("/api/usage", headers=auth_headers)
    assert usage_resp.status_code == 200
    usage_data = usage_resp.get_json()
    assert usage_data["gemini_model_setting"] == "auto"
    assert len(usage_data["fallback_status"]) == 4
    assert usage_data["fallback_status"][0]["model"] == "gemini-3.8-flash"
    assert usage_data["fallback_status"][0]["status"] == "cooldown"
    assert usage_data["fallback_status"][0]["cooldown_until"] is not None
    assert usage_data["fallback_status"][1]["model"] == "gemini-3.5-flash-lite"
    assert usage_data["fallback_status"][1]["status"] == "aktif"

    # Data lama dari hari kemarin tidak boleh menimpa last_call hari ini,
    # dan sisa limit per model harus terpisah sesuai model yang dipilih
    from datetime import datetime, timedelta, timezone
    from backend.extensions import db
    from backend.models.llm_usage import LLMUsage
    from backend.services.usage_service import record_llm_usage_summary

    with app.app_context():
        yesterday = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=1)
        old_row = LLMUsage(
            provider="gemini",
            model="gemini-3.1-flash-lite",
            input_tokens=500,
            output_tokens=540,
            total_tokens=1040,
            duration_ms=2800,
            created_at=yesterday,
        )
        db.session.add(old_row)
        db.session.commit()

    usage_today_empty = client.get("/api/usage", headers=auth_headers).get_json()
    assert usage_today_empty["total_terpakai"] == 0
    assert usage_today_empty["last_call"] is None
    assert len(usage_today_empty["model_quotas"]) >= 4
    assert [q["model"] for q in usage_today_empty["model_quotas"][:4]] == [
        "gemini-3.8-flash",
        "gemini-3.5-flash-lite",
        "gemini-3.6-flash",
        "gemini-2.0-flash",
    ]

    with app.app_context():
        record_llm_usage_summary(
            {
                "provider": "gemini",
                "model": "gemini-3.6-flash",
                "input_tokens": 120,
                "output_tokens": 80,
                "total_tokens": 200,
                "duration_ms": 450,
            }
        )

    patch_resp = client.patch(
        "/api/settings",
        headers=auth_headers,
        json={"gemini_model": "gemini-3.6-flash"},
    )
    assert patch_resp.status_code == 200

    usage_specific = client.get("/api/usage", headers=auth_headers).get_json()
    assert usage_specific["gemini_model_setting"] == "gemini-3.6-flash"
    assert usage_specific["selected_model_quota"] is not None
    assert usage_specific["selected_model_quota"]["model"] == "gemini-3.6-flash"
    assert usage_specific["selected_model_quota"]["tokens_used_today"] == 200
    assert usage_specific["selected_model_quota"]["sisa_token"] == 1000000 - 200
    assert usage_specific["selected_model_quota"]["requests_today"] == 1

    quota_38 = next(
        q for q in usage_specific["model_quotas"] if q["model"] == "gemini-3.8-flash"
    )
    assert quota_38["tokens_used_today"] == 0
    assert quota_38["sisa_token"] == 1000000
