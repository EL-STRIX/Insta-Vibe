"""Data Loader building in-memory ProfileDataset from database (AI Analysis §2)."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import and_, desc, select

from backend.app.core.config import Settings, get_settings
from backend.app.core.constants import JobStatus
from backend.app.db.models.content import Comment, Post, TaggedPost
from backend.app.db.models.module_result import ModuleResult
from backend.app.db.models.profile import Collection, Profile, ProfileSnapshot
from backend.app.db.models.statistics import Statistic

# Regex patterns for privacy minimization: strip email and phone-like patterns
EMAIL_REGEX = re.compile(r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+")
PHONE_REGEX = re.compile(r"(?:\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}")


def sanitize_text(text: str | None) -> str:
    """Strip personal identifiers (emails, phone numbers) from bio and captions."""
    if not text:
        return ""
    cleaned = EMAIL_REGEX.sub("[email hidden]", text)
    cleaned = PHONE_REGEX.sub("[phone hidden]", cleaned)
    return cleaned.strip()


@dataclass
class PostRecord:
    id: str  # Alias P01, P02...
    shortcode: str
    post_type: str
    posted_at: datetime | None
    age_days: int
    likes_count: int | None
    comments_count: int | None
    views_count: int | None
    caption: str
    location_name: str | None
    hashtags: list[str] = field(default_factory=list)
    mentions: list[str] = field(default_factory=list)
    tagged_users: list[str] = field(default_factory=list)


@dataclass
class CommentRecord:
    on_post_id: str
    text: str
    likes_count: int | None


@dataclass
class ProfileDataset:
    collection_id: int
    username: str
    full_name: str | None
    bio: str
    external_url: str | None
    is_verified: bool
    is_private: bool
    follower_count: int | None
    following_count: int | None
    media_count: int | None
    business_category: str | None
    posts: list[PostRecord] = field(default_factory=list)
    comments: list[CommentRecord] = field(default_factory=list)
    tagged_count: int = 0
    statistics: dict[str, Any] = field(default_factory=dict)
    coverage: dict[str, str] = field(default_factory=dict)
    previous_snapshot: dict[str, Any] | None = None
    alias_to_shortcode: dict[str, str] = field(default_factory=dict)
    shortcode_to_alias: dict[str, str] = field(default_factory=dict)


def load_profile_dataset(
    arg1: Any,
    arg2: Any,
    settings: Settings | None = None,
) -> ProfileDataset:
    """Load profile, posts, comments, statistics, and coverage from DB into ProfileDataset."""
    if isinstance(arg1, int):
        collection_id = arg1
        db = arg2
    else:
        db = arg1
        collection_id = arg2

    cfg = settings or get_settings()

    coll = db.scalars(select(Collection).where(Collection.id == collection_id)).first()
    if not coll:
        return None

    profile = db.scalars(select(Profile).where(Profile.id == coll.profile_id)).first()
    if not profile:
        return None

    snap = db.scalars(
        select(ProfileSnapshot).where(ProfileSnapshot.collection_id == collection_id)
    ).first()

    # Load posts (ordered newest first)
    posts_stmt = (
        select(Post)
        .where(Post.collection_id == collection_id)
        .order_by(desc(Post.posted_at), desc(Post.id))
        .limit(cfg.AI_ANALYST_POSTS_FULL)
    )
    raw_posts = db.scalars(posts_stmt).all()

    now = datetime.now(UTC)
    posts: list[PostRecord] = []
    alias_map: dict[str, str] = {}
    shortcode_map: dict[str, str] = {}

    for i, p in enumerate(raw_posts, 1):
        alias = f"P{i:02d}"
        alias_map[alias] = p.shortcode
        shortcode_map[p.shortcode] = alias

        age_days = 0
        if p.posted_at:
            p_dt = p.posted_at.replace(tzinfo=UTC) if p.posted_at.tzinfo is None else p.posted_at
            age_days = max(0, (now - p_dt).days)

        sanitized_caption = sanitize_text(p.caption)
        # Truncate to analyst caption budget
        if len(sanitized_caption) > cfg.AI_ANALYST_CAPTION_CHARS:
            sanitized_caption = sanitized_caption[: cfg.AI_ANALYST_CAPTION_CHARS] + "..."

        tagged_users = p.media_metadata.get("tagged_users", []) if p.media_metadata else []

        posts.append(
            PostRecord(
                id=alias,
                shortcode=p.shortcode,
                post_type=p.post_type,
                posted_at=p.posted_at,
                age_days=age_days,
                likes_count=p.likes_count,
                comments_count=p.comments_count,
                views_count=p.views_count,
                caption=sanitized_caption,
                location_name=p.location_name,
                hashtags=p.hashtags or [],
                mentions=p.mentions or [],
                tagged_users=tagged_users,
            )
        )

    # Load comments sample (anonymized: no usernames)
    comments_stmt = (
        select(Comment)
        .where(Comment.collection_id == collection_id)
        .order_by(desc(Comment.likes_count), desc(Comment.id))
        .limit(30)
    )
    raw_comments = db.scalars(comments_stmt).all()

    # Find parent post alias for each comment
    comments: list[CommentRecord] = []
    post_id_to_alias = {p.id: shortcode_map.get(p.shortcode, "P01") for p in raw_posts}
    for c in raw_comments:
        post_alias = post_id_to_alias.get(c.post_id, "P01")
        comments.append(
            CommentRecord(
                on_post_id=post_alias,
                text=sanitize_text(c.text),
                likes_count=c.likes_count,
            )
        )

    # Tagged posts count
    tagged_count = len(
        db.scalars(select(TaggedPost.id).where(TaggedPost.collection_id == collection_id)).all()
    )

    # Statistics
    stats_rows = db.scalars(select(Statistic).where(Statistic.collection_id == collection_id)).all()
    statistics: dict[str, Any] = {}
    for s in stats_rows:
        val = float(s.value) if s.value is not None else None
        statistics[s.metric_key] = {
            "value": val,
            "sample_size": s.sample_size,
            "period": s.period,
            "is_estimate": s.is_estimate,
            "details": s.details,
        }

    # Coverage summary
    module_rows = db.scalars(
        select(ModuleResult).where(ModuleResult.collection_id == collection_id)
    ).all()
    coverage: dict[str, str] = {mr.module_key: mr.status for mr in module_rows}

    # Previous snapshot (earlier collection for same profile)
    prev_stmt = (
        select(Collection)
        .where(
            and_(
                Collection.profile_id == profile.id,
                Collection.id != collection_id,
                Collection.status.in_([JobStatus.COMPLETED.value, JobStatus.PARTIAL.value]),
            )
        )
        .order_by(desc(Collection.created_at))
        .limit(1)
    )
    prev_coll = db.scalars(prev_stmt).first()
    previous_snapshot = None
    if prev_coll:
        prev_snap = db.scalars(
            select(ProfileSnapshot).where(ProfileSnapshot.collection_id == prev_coll.id)
        ).first()
        if prev_snap:
            days_between = 0
            if prev_coll.created_at and coll.created_at:
                days_between = max(1, (coll.created_at - prev_coll.created_at).days)
            followers_delta = (
                (snap.follower_count - prev_snap.follower_count)
                if (snap and snap.follower_count and prev_snap.follower_count)
                else 0
            )
            previous_snapshot = {
                "collection_id": prev_coll.id,
                "days_between": days_between,
                "followers_delta": followers_delta,
            }

    return ProfileDataset(
        collection_id=collection_id,
        username=profile.username,
        full_name=snap.full_name if snap else None,
        bio=sanitize_text(snap.biography) if snap else "",
        external_url=snap.external_url if snap else None,
        is_verified=snap.is_verified if snap else False,
        is_private=snap.is_private if snap else False,
        follower_count=snap.follower_count if snap else None,
        following_count=snap.following_count if snap else None,
        media_count=snap.media_count if snap else None,
        business_category=snap.business_category if snap else None,
        posts=posts,
        comments=comments,
        tagged_count=tagged_count,
        statistics=statistics,
        coverage=coverage,
        previous_snapshot=previous_snapshot,
        alias_to_shortcode=alias_map,
        shortcode_to_alias=shortcode_map,
    )
