"""Pydantic schemas for Vibes, Scan requests, and Glow-up comparisons (API §4.1 - §4.5b)."""

from typing import Any

from pydantic import BaseModel, Field

from backend.app.core.constants import Depth, Tone


class CreateVibeRequest(BaseModel):
    profile: str = Field(..., description="Instagram username or profile URL")
    tone: Tone = Field(default=Tone.MEDIUM, description="Humor tone for the vibe report")
    depth: Depth = Field(
        default=Depth.QUICK, description="Scan depth: quick (standard) or full (deep)"
    )


class CreateVibeResponseData(BaseModel):
    vibe_id: str
    status: str
    cached: bool
    existing: bool
    tone_requested: str
    tone_applied: str
    poll_after_ms: int | None = 1500


class VibeProfileData(BaseModel):
    username: str
    full_name: str | None = None
    avatar_url: str | None = None
    is_verified: bool | None = False


class VibeStageData(BaseModel):
    key: str
    status: str


class VibeCollectionData(BaseModel):
    collected_at: str | None = None
    age_hours: float | None = None
    from_cache: bool = False
    posts_collected: int = 0
    provider: str = "instaloader"


class VibeCoverageSummary(BaseModel):
    completed: int = 0
    sampled: int = 0
    partial: int = 0
    restricted: int = 0
    unsupported: int = 0
    failed: int = 0
    skipped: int = 0
    pending: int = 0
    running: int = 0


class VibeErrorData(BaseModel):
    code: str
    message: str


class VibeDetailResponseData(BaseModel):
    vibe_id: str
    status: str
    poll_after_ms: int | None = None
    profile: VibeProfileData | None = None
    tone_requested: str
    tone_applied: str
    depth: str
    stage: str | None = None
    stages: list[VibeStageData] = Field(default_factory=list)
    collection: VibeCollectionData | None = None
    coverage_summary: VibeCoverageSummary = Field(default_factory=VibeCoverageSummary)
    error: VibeErrorData | None = None
    report_state: str
    review_state: str = "none"
    facts: dict[str, Any] = Field(default_factory=dict)
    report: dict[str, Any] | None = None


class VibeHistoryItem(BaseModel):
    vibe_id: str
    username: str
    avatar_url: str | None = None
    status: str
    archetype: str | None = None
    aura: str | None = None
    vibe_score: int | None = None
    created_at: str
    tone_applied: str
    depth: str


class VibeHistoryResponseData(BaseModel):
    items: list[VibeHistoryItem]
    page: int
    page_size: int
    total: int


class GlowupAxisDelta(BaseModel):
    current: float | None = None
    previous: float | None = None
    delta: float | None = None


class GlowupResponseData(BaseModel):
    profile: str
    current_vibe_id: str
    previous_vibe_id: str
    comparable: bool
    reason: str | None = None
    current_sample_size: int = 0
    previous_sample_size: int = 0
    current_collected_at: str | None = None
    previous_collected_at: str | None = None
    vibe_score_delta: int | None = None
    radar_deltas: dict[str, GlowupAxisDelta] = Field(default_factory=dict)
    metrics: dict[str, Any] = Field(default_factory=dict)
