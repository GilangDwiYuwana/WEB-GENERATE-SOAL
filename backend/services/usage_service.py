"""Layanan penyimpanan dan agregasi pemakaian token LLM serta kuota harian."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from flask import current_app

from backend.core.rate_limiter import generate_rate_limiter
from backend.extensions import db
from backend.models.llm_usage import LLMUsage
from backend.services.llm.factory import get_gemini_fallback_order
from backend.services.llm.gemini_client import gemini_cooldown_manager


def record_llm_usage_summary(summary: dict[str, Any] | None) -> LLMUsage | None:
    """Simpan ringkasan pemakaian satu batch/panggilan LLM ke tabel `llm_usage`."""
    if not summary:
        return None
    provider = str(summary.get("provider") or "unknown").strip().lower()
    model = str(summary.get("model") or provider).strip()
    is_na = bool(summary.get("tokens_na")) or provider == "mock"

    if is_na:
        in_tok = None
        out_tok = None
        tot_tok = None
    else:
        in_tok = max(0, int(summary.get("input_tokens") or 0))
        out_tok = max(0, int(summary.get("output_tokens") or 0))
        tot_tok = max(0, int(summary.get("total_tokens") or (in_tok + out_tok)))

    rem_raw = summary.get("remaining_tokens_provider")
    rem_provider = int(rem_raw) if rem_raw is not None else None
    duration_ms = max(0, int(summary.get("duration_ms") or 0))
    fallback_from = (
        str(summary.get("fallback_from")).strip()
        if summary.get("fallback_from")
        else None
    )

    row = LLMUsage(
        provider=provider,
        model=model,
        fallback_from=fallback_from,
        input_tokens=in_tok,
        output_tokens=out_tok,
        total_tokens=tot_tok,
        duration_ms=duration_ms,
        remaining_tokens_provider=rem_provider,
    )
    db.session.add(row)
    db.session.commit()
    return row


def _build_model_quota_entry(
    *,
    model_id: str,
    status_info: dict[str, Any] | None,
    tokens_used_today: int,
    requests_today: int,
    token_budget: int,
    provider_remaining: int | None,
) -> dict[str, Any]:
    sisa_budget = max(0, token_budget - tokens_used_today)
    sisa_token = provider_remaining if provider_remaining is not None else sisa_budget
    sisa_sumber = "provider" if provider_remaining is not None else "budget"
    sisa_pct = max(0, min(100, round((sisa_token / max(1, token_budget)) * 100)))
    status = (status_info or {}).get("status") or "aktif"
    cooldown_until = (status_info or {}).get("cooldown_until")
    return {
        "model": model_id,
        "status": status,
        "cooldown_until": cooldown_until,
        "tokens_used_today": tokens_used_today,
        "requests_today": requests_today,
        "token_budget": token_budget,
        "sisa_token": sisa_token,
        "sisa_token_budget": sisa_budget,
        "sisa_token_provider": provider_remaining,
        "sisa_token_sumber": sisa_sumber,
        "sisa_pct": sisa_pct,
    }


def get_usage_snapshot(
    *,
    user_identity: str | None = None,
    runtime_settings: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Kembalikan ringkasan pemakaian token harian, sisa limit per model, dan panggilan terakhir hari ini."""
    now_utc = datetime.now(timezone.utc)
    today_start_naive = now_utc.replace(hour=0, minute=0, second=0, microsecond=0, tzinfo=None)

    today_rows = (
        LLMUsage.query.filter(LLMUsage.created_at >= today_start_naive)
        .order_by(LLMUsage.id.desc())
        .all()
    )
    total_terpakai = sum(
        max(0, int(r.total_tokens))
        for r in today_rows
        if r.total_tokens is not None
    )

    last_row = today_rows[0] if today_rows else None
    token_budget = max(1, int(current_app.config.get("TOKEN_BUDGET", 1_000_000)))
    sisa_budget = max(0, token_budget - total_terpakai)

    sisa_provider: int | None = None
    if last_row and last_row.remaining_tokens_provider is not None:
        sisa_provider = max(0, int(last_row.remaining_tokens_provider))

    sisa_token = sisa_provider if sisa_provider is not None else sisa_budget
    sisa_sumber = "provider" if sisa_provider is not None else "budget"

    # Rate limit status (read-only peek)
    if runtime_settings is None:
        from backend.services.generator_service import get_runtime_settings

        runtime_settings = get_runtime_settings()

    rate_enabled = bool(runtime_settings.get("rate_limit_enabled", True))
    max_req = int(current_app.config.get("GENERATE_RATE_LIMIT_MAX", 10))
    window_sec = int(current_app.config.get("GENERATE_RATE_LIMIT_WINDOW_SECONDS", 60))
    limiter_key = f"user:{user_identity or 'anonymous'}"
    if rate_enabled and max_req > 0:
        rem_req, retry_after = generate_rate_limiter.peek(
            limiter_key, max_requests=max_req, window_seconds=window_sec
        )
    else:
        rem_req, retry_after = None, 0

    active_provider = str(runtime_settings.get("llm_provider") or current_app.config.get("LLM_PROVIDER", "mock"))
    active_model = str(runtime_settings.get("llm_model") or active_provider)
    gemini_setting = str(runtime_settings.get("gemini_model") or "auto").strip() or "auto"
    fallback_order = get_gemini_fallback_order(current_app.config)
    fallback_status = gemini_cooldown_manager.get_status(fallback_order)
    available_models = list(
        runtime_settings.get("gemini_available_models")
        or ["auto", *fallback_order]
    )

    # Agregasi pemakaian & sisa limit hari ini per model
    per_model_stats: dict[str, dict[str, Any]] = {}
    for r in today_rows:
        m_name = str(r.model or "").strip()
        if not m_name:
            continue
        entry = per_model_stats.setdefault(
            m_name,
            {"tokens": 0, "requests": 0, "provider_remaining": None},
        )
        entry["requests"] += 1
        if r.total_tokens is not None:
            entry["tokens"] += max(0, int(r.total_tokens))
        if (
            entry["provider_remaining"] is None
            and r.remaining_tokens_provider is not None
        ):
            entry["provider_remaining"] = max(0, int(r.remaining_tokens_provider))

    status_by_model: dict[str, dict[str, Any]] = {
        s["model"]: s for s in fallback_status
    }
    tracked_models: list[str] = []
    for candidate in [
        *fallback_order,
        *([gemini_setting] if gemini_setting.lower() != "auto" else []),
        *[m for m in available_models if m.lower() != "auto"],
    ]:
        clean = str(candidate or "").strip()
        if clean and clean not in tracked_models:
            tracked_models.append(clean)

    # Pastikan status cooldown juga dihitung untuk model tambahan di luar fallback_order
    extra_models = [m for m in tracked_models if m not in status_by_model]
    if extra_models:
        for s in gemini_cooldown_manager.get_status(extra_models):
            status_by_model[s["model"]] = s

    model_quotas = [
        _build_model_quota_entry(
            model_id=m,
            status_info=status_by_model.get(m),
            tokens_used_today=per_model_stats.get(m, {}).get("tokens", 0),
            requests_today=per_model_stats.get(m, {}).get("requests", 0),
            token_budget=token_budget,
            provider_remaining=per_model_stats.get(m, {}).get("provider_remaining"),
        )
        for m in tracked_models
    ]

    selected_model_quota = None
    if active_provider == "gemini" and gemini_setting.lower() != "auto":
        selected_model_quota = next(
            (q for q in model_quotas if q["model"] == gemini_setting),
            None,
        )

    last_call = None
    if last_row:
        is_mock_row = last_row.provider == "mock" or last_row.total_tokens is None
        last_call = {
            "id": last_row.id,
            "provider": last_row.provider,
            "model": last_row.model,
            "fallback_from": last_row.fallback_from,
            "input_tokens": None if is_mock_row else last_row.input_tokens,
            "output_tokens": None if is_mock_row else last_row.output_tokens,
            "total_tokens": None if is_mock_row else last_row.total_tokens,
            "tokens_na": is_mock_row,
            "duration_ms": last_row.duration_ms,
            "remaining_tokens_provider": last_row.remaining_tokens_provider,
            "created_at": last_row.created_at.isoformat() if last_row.created_at else None,
        }

    return {
        "provider": active_provider,
        "model": active_model,
        "gemini_model_setting": gemini_setting,
        "gemini_fallback_order": fallback_order,
        "available_models": available_models,
        "fallback_status": fallback_status,
        "model_quotas": model_quotas,
        "selected_model_quota": selected_model_quota,
        "token_budget": token_budget,
        "periode": "harian",
        "total_terpakai": total_terpakai,
        "sisa_token": sisa_token,
        "sisa_token_budget": sisa_budget,
        "sisa_token_provider": sisa_provider,
        "sisa_token_sumber": sisa_sumber,
        "last_call": last_call,
        "rate_limit": {
            "enabled": rate_enabled,
            "max_requests": max_req,
            "window_seconds": window_sec,
            "remaining_requests": rem_req,
            "retry_after_seconds": retry_after,
        },
    }
