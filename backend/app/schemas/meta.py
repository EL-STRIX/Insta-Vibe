"""Pydantic schemas for /meta and discovery endpoints (API §7)."""

from typing import Any

from pydantic import BaseModel, Field


class MetaResponseData(BaseModel):
    demo_mode: bool
    tones: list[str] = Field(default_factory=lambda: ["wholesome", "medium", "unhinged"])
    depths: list[str] = Field(default_factory=lambda: ["quick", "full"])
    limits: dict[str, Any] = Field(default_factory=dict)
    cooldown_until: str | None = None
    demo_profiles: list[str] = Field(default_factory=list)
    schema_version: int = 2
    app_version: str = "2.1.0"
