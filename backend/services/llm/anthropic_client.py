"""Implementasi LLMProvider untuk Anthropic Claude via API (tanpa retry otomatis)."""

from __future__ import annotations

import time
from typing import Any, Mapping

import requests

from backend.services.llm.base import LLMError, LLMProvider


def _extract_remaining_tokens_header(headers: Mapping[str, Any] | None) -> int | None:
    if not headers:
        return None
    for key in (
        "anthropic-ratelimit-tokens-remaining",
        "ratelimit-tokens-remaining",
        "x-ratelimit-remaining-tokens",
    ):
        for h_key, h_val in headers.items():
            if str(h_key).strip().lower() == key:
                try:
                    return max(0, int(str(h_val).strip()))
                except ValueError:
                    return None
    return None


class AnthropicProvider(LLMProvider):
    """Provider Anthropic Claude menggunakan API key dari environment variable."""

    provider_name = "anthropic"
    max_retries = 0
    API_URL = "https://api.anthropic.com/v1/messages"
    API_VERSION = "2023-06-01"

    def __init__(
        self,
        api_key: str,
        model: str = "claude-sonnet-4-20250514",
        timeout: int = 60,
    ) -> None:
        super().__init__()
        if not api_key:
            raise LLMError(
                "ANTHROPIC_API_KEY belum diatur. Setel melalui environment variable atau gunakan LLM_PROVIDER=mock."
            )
        self.api_key = api_key
        self.model = model
        self.model_name = model
        self.timeout = timeout

    def _complete_text(
        self, system_prompt: str, user_prompt: str, context: dict[str, Any]
    ) -> str:
        return self._complete_json(system_prompt, user_prompt, context)

    def _complete_json(
        self, system_prompt: str, user_prompt: str, context: dict[str, Any]
    ) -> str:
        max_tokens = int(context.get("max_output_tokens") or 2048)
        t0 = time.perf_counter()

        # Gunakan SDK anthropic bila terpasang; jika tidak, panggil endpoint REST resmi Anthropic
        try:
            import anthropic  # type: ignore

            client = anthropic.Anthropic(
                api_key=self.api_key, timeout=self.timeout, max_retries=0
            )
            kwargs: dict[str, Any] = {
                "model": self.model,
                "max_tokens": max_tokens,
                "messages": [{"role": "user", "content": user_prompt}],
            }
            if system_prompt:
                kwargs["system"] = system_prompt

            raw_resp = client.messages.with_raw_response.create(**kwargs)
            elapsed_ms = int(round((time.perf_counter() - t0) * 1000))
            remaining_tokens = _extract_remaining_tokens_header(
                getattr(raw_resp, "headers", None)
            )
            message = raw_resp.parse()
            usage = getattr(message, "usage", None)
            if usage:
                in_tok = getattr(usage, "input_tokens", 0) or 0
                out_tok = getattr(usage, "output_tokens", 0) or 0
                self._record_usage(
                    in_tok,
                    out_tok,
                    total_tokens=in_tok + out_tok,
                    duration_ms=elapsed_ms,
                    remaining_tokens_provider=remaining_tokens,
                )
            else:
                self._record_usage(
                    0,
                    0,
                    duration_ms=elapsed_ms,
                    remaining_tokens_provider=remaining_tokens,
                )
            parts = [
                block.text for block in message.content if getattr(block, "type", "") == "text"
            ]
            return "\n".join(parts).strip()
        except ImportError:
            pass
        except Exception as exc:
            raise LLMError(f"Pemanggilan Anthropic SDK gagal: {exc}") from exc

        headers = {
            "x-api-key": self.api_key,
            "anthropic-version": self.API_VERSION,
            "content-type": "application/json",
        }
        payload: dict[str, Any] = {
            "model": self.model,
            "max_tokens": max_tokens,
            "messages": [{"role": "user", "content": user_prompt}],
        }
        if system_prompt:
            payload["system"] = system_prompt

        try:
            resp = requests.post(
                self.API_URL, headers=headers, json=payload, timeout=self.timeout
            )
            resp.raise_for_status()
        except requests.RequestException as exc:
            raise LLMError(f"Pemanggilan Anthropic API gagal: {exc}") from exc

        elapsed_ms = int(round((time.perf_counter() - t0) * 1000))
        remaining_tokens = _extract_remaining_tokens_header(resp.headers)
        body = resp.json()
        usage = body.get("usage") or {}
        in_tok = int(usage.get("input_tokens", 0) or 0)
        out_tok = int(usage.get("output_tokens", 0) or 0)
        self._record_usage(
            in_tok,
            out_tok,
            total_tokens=in_tok + out_tok,
            duration_ms=elapsed_ms,
            remaining_tokens_provider=remaining_tokens,
        )
        blocks = body.get("content") or []
        return "\n".join(
            b.get("text", "") for b in blocks if b.get("type") == "text"
        ).strip()
