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

    Dilengkapi retry otomatis pada gangguan sementara (HTTP 429/500/502/503/504)
    serta fallback otomatis ke model Gemini Flash lain bila model utama sedang
    padat (503 UNAVAILABLE) atau tidak tersedia (404).
    """

    provider_name = "gemini"
    API_BASE = "https://generativelanguage.googleapis.com/v1beta/models"
    DEFAULT_FALLBACK_MODELS = (
        "gemini-3.5-flash-lite",
        "gemini-3.1-flash-lite",
        "gemini-2.5-flash-lite",
        "gemini-2.5-flash",
        "gemini-flash-lite-latest",
    )
    RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}
    FALLBACK_STATUS_CODES = {404, 429, 500, 502, 503, 504}

    def __init__(
        self,
        api_key: str,
        model: str = "gemini-3.1-flash-lite",
        timeout: int = 60,
        fallback_models: list[str] | tuple[str, ...] | None = None,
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
        candidates = (
            list(fallback_models)
            if fallback_models is not None
            else list(self.DEFAULT_FALLBACK_MODELS)
        )
        self.candidate_models: list[str] = []
        for candidate in [model, *candidates]:
            clean = candidate.strip()
            if clean and clean not in self.candidate_models:
                self.candidate_models.append(clean)

    def _complete_json(
        self, system_prompt: str, user_prompt: str, context: dict[str, Any]
    ) -> str:
        # 1. Prioritas: gunakan SDK resmi `google-genai` bila terpasang
        try:
            from google import genai  # type: ignore
            from google.genai import types  # type: ignore

            client = genai.Client(api_key=self.api_key)
            sdk_last_exc: Exception | None = None
            for active_model in self.candidate_models:
                for retry in range(2):
                    try:
                        response = client.models.generate_content(
                            model=active_model,
                            contents=user_prompt,
                            config=types.GenerateContentConfig(
                                system_instruction=system_prompt,
                                response_mime_type="application/json",
                            ),
                        )
                        self.model_name = active_model
                        usage = getattr(response, "usage_metadata", None)
                        if usage:
                            self._record_usage(
                                getattr(usage, "prompt_token_count", 0) or 0,
                                getattr(usage, "candidates_token_count", 0) or 0,
                            )
                        text = getattr(response, "text", None) or ""
                        return text.strip()
                    except Exception as exc:
                        sdk_last_exc = exc
                        msg = str(exc)
                        is_transient = any(
                            code in msg
                            for code in ("503", "UNAVAILABLE", "429", "RESOURCE_EXHAUSTED", "404", "NOT_FOUND")
                        )
                        if not is_transient:
                            raise LLMError(f"Pemanggilan Google Gemini SDK gagal: {exc}") from exc
                        if retry == 0 and ("503" in msg or "429" in msg):
                            time.sleep(2)
                            continue
                        logger.warning(
                            "Gemini SDK model %s sementara gagal (%s); mencoba model cadangan...",
                            active_model,
                            msg[:120],
                        )
                        break
            raise LLMError(f"Pemanggilan Google Gemini SDK gagal: {sdk_last_exc}") from sdk_last_exc
        except ImportError:
            pass

        # 2. Fallback: endpoint REST resmi Gemini API (tanpa dependensi SDK tambahan)
        headers = {
            "x-goog-api-key": self.api_key,
            "Content-Type": "application/json",
        }
        base_payload = {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {
                "responseMimeType": "application/json",
                "temperature": 0.7,
                "thinkingConfig": {"thinkingBudget": 0},
            },
        }

        last_error_msg: str | None = None
        last_exc: Exception | None = None

        for idx, active_model in enumerate(self.candidate_models):
            url = f"{self.API_BASE}/{active_model}:generateContent"
            use_thinking_config = True
            max_retries = 2 if idx == 0 else 1

            for retry in range(max_retries):
                payload = {
                    **base_payload,
                    "generationConfig": {
                        "responseMimeType": "application/json",
                        "temperature": 0.7,
                        **(
                            {"thinkingConfig": {"thinkingBudget": 0}}
                            if use_thinking_config
                            else {}
                        ),
                    },
                }
                try:
                    resp = requests.post(
                        url, headers=headers, json=payload, timeout=self.timeout
                    )
                except requests.RequestException as exc:
                    last_exc = exc
                    last_error_msg = f"Pemanggilan Gemini REST API gagal ({active_model}): {exc}"
                    if retry + 1 < max_retries:
                        time.sleep(2)
                        continue
                    logger.warning(
                        "Koneksi Gemini %s gagal (%s); mencoba model cadangan...",
                        active_model,
                        exc,
                    )
                    break

                if (
                    resp.status_code == 400
                    and use_thinking_config
                    and "thinking" in resp.text.lower()
                ):
                    use_thinking_config = False
                    try:
                        resp = requests.post(
                            url,
                            headers=headers,
                            json={
                                **base_payload,
                                "generationConfig": {
                                    "responseMimeType": "application/json",
                                    "temperature": 0.7,
                                },
                            },
                            timeout=self.timeout,
                        )
                    except requests.RequestException as exc:
                        last_exc = exc
                        last_error_msg = f"Pemanggilan Gemini REST API gagal ({active_model}): {exc}"
                        break

                if resp.status_code in self.RETRYABLE_STATUS_CODES:
                    detail = resp.text[:300]
                    last_error_msg = (
                        f"Gemini API ({active_model}) mengembalikan HTTP {resp.status_code}: {detail}"
                    )
                    if retry + 1 < max_retries:
                        wait_sec = 2 * (retry + 1)
                        logger.warning(
                            "Gemini %s sementara sibuk/rate-limit (HTTP %d), mencoba ulang dalam %d detik...",
                            active_model,
                            resp.status_code,
                            wait_sec,
                        )
                        time.sleep(wait_sec)
                        continue
                    logger.warning(
                        "Gemini %s masih mengembalikan HTTP %d; beralih ke model cadangan...",
                        active_model,
                        resp.status_code,
                    )
                    break

                if resp.status_code == 404:
                    detail = resp.text[:300]
                    last_error_msg = (
                        f"Gemini API ({active_model}) mengembalikan HTTP 404: {detail}"
                    )
                    logger.warning(
                        "Model Gemini %s tidak tersedia (404); beralih ke model cadangan...",
                        active_model,
                    )
                    break

                if resp.status_code >= 400:
                    detail = resp.text[:300]
                    raise LLMError(
                        f"Gemini API mengembalikan HTTP {resp.status_code}: {detail}"
                    )

                body = resp.json()
                self.model_name = active_model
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

        if last_error_msg:
            raise LLMError(last_error_msg)
        raise LLMError(f"Pemanggilan Gemini REST API gagal: {last_exc}") from last_exc
