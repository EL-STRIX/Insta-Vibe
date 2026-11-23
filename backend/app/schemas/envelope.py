"""Standard JSON envelopes for InstaVibe API responses (TRD §4.1, API §2)."""

from typing import Any, Generic, TypeVar

from pydantic import BaseModel, Field

DataT = TypeVar("DataT")


class ErrorDetails(BaseModel):
    code: str
    message: str
    details: dict[str, Any] = Field(default_factory=dict)


class ErrorResponse(BaseModel):
    success: bool = False
    error: ErrorDetails


class SuccessResponse(BaseModel, Generic[DataT]):
    success: bool = True
    message: str = "OK"
    data: DataT
