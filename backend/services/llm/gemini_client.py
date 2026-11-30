"""Implementasi penuh LLMProvider untuk Google Gemini (mendukung Free Tier Google AI Studio)."""

from __future__ import annotations

import logging
import time
from typing import Any

import requests

from backend.services.llm.base import LLMError, LLMProvider

logger = logging.getLogger(__name__)


class GeminiProvider(LLMProvider):
    """Provider Google Gemini memakai GEMINI_API_KEY dari environment variable.

    Menggunakan SDK resmi `google-genai` bila terpasang; bila tidak, langsung
    memanggil endpoint REST resmi Gemini (`generativelanguage.googleapis.com`)
    dengan `responseMimeType="application/json"`.
    """

    provider_name = "gemini"
    API_BASE = "https://generativelanguage.googleapis.com/v1beta/models"

    def __init__(
        self,
        api_key: str,
        model: str = "gemini-3.1-flash-lite",
        timeout: int = 60,
    ) -> None:
        super().__init__()
        if not api_key:
            raise LLMError(
                "GEMINI_API_KEY belum diatur. Dapatkan kunci gratis di Google AI Studio "
                "(https://aistudio.google.com/apikey) lalu simpan di .env."
            )
        self.api_key = api_key
        self.model = model
        self.model_name = model
        self.timeout = timeout

    def _complete_json(
        self, system_prompt: str, user_prompt: str, context: dict[str, Any]
    ) -> str:
        # 1. Prioritas: gunakan SDK resmi `google-genai` bila terpasang
        try:
            from google import genai  # type: ignore
            from google.genai import types  # type: ignore

            client = genai.Client(api_key=self.api_key)
            response = client.models.generate_content(
                model=self.model,
                contents=user_prompt,
                config=types.GenerateContentConfig(
                    system_instruction=system_prompt,
                    response_mime_type="application/json",
                ),
            )
            usage = getattr(response, "usage_metadata", None)
            if usage:
                self._record_usage(
                    getattr(usage, "prompt_token_count", 0) or 0,
                    getattr(usage, "candidates_token_count", 0) or 0,
                )
            text = getattr(response, "text", None) or ""
            return text.strip()
        except ImportError:
            pass
        except Exception as exc:
            raise LLMError(f"Pemanggilan Google Gemini SDK gagal: {exc}") from exc

        # 2. Fallback: endpoint REST resmi Gemini API (tanpa dependensi SDK tambahan)
        url = f"{self.API_BASE}/{self.model}:generateContent"
        headers = {
            "x-goog-api-key": self.api_key,
            "Content-Type": "application/json",
        }
        payload = {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {
                "responseMimeType": "application/json",
                "temperature": 0.7,
                "thinkingConfig": {"thinkingBudget": 0},
            },
        }

        last_exc: Exception | None = None
        for retry in range(3):
            try:
                resp = requests.post(
                    url, headers=headers, json=payload, timeout=self.timeout
                )
                if resp.status_code == 429 and retry < 2:
                    wait_sec = 3 * (retry + 1)
                    logger.warning(
                        "Gemini Free Tier rate limit (429), menunggu %d detik...", wait_sec
                    )
                    time.sleep(wait_sec)
                    continue
                if resp.status_code >= 400:
                    detail = resp.text[:300]
                    raise LLMError(
                        f"Gemini API mengembalikan HTTP {resp.status_code}: {detail}"
                    )
                body = resp.json()
                usage = body.get("usageMetadata") or {}
                self._record_usage(
                    int(usage.get("promptTokenCount", 0) or 0),
                    int(usage.get("candidatesTokenCount", 0) or 0),
                )
                candidates = body.get("candidates") or []
                if not candidates:
                    raise LLMError("Respons Gemini tidak berisi kandidat teks.")
                parts = (candidates[0].get("content") or {}).get("parts") or []
                return "\n".join(str(p.get("text", "")) for p in parts).strip()
            except requests.RequestException as exc:
                last_exc = exc
                if retry < 2:
                    time.sleep(2)
                    continue
                break

        raise LLMError(f"Pemanggilan Gemini REST API gagal: {last_exc}") from last_exc
