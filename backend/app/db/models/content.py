"""SQLAlchemy models for Posts, Comments, TaggedPosts, Hashtags, ExternalLinks (Database §5)."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    BIGINT,
    BOOLEAN,
    CHAR,
    INT,
    SMALLINT,
    TEXT,
    VARCHAR,
    CheckConstraint,
    ForeignKey,
    Index,
    UniqueConstraint,
)
from sqlalchemy.dialects.mysql import JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON as FallbackJSON

from backend.app.db.session import Base, BigIntPk, DateTimeType

if TYPE_CHECKING:
    from backend.app.db.models.profile import Collection

JsonType = JSON().with_variant(FallbackJSON(), "sqlite")


class Post(Base):
    __tablename__ = "posts"
    __table_args__ = (
        UniqueConstraint("collection_id", "shortcode", name="uq_posts_col_shortcode"),
        CheckConstraint(
            "post_type IN ('image', 'video', 'carousel', 'reel')",
            name="chk_posts_type",
        ),
        Index("idx_posts_collection_posted", "collection_id", "posted_at"),
    )

    id: Mapped[int] = mapped_column(BigIntPk, primary_key=True, autoincrement=True)
    collection_id: Mapped[int] = mapped_column(
        BIGINT, ForeignKey("collections.id", ondelete="CASCADE"), nullable=False, index=True
    )
    shortcode: Mapped[str] = mapped_column(VARCHAR(40), nullable=False)
    post_type: Mapped[str] = mapped_column(VARCHAR(15), nullable=False)
    caption: Mapped[str | None] = mapped_column(TEXT, nullable=True)
    posted_at: Mapped[datetime | None] = mapped_column(DateTimeType, nullable=True)
    likes_count: Mapped[int | None] = mapped_column(BIGINT, nullable=True)
    comments_count: Mapped[int | None] = mapped_column(BIGINT, nullable=True)
    views_count: Mapped[int | None] = mapped_column(BIGINT, nullable=True)
    carousel_count: Mapped[int | None] = mapped_column(SMALLINT, nullable=True)
    location_name: Mapped[str | None] = mapped_column(VARCHAR(200), nullable=True)
    hashtags: Mapped[list[str] | None] = mapped_column(JsonType, nullable=True)
    mentions: Mapped[list[str] | None] = mapped_column(JsonType, nullable=True)
    is_sponsored: Mapped[bool | None] = mapped_column(BOOLEAN, nullable=True)
    permalink: Mapped[str | None] = mapped_column(VARCHAR(300), nullable=True)
    thumbnail_source_url: Mapped[str | None] = mapped_column(VARCHAR(1000), nullable=True)
    selection_group: Mapped[str | None] = mapped_column(
        VARCHAR(10), nullable=True
    )  # recent, older, top
    media_metadata: Mapped[dict[str, Any] | None] = mapped_column(JsonType, nullable=True)

    collection: Mapped[Collection] = relationship("Collection", back_populates="posts")
    comments: Mapped[list[Comment]] = relationship(
        "Comment", back_populates="post", cascade="all, delete-orphan"
    )


class Comment(Base):
    __tablename__ = "comments"
    __table_args__ = (
        UniqueConstraint("post_id", "external_id", name="uq_comments_post_ext_id"),
        Index("idx_comments_post", "post_id"),
    )

    id: Mapped[int] = mapped_column(BigIntPk, primary_key=True, autoincrement=True)
    collection_id: Mapped[int] = mapped_column(
        BIGINT, ForeignKey("collections.id", ondelete="CASCADE"), nullable=False, index=True
    )
    post_id: Mapped[int] = mapped_column(
        BIGINT, ForeignKey("posts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    external_id: Mapped[str | None] = mapped_column(VARCHAR(60), nullable=True)
    text: Mapped[str] = mapped_column(TEXT, nullable=False)
    commented_at: Mapped[datetime | None] = mapped_column(DateTimeType, nullable=True)
    likes_count: Mapped[int | None] = mapped_column(BIGINT, nullable=True)
    author_hash: Mapped[str | None] = mapped_column(CHAR(64), nullable=True)
    parent_id: Mapped[int | None] = mapped_column(
        BIGINT, ForeignKey("comments.id", ondelete="SET NULL"), nullable=True
    )

    collection: Mapped[Collection] = relationship("Collection", back_populates="comments")
    post: Mapped[Post] = relationship("Post", back_populates="comments")


class TaggedPost(Base):
    __tablename__ = "tagged_posts"
    __table_args__ = (
        UniqueConstraint("collection_id", "shortcode", name="uq_tagged_col_shortcode"),
    )

    id: Mapped[int] = mapped_column(BigIntPk, primary_key=True, autoincrement=True)
    collection_id: Mapped[int] = mapped_column(
        BIGINT, ForeignKey("collections.id", ondelete="CASCADE"), nullable=False, index=True
    )
    shortcode: Mapped[str] = mapped_column(VARCHAR(40), nullable=False)
    caption: Mapped[str | None] = mapped_column(TEXT, nullable=True)
    posted_at: Mapped[datetime | None] = mapped_column(DateTimeType, nullable=True)
    metadata_json: Mapped[dict[str, Any] | None] = mapped_column(
        "metadata", JsonType, nullable=True
    )

    collection: Mapped[Collection] = relationship("Collection", back_populates="tagged_posts")


class Hashtag(Base):
    __tablename__ = "hashtags"
    __table_args__ = (UniqueConstraint("collection_id", "hashtag", name="uq_hashtags_col_tag"),)

    id: Mapped[int] = mapped_column(BigIntPk, primary_key=True, autoincrement=True)
    collection_id: Mapped[int] = mapped_column(
        BIGINT, ForeignKey("collections.id", ondelete="CASCADE"), nullable=False, index=True
    )
    hashtag: Mapped[str] = mapped_column(VARCHAR(100), nullable=False)
    usage_count: Mapped[int] = mapped_column(INT, default=1, nullable=False)

    collection: Mapped[Collection] = relationship("Collection", back_populates="hashtags")


class ExternalLink(Base):
    __tablename__ = "external_links"
    __table_args__ = (Index("idx_ext_links_col", "collection_id"),)

    id: Mapped[int] = mapped_column(BigIntPk, primary_key=True, autoincrement=True)
    collection_id: Mapped[int] = mapped_column(
        BIGINT, ForeignKey("collections.id", ondelete="CASCADE"), nullable=False, index=True
    )
    url: Mapped[str] = mapped_column(VARCHAR(1000), nullable=False)
    link_type: Mapped[str | None] = mapped_column(VARCHAR(40), nullable=True)

    collection: Mapped[Collection] = relationship("Collection", back_populates="external_links")
