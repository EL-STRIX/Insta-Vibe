"""SQLAlchemy models for Profile, Collection, and ProfileSnapshot (Database §4)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    BIGINT,
    BOOLEAN,
    TEXT,
    VARCHAR,
    CheckConstraint,
    ForeignKey,
    Index,
)
from sqlalchemy.dialects.mysql import JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON as FallbackJSON

from backend.app.core.constants import JobStatus, Mode
from backend.app.db.session import Base, BigIntPk, DateTimeType

if TYPE_CHECKING:
    from backend.app.db.models.ai import AIReport, AnalysisStage
    from backend.app.db.models.content import Comment, ExternalLink, Hashtag, Post, TaggedPost
    from backend.app.db.models.job import Job
    from backend.app.db.models.module_result import ModuleResult
    from backend.app.db.models.operational import MediaAsset
    from backend.app.db.models.statistics import Statistic
    from backend.app.db.models.vibe import Vibe

JsonType = JSON().with_variant(FallbackJSON(), "sqlite")


class Profile(Base):
    __tablename__ = "profiles"

    id: Mapped[int] = mapped_column(BigIntPk, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(VARCHAR(40), unique=True, nullable=False, index=True)
    profile_url: Mapped[str | None] = mapped_column(VARCHAR(300), nullable=True)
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
    collections: Mapped[list[Collection]] = relationship(
        "Collection", back_populates="profile", cascade="all, delete-orphan"
    )
    vibes: Mapped[list[Vibe]] = relationship(
        "Vibe", back_populates="profile", cascade="all, delete-orphan"
    )
    media_assets: Mapped[list[MediaAsset]] = relationship(
        "MediaAsset", back_populates="profile", cascade="all, delete-orphan"
    )


class Collection(Base):
    __tablename__ = "collections"
    __table_args__ = (
        CheckConstraint(
            f"mode IN ('{Mode.STANDARD}', '{Mode.DEEP}', '{Mode.CUSTOM}')",
            name="chk_collections_mode",
        ),
        CheckConstraint(
            f"status IN ('{JobStatus.QUEUED}', '{JobStatus.RUNNING}', '{JobStatus.COMPLETED}', '{JobStatus.PARTIAL}', '{JobStatus.FAILED}')",
            name="chk_collections_status",
        ),
        Index("idx_collections_cache_lookup", "profile_id", "mode", "created_at"),
        Index("idx_collections_expires", "expires_at"),
    )

    id: Mapped[int] = mapped_column(BigIntPk, primary_key=True, autoincrement=True)
    profile_id: Mapped[int] = mapped_column(
        BIGINT, ForeignKey("profiles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    mode: Mapped[str] = mapped_column(VARCHAR(10), default=Mode.STANDARD, nullable=False)
    provider: Mapped[str] = mapped_column(VARCHAR(30), default="instaloader", nullable=False)
    provider_version: Mapped[str | None] = mapped_column(VARCHAR(30), nullable=True)
    status: Mapped[str] = mapped_column(VARCHAR(10), default=JobStatus.QUEUED, nullable=False)
    configuration: Mapped[dict[str, Any]] = mapped_column(JsonType, nullable=False, default=dict)
    started_at: Mapped[datetime | None] = mapped_column(DateTimeType, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTimeType, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTimeType, default=lambda: datetime.now(UTC), nullable=False
    )
    expires_at: Mapped[datetime] = mapped_column(DateTimeType, nullable=False)
    error_code: Mapped[str | None] = mapped_column(VARCHAR(40), nullable=True)
    error_summary: Mapped[str | None] = mapped_column(TEXT, nullable=True)

    # Relationships
    profile: Mapped[Profile] = relationship("Profile", back_populates="collections")
    snapshot: Mapped[ProfileSnapshot | None] = relationship(
        "ProfileSnapshot", back_populates="collection", uselist=False, cascade="all, delete-orphan"
    )
    module_results: Mapped[list[ModuleResult]] = relationship(
        "ModuleResult", back_populates="collection", cascade="all, delete-orphan"
    )
    posts: Mapped[list[Post]] = relationship(
        "Post", back_populates="collection", cascade="all, delete-orphan"
    )
    comments: Mapped[list[Comment]] = relationship(
        "Comment", back_populates="collection", cascade="all, delete-orphan"
    )
    tagged_posts: Mapped[list[TaggedPost]] = relationship(
        "TaggedPost", back_populates="collection", cascade="all, delete-orphan"
    )
    hashtags: Mapped[list[Hashtag]] = relationship(
        "Hashtag", back_populates="collection", cascade="all, delete-orphan"
    )
    external_links: Mapped[list[ExternalLink]] = relationship(
        "ExternalLink", back_populates="collection", cascade="all, delete-orphan"
    )
    statistics: Mapped[list[Statistic]] = relationship(
        "Statistic", back_populates="collection", cascade="all, delete-orphan"
    )
    reports: Mapped[list[AIReport]] = relationship(
        "AIReport", back_populates="collection", cascade="all, delete-orphan"
    )
    analysis_stages: Mapped[list[AnalysisStage]] = relationship(
        "AnalysisStage", back_populates="collection", cascade="all, delete-orphan"
    )
    vibes: Mapped[list[Vibe]] = relationship(
        "Vibe", back_populates="collection", cascade="all, delete-orphan"
    )
    jobs: Mapped[list[Job]] = relationship(
        "Job", back_populates="collection", cascade="all, delete-orphan"
    )


class ProfileSnapshot(Base):
    __tablename__ = "profile_snapshots"

    collection_id: Mapped[int] = mapped_column(
        BIGINT, ForeignKey("collections.id", ondelete="CASCADE"), primary_key=True
    )
    full_name: Mapped[str | None] = mapped_column(VARCHAR(150), nullable=True)
    biography: Mapped[str | None] = mapped_column(TEXT, nullable=True)
    external_url: Mapped[str | None] = mapped_column(VARCHAR(500), nullable=True)
    avatar_source_url: Mapped[str | None] = mapped_column(VARCHAR(1000), nullable=True)
    follower_count: Mapped[int | None] = mapped_column(BIGINT, nullable=True)
    following_count: Mapped[int | None] = mapped_column(BIGINT, nullable=True)
    media_count: Mapped[int | None] = mapped_column(BIGINT, nullable=True)
    is_verified: Mapped[bool | None] = mapped_column(BOOLEAN, nullable=True)
    is_private: Mapped[bool | None] = mapped_column(BOOLEAN, nullable=True)
    business_category: Mapped[str | None] = mapped_column(VARCHAR(120), nullable=True)
    extra: Mapped[dict[str, Any] | None] = mapped_column(JsonType, nullable=True)

    collection: Mapped[Collection] = relationship("Collection", back_populates="snapshot")
