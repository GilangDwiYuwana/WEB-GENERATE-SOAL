"""Implementasi LLMProvider untuk Anthropic Claude via API."""

from __future__ import annotations

from typing import Any

import requests

from backend.services.llm.base import LLMError, LLMProvider


class AnthropicProvider(LLMProvider):
    """Provider Anthropic Claude menggunakan API key dari environment variable."""

    provider_name = "anthropic"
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

    def _complete_json(
        self, system_prompt: str, user_prompt: str, context: dict[str, Any]
    ) -> str:
        # Gunakan SDK anthropic bila terpasang; jika tidak, panggil endpoint REST resmi Anthropic
        try:
            import anthropic  # type: ignore

            client = anthropic.Anthropic(api_key=self.api_key, timeout=self.timeout)
            message = client.messages.create(
                model=self.model,
                max_tokens=2048,
                system=system_prompt,
                messages=[{"role": "user", "content": user_prompt}],
            )
            usage = getattr(message, "usage", None)
            if usage:
                self._record_usage(
                    getattr(usage, "input_tokens", 0) or 0,
                    getattr(usage, "output_tokens", 0) or 0,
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
        payload = {
            "model": self.model,
            "max_tokens": 2048,
            "system": system_prompt,
            "messages": [{"role": "user", "content": user_prompt}],
        }
        try:
            resp = requests.post(
                self.API_URL, headers=headers, json=payload, timeout=self.timeout
            )
            resp.raise_for_status()
            body = resp.json()
            usage = body.get("usage") or {}
            self._record_usage(
                int(usage.get("input_tokens", 0) or 0),
                int(usage.get("output_tokens", 0) or 0),
            )
            blocks = body.get("content") or []
            return "\n".join(
                b.get("text", "") for b in blocks if b.get("type") == "text"
            ).strip()
        except requests.RequestException as exc:
            raise LLMError(f"Pemanggilan Anthropic API gagal: {exc}") from exc
