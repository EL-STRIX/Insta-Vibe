"""SQLAlchemy models for AI Reports, VibeReports, and AnalysisStages (Database §7)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    BIGINT,
    BOOLEAN,
    CHAR,
    INT,
    SMALLINT,
    VARCHAR,
    CheckConstraint,
    ForeignKey,
    Index,
    UniqueConstraint,
)
from sqlalchemy.dialects.mysql import JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON as FallbackJSON

from backend.app.core.constants import AnalysisStageKind, ReportState, Tone
from backend.app.db.session import Base, BigIntPk, DateTimeType, TinyIntType

if TYPE_CHECKING:
    from backend.app.db.models.profile import Collection
    from backend.app.db.models.vibe import Vibe

JsonType = JSON().with_variant(FallbackJSON(), "sqlite")


class AIReport(Base):
    __tablename__ = "ai_reports"
    __table_args__ = (
        UniqueConstraint("collection_id", "version", name="uq_ai_reports_col_version"),
        CheckConstraint(
            f"tone IN ('{Tone.WHOLESOME}', '{Tone.MEDIUM}', '{Tone.UNHINGED}')",
            name="chk_ai_reports_tone",
        ),
        CheckConstraint(
            f"state IN ('{ReportState.PENDING}', '{ReportState.READY}', '{ReportState.FALLBACK}', '{ReportState.FAILED}')",
            name="chk_ai_reports_state",
        ),
        Index(
            "idx_ai_reports_cache",
            "collection_id",
            "tone",
            "schema_version",
            "prompt_version",
            "state",
        ),
    )

    id: Mapped[int] = mapped_column(BigIntPk, primary_key=True, autoincrement=True)
    collection_id: Mapped[int] = mapped_column(
        BIGINT, ForeignKey("collections.id", ondelete="CASCADE"), nullable=False, index=True
    )
    version: Mapped[int] = mapped_column(INT, default=1, nullable=False)
    tone: Mapped[str] = mapped_column(VARCHAR(10), nullable=False)
    state: Mapped[str] = mapped_column(VARCHAR(10), default=ReportState.PENDING, nullable=False)
    provider: Mapped[str] = mapped_column(VARCHAR(30), default="groq", nullable=False)
    model_name: Mapped[str | None] = mapped_column(VARCHAR(150), nullable=True)
    prompt_version: Mapped[int] = mapped_column(SMALLINT, default=2, nullable=False)
    schema_version: Mapped[int] = mapped_column(SMALLINT, default=2, nullable=False)
    fallback: Mapped[bool] = mapped_column(BOOLEAN, default=False, nullable=False)
    repair_level: Mapped[int] = mapped_column(TinyIntType, default=0, nullable=False)
    sections_from_templates: Mapped[list[str] | None] = mapped_column(JsonType, nullable=True)
    facts: Mapped[dict[str, Any]] = mapped_column(JsonType, nullable=False, default=dict)
    report_data: Mapped[dict[str, Any] | None] = mapped_column(JsonType, nullable=True)
    limitations: Mapped[list[str] | None] = mapped_column(JsonType, nullable=True)
    token_usage: Mapped[dict[str, Any] | None] = mapped_column(JsonType, nullable=True)
    latency_ms: Mapped[int | None] = mapped_column(INT, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTimeType, default=lambda: datetime.now(UTC), nullable=False
    )

    collection: Mapped[Collection] = relationship("Collection", back_populates="reports")
    vibe_links: Mapped[list[VibeReport]] = relationship(
        "VibeReport", back_populates="report", cascade="all, delete-orphan"
    )


class VibeReport(Base):
    """Junction table connecting Vibes to their AIReport versions."""

    __tablename__ = "vibe_reports"

    vibe_id: Mapped[int] = mapped_column(
        BIGINT, ForeignKey("vibes.id", ondelete="CASCADE"), primary_key=True
    )
    report_id: Mapped[int] = mapped_column(
        BIGINT, ForeignKey("ai_reports.id", ondelete="CASCADE"), primary_key=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTimeType, default=lambda: datetime.now(UTC), nullable=False
    )

    vibe: Mapped[Vibe] = relationship("Vibe", back_populates="report_links")
    report: Mapped[AIReport] = relationship("AIReport", back_populates="vibe_links")


class AnalysisStage(Base):
    __tablename__ = "analysis_stages"
    __table_args__ = (
        UniqueConstraint(
            "collection_id", "kind", "batch_no", "input_hash", name="uq_stage_col_kind_batch_hash"
        ),
        CheckConstraint(
            f"kind IN ('{AnalysisStageKind.BATCH}', '{AnalysisStageKind.ANALYSIS}', '{AnalysisStageKind.SYNTHESIS}', '{AnalysisStageKind.REVIEW}')",
            name="chk_analysis_stage_kind",
        ),
        Index(
            "idx_analysis_stage_lookup", "collection_id", "kind", "prompt_version", "schema_version"
        ),
    )

    id: Mapped[int] = mapped_column(BigIntPk, primary_key=True, autoincrement=True)
    collection_id: Mapped[int] = mapped_column(
        BIGINT, ForeignKey("collections.id", ondelete="CASCADE"), nullable=False, index=True
    )
    kind: Mapped[str] = mapped_column(VARCHAR(20), nullable=False)
    batch_no: Mapped[int] = mapped_column(INT, default=0, nullable=False)
    prompt_version: Mapped[int] = mapped_column(SMALLINT, default=2, nullable=False)
    schema_version: Mapped[int] = mapped_column(SMALLINT, default=2, nullable=False)
    input_hash: Mapped[str] = mapped_column(CHAR(64), nullable=False)
    output: Mapped[dict[str, Any]] = mapped_column(JsonType, nullable=False, default=dict)
    fallback: Mapped[bool] = mapped_column(BOOLEAN, default=False, nullable=False)
    model_name: Mapped[str | None] = mapped_column(VARCHAR(150), nullable=True)
    repair_level: Mapped[int | None] = mapped_column(TinyIntType, nullable=True)
    token_usage: Mapped[dict[str, Any] | None] = mapped_column(JsonType, nullable=True)
    latency_ms: Mapped[int | None] = mapped_column(INT, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTimeType, default=lambda: datetime.now(UTC), nullable=False
    )

    collection: Mapped[Collection] = relationship("Collection", back_populates="analysis_stages")
