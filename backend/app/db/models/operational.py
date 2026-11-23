"""SQLAlchemy models for operational state: SystemState, ScanCounter, MediaAsset (Database §8.3-§8.5)."""

from __future__ import annotations

from datetime import UTC, date, datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    BIGINT,
    CHAR,
    DATE,
    INT,
    VARCHAR,
    CheckConstraint,
    ForeignKey,
    UniqueConstraint,
)
from sqlalchemy.dialects.mysql import JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON as FallbackJSON

from backend.app.core.constants import CounterKind, CounterScope
from backend.app.db.session import Base, BigIntPk, DateTimeType

if TYPE_CHECKING:
    from backend.app.db.models.profile import Profile

JsonType = JSON().with_variant(FallbackJSON(), "sqlite")


class SystemState(Base):
    __tablename__ = "system_state"

    key: Mapped[str] = mapped_column(VARCHAR(60), primary_key=True)
    value: Mapped[dict[str, Any]] = mapped_column(JsonType, nullable=False, default=dict)
    updated_at: Mapped[datetime] = mapped_column(
        DateTimeType,
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
        nullable=False,
    )


class ScanCounter(Base):
    __tablename__ = "scan_counters"
    __table_args__ = (
        CheckConstraint(
            f"counter IN ('{CounterKind.SCAN}', '{CounterKind.REVIEW}')",
            name="chk_scan_counters_kind",
        ),
        CheckConstraint(
            f"scope IN ('{CounterScope.DEVICE}', '{CounterScope.IP}')",
            name="chk_scan_counters_scope",
        ),
    )

    counter: Mapped[str] = mapped_column(VARCHAR(6), primary_key=True)
    scope: Mapped[str] = mapped_column(VARCHAR(6), primary_key=True)
    scope_key: Mapped[str] = mapped_column(CHAR(64), primary_key=True)
    day: Mapped[date] = mapped_column(DATE, primary_key=True)
    count: Mapped[int] = mapped_column(INT, default=1, nullable=False)


class MediaAsset(Base):
    __tablename__ = "media_assets"
    __table_args__ = (UniqueConstraint("url_hash", name="uq_media_assets_hash"),)

    id: Mapped[int] = mapped_column(BigIntPk, primary_key=True, autoincrement=True)
    url_hash: Mapped[str] = mapped_column(CHAR(64), nullable=False)
    profile_id: Mapped[int | None] = mapped_column(
        BIGINT, ForeignKey("profiles.id", ondelete="CASCADE"), nullable=True, index=True
    )
    file_path: Mapped[str] = mapped_column(VARCHAR(300), nullable=False)
    content_type: Mapped[str] = mapped_column(VARCHAR(40), nullable=False)
    bytes: Mapped[int] = mapped_column(INT, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTimeType, default=lambda: datetime.now(UTC), nullable=False
    )
    last_accessed_at: Mapped[datetime] = mapped_column(
        DateTimeType, default=lambda: datetime.now(UTC), nullable=False
    )

    profile: Mapped[Profile | None] = relationship("Profile", back_populates="media_assets")
