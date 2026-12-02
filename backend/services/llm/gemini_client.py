"""Implementasi LLMProvider untuk Google Gemini dengan Auto Fallback & Cooldown."""

from __future__ import annotations

import logging
import threading
import time
from datetime import datetime, timedelta, timezone
from typing import Any

import requests

from backend.services.llm.base import LLMError, LLMProvider

logger = logging.getLogger(__name__)

DEFAULT_GEMINI_FALLBACK_ORDER = (
    "gemini-3.5-flash",
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-2.5-flash",
    "gemini-2.5-flash-lite",
)


class GeminiCooldownManager:
    """Pelacak status cooldown per model Gemini di memori (thread-safe)."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._cooldowns: dict[str, datetime] = {}

    def mark_cooldown(
        self, model: str, minutes: int = 60, *, now: datetime | None = None
    ) -> datetime:
        clean = (model or "").strip()
        cur = now or datetime.now(timezone.utc)
        until = cur + timedelta(minutes=max(1, int(minutes)))
        with self._lock:
            self._cooldowns[clean] = until
        return until

    def is_cooling_down(
        self, model: str, *, now: datetime | None = None
    ) -> bool:
        clean = (model or "").strip()
        cur = now or datetime.now(timezone.utc)
        with self._lock:
            until = self._cooldowns.get(clean)
            if until is None:
                return False
            if cur >= until:
                del self._cooldowns[clean]
                return False
            return True

    def get_status(
        self, models: list[str] | tuple[str, ...], *, now: datetime | None = None
    ) -> list[dict[str, Any]]:
        cur = now or datetime.now(timezone.utc)
        out: list[dict[str, Any]] = []
        with self._lock:
            for m in models:
                clean = (m or "").strip()
                if not clean:
                    continue
                until = self._cooldowns.get(clean)
                if until is not None and cur >= until:
                    del self._cooldowns[clean]
                    until = None
                out.append(
                    {
                        "model": clean,
                        "status": "cooldown" if until is not None else "aktif",
                        "cooldown_until": until.isoformat() if until is not None else None,
                    }
                )
        return out

    def reset(self) -> None:
        with self._lock:
            self._cooldowns.clear()


gemini_cooldown_manager = GeminiCooldownManager()


def _is_quota_or_overload_error(message: str, status_code: int | None = None) -> bool:
    """True hanya bila error disebabkan limit/kuota/overload (429 / 503), bukan API key atau prompt."""
    low = (message or "").lower()
    if any(
        non_quota in low
        for non_quota in (
            "api_key_invalid",
            "api key not valid",
            "permission_denied",
            "invalid_argument",
            "safety",
            "blocked",
        )
    ):
        return False

    if status_code in (429, 503):
        return True

    return any(
        marker in low
        for marker in (
            "429",
            "resource_exhausted",
            "quota",
            "rate limit",
            "rate_limit",
            "503",
            "overloaded",
            "unavailable",
            "high demand",
        )
    )


class _QuotaOrOverloadError(LLMError):
    """Galat internal untuk menandai kegagalan kuota/overload agar pindah ke model fallback."""


class GeminiProvider(LLMProvider):
    """Provider Google Gemini memakai GEMINI_API_KEY dari environment variable.

    Mendukung mode `auto` (Auto Fallback dari model tertinggi ke terendah dengan
    pelacakan cooldown in-memory) maupun model spesifik (tanpa fallback).
    Maksimal 1 percobaan per model per request (tanpa retry berulang).
    """

    provider_name = "gemini"
    max_retries = 0
    API_BASE = "https://generativelanguage.googleapis.com/v1beta/models"

    def __init__(
        self,
        api_key: str,
        model: str = "auto",
        timeout: int = 60,
        fallback_models: list[str] | tuple[str, ...] | None = None,
        cooldown_minutes: int = 60,
        auto_fallback: bool | None = None,
    ) -> None:
        super().__init__()
        if not api_key:
            raise LLMError(
                "GEMINI_API_KEY belum diatur. Dapatkan kunci gratis di Google AI Studio "
                "(https://aistudio.google.com/apikey) lalu simpan di .env."
            )
        self.api_key = api_key
        raw_model = (model or "auto").strip()
        self.auto_fallback = (
            raw_model.lower() == "auto" if auto_fallback is None else bool(auto_fallback)
        )
        ordered = [
            m.strip()
            for m in (fallback_models or DEFAULT_GEMINI_FALLBACK_ORDER)
            if m and m.strip()
        ]
        if not ordered:
            ordered = list(DEFAULT_GEMINI_FALLBACK_ORDER)
        self.fallback_models = ordered
        self.cooldown_minutes = max(1, int(cooldown_minutes or 60))

        if self.auto_fallback:
            self.model = ordered[0]
            self.model_name = ordered[0]
        else:
            self.model = raw_model or ordered[0]
            self.model_name = self.model
        self.timeout = timeout

    def _complete_text(
        self, system_prompt: str, user_prompt: str, context: dict[str, Any]
    ) -> str:
        return self._execute_gemini(system_prompt, user_prompt, context, json_mode=False)

    def _complete_json(
        self, system_prompt: str, user_prompt: str, context: dict[str, Any]
    ) -> str:
        json_mode = context.get("response_format") != "text"
        return self._execute_gemini(system_prompt, user_prompt, context, json_mode=json_mode)

    def _execute_gemini(
        self,
        system_prompt: str,
        user_prompt: str,
        context: dict[str, Any],
        *,
        json_mode: bool,
    ) -> str:
        if not self.auto_fallback:
            text, in_tok, out_tok, tot_tok, elapsed_ms = self._call_single_model(
                self.model, system_prompt, user_prompt, context, json_mode=json_mode
            )
            self.model_name = self.model
            self._record_usage(
                in_tok,
                out_tok,
                total_tokens=tot_tok,
                duration_ms=elapsed_ms,
            )
            return text

        highest_model = self.fallback_models[0]
        active_candidates = [
            m for m in self.fallback_models if not gemini_cooldown_manager.is_cooling_down(m)
        ]
        if not active_candidates:
            raise LLMError("Semua model Gemini sedang habis kuota")

        for candidate in active_candidates:
            try:
                text, in_tok, out_tok, tot_tok, elapsed_ms = self._call_single_model(
                    candidate, system_prompt, user_prompt, context, json_mode=json_mode
                )
                self.model_name = candidate
                fallback_from = highest_model if candidate != highest_model else None
                self._record_usage(
                    in_tok,
                    out_tok,
                    total_tokens=tot_tok,
                    duration_ms=elapsed_ms,
                    fallback_from=fallback_from,
                )
                return text
            except _QuotaOrOverloadError as exc:
                logger.warning(
                    "Model Gemini '%s' terkena limit/overload (%s); menandai cooldown %d menit.",
                    candidate,
                    str(exc)[:160],
                    self.cooldown_minutes,
                )
                gemini_cooldown_manager.mark_cooldown(candidate, self.cooldown_minutes)
                continue

        raise LLMError("Semua model Gemini sedang habis kuota")

    def _call_single_model(
        self,
        model_id: str,
        system_prompt: str,
        user_prompt: str,
        context: dict[str, Any],
        *,
        json_mode: bool,
    ) -> tuple[str, int, int, int | None, int]:
        max_output_tokens = int(context.get("max_output_tokens") or 0)
        t0 = time.perf_counter()

        # 1. Prioritas: gunakan SDK resmi `google-genai` bila terpasang
        try:
            from google import genai  # type: ignore
            from google.genai import types  # type: ignore

            client = genai.Client(api_key=self.api_key)
            cfg_kwargs: dict[str, Any] = {}
            if system_prompt:
                cfg_kwargs["system_instruction"] = system_prompt
            if json_mode:
                cfg_kwargs["response_mime_type"] = "application/json"
            if max_output_tokens > 0:
                cfg_kwargs["max_output_tokens"] = max_output_tokens

            try:
                response = client.models.generate_content(
                    model=model_id,
                    contents=user_prompt,
                    config=types.GenerateContentConfig(**cfg_kwargs),
                )
            except Exception as exc:
                msg = str(exc)
                status_code = getattr(exc, "code", None) or getattr(exc, "status_code", None)
                if _is_quota_or_overload_error(msg, status_code=status_code):
                    raise _QuotaOrOverloadError(
                        f"Google Gemini SDK ({model_id}) kuota/overload: {exc}"
                    ) from exc
                raise LLMError(f"Pemanggilan Google Gemini SDK ({model_id}) gagal: {exc}") from exc

            elapsed_ms = int(round((time.perf_counter() - t0) * 1000))
            usage = getattr(response, "usage_metadata", None)
            if usage:
                in_tok = int(getattr(usage, "prompt_token_count", 0) or 0)
                out_tok = int(getattr(usage, "candidates_token_count", 0) or 0)
                tot_tok = getattr(usage, "total_token_count", None)
                tot_tok = int(tot_tok) if tot_tok is not None else (in_tok + out_tok)
            else:
                in_tok, out_tok, tot_tok = 0, 0, 0
            text = (getattr(response, "text", None) or "").strip()
            return text, in_tok, out_tok, tot_tok, elapsed_ms
        except ImportError:
            pass

        # 2. Fallback: endpoint REST resmi Gemini API (sekali panggil, tanpa retry otomatis)
        headers = {
            "x-goog-api-key": self.api_key,
            "Content-Type": "application/json",
        }
        gen_cfg: dict[str, Any] = {"temperature": 0.7}
        if json_mode:
            gen_cfg["responseMimeType"] = "application/json"
        if max_output_tokens > 0:
            gen_cfg["maxOutputTokens"] = max_output_tokens

        payload: dict[str, Any] = {
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": gen_cfg,
        }
        if system_prompt:
            payload["systemInstruction"] = {"parts": [{"text": system_prompt}]}

        url = f"{self.API_BASE}/{model_id}:generateContent"
        try:
            resp = requests.post(url, headers=headers, json=payload, timeout=self.timeout)
        except requests.RequestException as exc:
            raise LLMError(f"Pemanggilan Gemini REST API gagal ({model_id}): {exc}") from exc

        if resp.status_code >= 400:
            detail = resp.text[:300]
            if _is_quota_or_overload_error(detail, status_code=resp.status_code):
                raise _QuotaOrOverloadError(
                    f"Gemini API ({model_id}) mengembalikan HTTP {resp.status_code}: {detail}"
                )
            raise LLMError(
                f"Gemini API ({model_id}) mengembalikan HTTP {resp.status_code}: {detail}"
            )

        elapsed_ms = int(round((time.perf_counter() - t0) * 1000))
        body = resp.json()
        usage = body.get("usageMetadata") or {}
        in_tok = int(usage.get("promptTokenCount", 0) or 0)
        out_tok = int(usage.get("candidatesTokenCount", 0) or 0)
        tot_raw = usage.get("totalTokenCount")
        tot_tok = int(tot_raw) if tot_raw is not None else (in_tok + out_tok)
        candidates = body.get("candidates") or []
        if not candidates:
            raise LLMError("Respons Gemini tidak berisi kandidat teks.")
        parts = (candidates[0].get("content") or {}).get("parts") or []
        text = "\n".join(str(p.get("text", "")) for p in parts).strip()
        return text, in_tok, out_tok, tot_tok, elapsed_ms
