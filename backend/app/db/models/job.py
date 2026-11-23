"""SQLAlchemy model for Jobs (Database §8.2)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    BIGINT,
    TEXT,
    VARCHAR,
    CheckConstraint,
    ForeignKey,
    Index,
)
from sqlalchemy.dialects.mysql import JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON as FallbackJSON

from backend.app.core.constants import JobStatus, JobType
from backend.app.db.session import Base, BigIntPk, DateTimeType, TinyIntType

if TYPE_CHECKING:
    from backend.app.db.models.profile import Collection
    from backend.app.db.models.vibe import Vibe

JsonType = JSON().with_variant(FallbackJSON(), "sqlite")


class Job(Base):
    __tablename__ = "jobs"
    __table_args__ = (
        CheckConstraint(
            f"job_type IN ('{JobType.COLLECTION}', '{JobType.AI_ANALYSIS}', '{JobType.AI_REVIEW}', '{JobType.PURGE}')",
            name="chk_jobs_type",
        ),
        CheckConstraint(
            f"status IN ('{JobStatus.QUEUED}', '{JobStatus.RUNNING}', '{JobStatus.COMPLETED}', '{JobStatus.PARTIAL}', '{JobStatus.FAILED}')",
            name="chk_jobs_status",
        ),
        Index("idx_jobs_claim", "status", "run_after"),
        Index("idx_jobs_recovery", "status", "heartbeat_at"),
        Index("idx_jobs_collection_type", "collection_id", "job_type"),
    )

    id: Mapped[int] = mapped_column(BigIntPk, primary_key=True, autoincrement=True)
    job_type: Mapped[str] = mapped_column(VARCHAR(15), nullable=False)
    vibe_id: Mapped[int | None] = mapped_column(
        BIGINT, ForeignKey("vibes.id", ondelete="CASCADE"), nullable=True, index=True
    )
    collection_id: Mapped[int | None] = mapped_column(
        BIGINT, ForeignKey("collections.id", ondelete="CASCADE"), nullable=True, index=True
    )
    payload: Mapped[dict[str, Any] | None] = mapped_column(JsonType, nullable=True)
    status: Mapped[str] = mapped_column(VARCHAR(10), default=JobStatus.QUEUED, nullable=False)
    stage: Mapped[str | None] = mapped_column(VARCHAR(30), nullable=True)
    attempts: Mapped[int] = mapped_column(TinyIntType, default=0, nullable=False)
    max_attempts: Mapped[int] = mapped_column(TinyIntType, default=2, nullable=False)
    locked_by: Mapped[str | None] = mapped_column(VARCHAR(100), nullable=True)
    heartbeat_at: Mapped[datetime | None] = mapped_column(DateTimeType, nullable=True)
    run_after: Mapped[datetime] = mapped_column(
        DateTimeType, default=lambda: datetime.now(UTC), nullable=False
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTimeType, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTimeType, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTimeType, default=lambda: datetime.now(UTC), nullable=False
    )
    error_code: Mapped[str | None] = mapped_column(VARCHAR(40), nullable=True)
    error_message: Mapped[str | None] = mapped_column(TEXT, nullable=True)

    # Relationships
    vibe: Mapped[Vibe | None] = relationship("Vibe", back_populates="jobs")
    collection: Mapped[Collection | None] = relationship("Collection", back_populates="jobs")
