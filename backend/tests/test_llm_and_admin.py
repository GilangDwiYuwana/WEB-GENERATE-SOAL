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
    GeminiProvider,
    LLMError,
    LLMProvider,
    LLMValidationError,
    MockLLMProvider,
)


class FlakyLLMProvider(LLMProvider):
    """Provider tiruan untuk menguji retry maksimal 2 kali ketika output JSON tidak valid."""

    def __init__(self, responses: list[str]) -> None:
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
                },
            }

    import requests

    monkeypatch.setattr(requests, "post", lambda *a, **kw: FakeResponse())

    provider = GeminiProvider(api_key="dummy-key-for-unit-test", model="gemini-2.5-flash")
    # Paksa jalur REST bila google-genai tidak terpasang
    result = provider.propose_answers(
        tema="Peribahasa", jumlah=1, batas_huruf=17, kata_min=2, kata_maks=4
    )
    assert result[0]["jawaban_utama"] == "NASI JADI BUBUR"
    usage = provider.get_usage_summary()
    assert usage["provider"] == "gemini"
    assert usage["input_tokens"] == 120
    assert usage["output_tokens"] == 35
    assert usage["total_tokens"] == 155


def test_gemini_provider_falls_back_on_503_high_demand(monkeypatch):
    called_urls: list[str] = []

    class FakeResp:
        def __init__(self, status_code: int, body: dict[str, Any] | None = None, text: str = ""):
            self.status_code = status_code
            self._body = body or {}
            self.text = text

        def json(self):
            return self._body

    def fake_post(url, *args, **kwargs):
        called_urls.append(url)
        if "gemini-3.1-flash-lite" in url:
            return FakeResp(
                503,
                text='{"error":{"code":503,"message":"high demand","status":"UNAVAILABLE"}}',
            )
        return FakeResp(
            200,
            body={
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {
                                    "text": json.dumps(
                                        {"soal": [{"jawaban_utama": "BUNGA KAMBOJA"}]}
                                    )
                                }
                            ]
                        }
                    }
                ],
                "usageMetadata": {"promptTokenCount": 80, "candidatesTokenCount": 20},
            },
        )

    import requests
    import backend.services.llm.gemini_client as gemini_mod

    monkeypatch.setattr(requests, "post", fake_post)
    monkeypatch.setattr(gemini_mod.time, "sleep", lambda _s: None)

    provider = GeminiProvider(
        api_key="dummy-key-for-unit-test",
        model="gemini-3.1-flash-lite",
        fallback_models=["gemini-3.5-flash-lite"],
    )
    result = provider.propose_answers(
        tema="Tebak Kata", jumlah=1, batas_huruf=17, kata_min=2, kata_maks=4
    )
    assert result[0]["jawaban_utama"] == "BUNGA KAMBOJA"
    assert provider.model_name == "gemini-3.5-flash-lite"
    # 2 percobaan pada model utama (retry 503), lalu 1 panggilan sukses di model fallback
    assert len(called_urls) == 3
    assert "gemini-3.1-flash-lite" in called_urls[0]
    assert "gemini-3.1-flash-lite" in called_urls[1]
    assert "gemini-3.5-flash-lite" in called_urls[2]
