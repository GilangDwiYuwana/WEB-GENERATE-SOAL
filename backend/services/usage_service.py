"""Layanan penyimpanan dan agregasi pemakaian token LLM serta kuota harian."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from flask import current_app
from sqlalchemy import func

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


def get_usage_snapshot(
    *,
    user_identity: str | None = None,
    runtime_settings: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Kembalikan ringkasan pemakaian token harian, sisa token, sisa rate limit, dan panggilan terakhir."""
    now_utc = datetime.now(timezone.utc)
    today_start_naive = now_utc.replace(hour=0, minute=0, second=0, microsecond=0, tzinfo=None)

    total_today = (
        db.session.query(func.coalesce(func.sum(LLMUsage.total_tokens), 0))
        .filter(
            LLMUsage.created_at >= today_start_naive,
            LLMUsage.total_tokens.isnot(None),
        )
        .scalar()
    )
    total_terpakai = max(0, int(total_today or 0))

    last_row = LLMUsage.query.order_by(LLMUsage.id.desc()).first()
    token_budget = max(1, int(current_app.config.get("TOKEN_BUDGET", 1_000_000)))
    sisa_budget = max(0, token_budget - total_terpakai)

    sisa_provider: int | None = None
    if last_row and last_row.remaining_tokens_provider is not None:
        created = last_row.created_at
        if created is not None:
            created_naive = created.replace(tzinfo=None) if created.tzinfo else created
            if created_naive >= today_start_naive:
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
    fallback_order = get_gemini_fallback_order(current_app.config)
    fallback_status = gemini_cooldown_manager.get_status(fallback_order)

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
        "gemini_model_setting": str(runtime_settings.get("gemini_model") or "auto"),
        "gemini_fallback_order": fallback_order,
        "fallback_status": fallback_status,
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
