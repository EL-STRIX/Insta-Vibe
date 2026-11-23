"""SQLAlchemy model for Vibes (Database §8.1)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    BIGINT,
    BOOLEAN,
    CHAR,
    VARCHAR,
    CheckConstraint,
    ForeignKey,
    Index,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.core.constants import Depth, JobStatus, ReportState, ReviewState, Tone
from backend.app.db.session import Base, BigIntPk, DateTimeType

if TYPE_CHECKING:
    from backend.app.db.models.ai import VibeReport
    from backend.app.db.models.job import Job
    from backend.app.db.models.profile import Collection, Profile


class Vibe(Base):
    __tablename__ = "vibes"
    __table_args__ = (
        CheckConstraint(
            f"depth IN ('{Depth.QUICK}', '{Depth.FULL}')",
            name="chk_vibes_depth",
        ),
        CheckConstraint(
            f"status IN ('{JobStatus.QUEUED}', '{JobStatus.RUNNING}', '{JobStatus.COMPLETED}', '{JobStatus.PARTIAL}', '{JobStatus.FAILED}')",
            name="chk_vibes_status",
        ),
        CheckConstraint(
            f"report_state IN ('{ReportState.PENDING}', '{ReportState.READY}', '{ReportState.FALLBACK}', '{ReportState.FAILED}')",
            name="chk_vibes_report_state",
        ),
        CheckConstraint(
            f"review_state IN ('{ReviewState.NONE}', '{ReviewState.PENDING}', '{ReviewState.READY}', '{ReviewState.FALLBACK}', '{ReviewState.FAILED}')",
            name="chk_vibes_review_state",
        ),
        CheckConstraint(
            f"tone_requested IN ('{Tone.WHOLESOME}', '{Tone.MEDIUM}', '{Tone.UNHINGED}')",
            name="chk_vibes_tone_requested",
        ),
        Index("idx_vibes_device_created", "device_id", "created_at"),
        Index("idx_vibes_inflight_dup", "device_id", "profile_id", "depth", "status"),
        Index("idx_vibes_glowup", "profile_id", "device_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(BigIntPk, primary_key=True, autoincrement=True)
    public_id: Mapped[str] = mapped_column(CHAR(36), unique=True, nullable=False, index=True)
    device_id: Mapped[str] = mapped_column(CHAR(36), nullable=False, index=True)
    profile_id: Mapped[int] = mapped_column(
        BIGINT, ForeignKey("profiles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    collection_id: Mapped[int | None] = mapped_column(
        BIGINT, ForeignKey("collections.id", ondelete="CASCADE"), nullable=True, index=True
    )
    depth: Mapped[str] = mapped_column(VARCHAR(5), default=Depth.QUICK, nullable=False)
    tone_requested: Mapped[str] = mapped_column(VARCHAR(10), default=Tone.MEDIUM, nullable=False)
    tone_applied: Mapped[str] = mapped_column(VARCHAR(10), default=Tone.MEDIUM, nullable=False)
    status: Mapped[str] = mapped_column(VARCHAR(10), default=JobStatus.QUEUED, nullable=False)
    stage: Mapped[str | None] = mapped_column(VARCHAR(30), nullable=True)
    report_state: Mapped[str] = mapped_column(
        VARCHAR(10), default=ReportState.PENDING, nullable=False
    )
    review_state: Mapped[str] = mapped_column(VARCHAR(10), default=ReviewState.NONE, nullable=False)
    from_cache: Mapped[bool] = mapped_column(BOOLEAN, default=False, nullable=False)
    error_code: Mapped[str | None] = mapped_column(VARCHAR(40), nullable=True)
    error_message: Mapped[str | None] = mapped_column(VARCHAR(300), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTimeType, default=lambda: datetime.now(UTC), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTimeType,
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
        nullable=False,
    )

    # Relationships
    profile: Mapped[Profile] = relationship("Profile", back_populates="vibes")
    collection: Mapped[Collection | None] = relationship("Collection", back_populates="vibes")
    report_links: Mapped[list[VibeReport]] = relationship(
        "VibeReport", back_populates="vibe", cascade="all, delete-orphan"
    )
    jobs: Mapped[list[Job]] = relationship(
        "Job", back_populates="vibe", cascade="all, delete-orphan"
    )
