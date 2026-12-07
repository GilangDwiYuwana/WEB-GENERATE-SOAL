"""Factory pemilihan LLMProvider dari konfigurasi aplikasi dan daftar model perbandingan."""

from __future__ import annotations

from typing import Any, Mapping

from backend.services.llm.anthropic_client import AnthropicProvider
from backend.services.llm.base import LLMError, LLMProvider
from backend.services.llm.gemini_client import (
    DEFAULT_GEMINI_FALLBACK_ORDER,
    GeminiProvider,
)
from backend.services.llm.mock_client import MockLLMProvider

COMPARISON_MODEL_CATALOG: list[dict[str, str]] = [
    {"id": "gemini-3.8-flash", "provider": "gemini", "label": "Gemini 3.8 Flash"},
    {"id": "gemini-3.5-flash-lite", "provider": "gemini", "label": "Gemini 3.5 Flash Lite"},
    {"id": "gemini-3.6-flash", "provider": "gemini", "label": "Gemini 3.6 Flash"},
    {"id": "gemini-2.0-flash", "provider": "gemini", "label": "Gemini 2.0 Flash"},
    {"id": "gemini-3.1-flash-lite", "provider": "gemini", "label": "Gemini 3.1 Flash Lite"},
    {"id": "gemini-2.5-flash", "provider": "gemini", "label": "Gemini 2.5 Flash"},
    {"id": "claude-sonnet-4-20250514", "provider": "anthropic", "label": "Claude Sonnet 4"},
    {"id": "claude-3-5-haiku-latest", "provider": "anthropic", "label": "Claude 3.5 Haiku"},
    {"id": "mock", "provider": "mock", "label": "Mock (Offline Deterministik)"},
]


def _infer_provider_for_model(model_id: str, config: Mapping[str, object]) -> str:
    low = (model_id or "").strip().lower()
    if low == "mock" or low.startswith("mock"):
        return "mock"
    if low.startswith("gemini"):
        return "gemini"
    if low.startswith("claude"):
        return "anthropic"
    return str(config.get("LLM_PROVIDER", "mock")).strip().lower()


def get_gemini_fallback_order(config: Mapping[str, object]) -> list[str]:
    raw_fallbacks = config.get("GEMINI_MODEL_FALLBACK") or config.get("GEMINI_FALLBACK_MODELS")
    if isinstance(raw_fallbacks, str):
        items = [m.strip() for m in raw_fallbacks.split(",") if m.strip()]
    elif isinstance(raw_fallbacks, (list, tuple)):
        items = [str(m).strip() for m in raw_fallbacks if str(m).strip()]
    else:
        items = []
    return items or list(DEFAULT_GEMINI_FALLBACK_ORDER)


def get_llm_provider(
    config: Mapping[str, object],
    runtime_settings: Mapping[str, object] | None = None,
    *,
    model_override: str | None = None,
) -> LLMProvider:
    is_explicit_override = bool(model_override)
    if is_explicit_override:
        clean_model = str(model_override).strip()
        provider_name = _infer_provider_for_model(clean_model, config)
    else:
        clean_model = ""
        provider_name = str(config.get("LLM_PROVIDER", "mock")).strip().lower()

    if provider_name == "mock":
        return MockLLMProvider()

    if provider_name == "anthropic":
        chosen_model = clean_model or str(
            config.get("ANTHROPIC_MODEL", "claude-sonnet-4-20250514")
        )
        return AnthropicProvider(
            api_key=str(config.get("ANTHROPIC_API_KEY", "")),
            model=chosen_model,
        )

    if provider_name == "gemini":
        fallback_models = get_gemini_fallback_order(config)
        cooldown_minutes = int(config.get("GEMINI_COOLDOWN_MINUTES", 60) or 60)

        if is_explicit_override:
            # Mode Bandingkan Model: jalankan model spesifik apa adanya tanpa Auto Fallback
            return GeminiProvider(
                api_key=str(config.get("GEMINI_API_KEY", "")),
                model=clean_model,
                fallback_models=fallback_models,
                cooldown_minutes=cooldown_minutes,
                auto_fallback=False,
            )

        override_model = (
            str(runtime_settings.get("gemini_model") or "").strip()
            if runtime_settings
            else ""
        )
        chosen_model = override_model or str(config.get("GEMINI_MODEL", "auto") or "auto")
        return GeminiProvider(
            api_key=str(config.get("GEMINI_API_KEY", "")),
            model=chosen_model,
            fallback_models=fallback_models,
            cooldown_minutes=cooldown_minutes,
            auto_fallback=(chosen_model.strip().lower() == "auto"),
        )

    raise LLMError(
        f"LLM_PROVIDER '{provider_name}' tidak dikenali. Pilih: mock, anthropic, atau gemini."
    )


def list_comparison_models(config: Mapping[str, object]) -> list[dict[str, Any]]:
    """Daftar model yang dapat dipilih pada mode Bandingkan Model (tanpa membocorkan API key)."""
    has_gemini = bool(str(config.get("GEMINI_API_KEY", "")).strip())
    has_anthropic = bool(str(config.get("ANTHROPIC_API_KEY", "")).strip())
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in COMPARISON_MODEL_CATALOG:
        prov = item["provider"]
        configured = (
            True
            if prov == "mock"
            else (has_gemini if prov == "gemini" else has_anthropic)
        )
        seen.add(item["id"])
        out.append({**item, "configured": configured})

    # Sertakan model dari .env bila kustom (kecuali 'auto')
    for env_key, prov in (("GEMINI_MODEL", "gemini"), ("ANTHROPIC_MODEL", "anthropic")):
        m = str(config.get(env_key, "")).strip()
        if m and m.lower() != "auto" and m not in seen:
            configured = has_gemini if prov == "gemini" else has_anthropic
            out.insert(0, {"id": m, "provider": prov, "label": m, "configured": configured})
            seen.add(m)
    return out
