"""Model tabel llm_usage untuk pelacakan token dan durasi tiap panggilan LLM."""

from __future__ import annotations

from datetime import datetime, timezone

from backend.extensions import db


class LLMUsage(db.Model):
    __tablename__ = "llm_usage"

    id = db.Column(db.Integer, primary_key=True)
    provider = db.Column(db.String(32), nullable=False)
    model = db.Column(db.String(100), nullable=False)
    fallback_from = db.Column(db.String(100), nullable=True)
    input_tokens = db.Column(db.Integer, nullable=True)
    output_tokens = db.Column(db.Integer, nullable=True)
    total_tokens = db.Column(db.Integer, nullable=True)
    duration_ms = db.Column(db.Integer, nullable=False, default=0)
    remaining_tokens_provider = db.Column(db.Integer, nullable=True)
    created_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        index=True,
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "provider": self.provider,
            "model": self.model,
            "fallback_from": self.fallback_from,
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "total_tokens": self.total_tokens,
            "duration_ms": self.duration_ms,
            "remaining_tokens_provider": self.remaining_tokens_provider,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
