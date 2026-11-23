"""Pydantic schemas for Profile Review requests and payloads (API §4.6, AI Analysis §6.3)."""

from typing import Any

from pydantic import BaseModel, Field


class ReviewResponseData(BaseModel):
    review_state: str = Field(
        ..., description="Review state: none, pending, ready, fallback, failed"
    )
    poll_after_ms: int | None = None
    review: dict[str, Any] | None = None
    error: dict[str, Any] | None = None
