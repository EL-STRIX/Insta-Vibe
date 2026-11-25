"""Pydantic schemas for Module coverage and Under-the-Hood queries (API §6, §9)."""

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class SamplingInfo(BaseModel):
    total_known: int | None = None
    collected: int
    limit: int
    method: str
    collected_at: str | None = None
    partial: bool = False
    reason: str | None = None


class ModuleItemResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    key: str
    number: int
    name: str = ""
    status: str
    module_class: str = Field(..., alias="class")
    records_collected: int = 0
    sampling: SamplingInfo | None = None
    message: str | None = None


class ModuleDetailResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    key: str
    number: int
    name: str = ""
    status: str
    module_class: str = Field(..., alias="class")
    records_collected: int = 0
    sampling: SamplingInfo | None = None
    limitations: list[str] = Field(default_factory=list)
    items: list[dict[str, Any]] = Field(default_factory=list)
    page: int = 1
    page_size: int = 20
    total: int = 0
