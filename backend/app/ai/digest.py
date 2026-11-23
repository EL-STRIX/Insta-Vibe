"""Digest and Dossier builder formatting prompt inputs and character budgets (AI Analysis §4)."""

from __future__ import annotations

import json
from types import SimpleNamespace
from typing import Any

from backend.app.ai.loader import ProfileDataset
from backend.app.core.config import Settings, get_settings
from backend.app.core.constants import Depth, Tone
from backend.app.stats.baselines import calculate_baseline_category_scores, get_size_band
from backend.app.stats.dossier import (
    build_analyst_dossier as build_stats_analyst_dossier,
)
from backend.app.stats.dossier import (
    build_writer_digest as build_stats_writer_digest,
)
from backend.app.stats.scoring import calculate_radar_axes


def _adapt_dataset(dataset: ProfileDataset):
    snapshot = SimpleNamespace(
        follower_count=dataset.follower_count,
        following_count=dataset.following_count,
        media_count=dataset.media_count,
        full_name=dataset.full_name,
        biography=dataset.bio,
        external_url=dataset.external_url,
        is_verified=getattr(dataset, "is_verified", False),
        business_category=getattr(dataset, "business_category", None),
    )
    posts = [
        SimpleNamespace(
            id=idx + 1,
            shortcode=p.shortcode,
            post_type=p.post_type,
            posted_at=p.posted_at,
            likes_count=p.likes_count,
            comments_count=p.comments_count,
            views_count=getattr(p, "views_count", None),
            video_duration=getattr(p, "video_duration", None),
            caption=p.caption,
            location_name=p.location_name,
            hashtags=p.hashtags,
            mentions=p.mentions,
            tagged_users=p.tagged_users,
            is_sponsored=getattr(p, "is_sponsored", False),
            is_pinned=getattr(p, "is_pinned", False),
            accessibility_caption=getattr(p, "accessibility_caption", None),
            media_metadata={},
        )
        for idx, p in enumerate(dataset.posts)
    ]
    comments = [
        SimpleNamespace(
            id=idx + 1,
            post_id=1,
            text=c.text,
            likes_count=c.likes_count,
            sentiment=None,
        )
        for idx, c in enumerate(dataset.comments)
    ]
    return snapshot, posts, comments


def build_analyst_digest(
    dataset: ProfileDataset,
    depth: Depth = Depth.QUICK,
    settings: Settings | None = None,
) -> dict[str, Any]:
    """Build the Analyst Pass 1 dossier JSON payload within character budget."""
    snapshot, posts, comments = _adapt_dataset(dataset)
    dossier = build_stats_analyst_dossier(
        username=dataset.username,
        posts=posts,
        snapshot=snapshot,
        comments=comments,
    )
    return dossier


def build_writer_digest(
    analysis: dict[str, Any],
    dataset: ProfileDataset,
    tone: Tone = Tone.MEDIUM,
    settings: Settings | None = None,
) -> dict[str, Any]:
    """Build the Writer Pass 2 dossier JSON payload within character budget."""
    snapshot, posts, comments = _adapt_dataset(dataset)
    dossier = build_stats_writer_digest(
        username=dataset.username,
        tone=tone.value if hasattr(tone, "value") else str(tone),
        posts=posts,
        snapshot=snapshot,
        comments=comments,
    )
    dossier["analysis"] = analysis
    return dossier
    return dossier


def build_review_digest(
    analysis: dict[str, Any],
    dataset: ProfileDataset,
    settings: Settings | None = None,
) -> dict[str, Any]:
    """Build the Profile Review prompt input payload within character budget."""
    cfg = settings or get_settings()

    facts_dict = {k: v.get("value") for k, v in dataset.statistics.items()}
    follower_cnt = dataset.follower_count or 0
    size_band = get_size_band(follower_cnt)
    radar = calculate_radar_axes(facts_dict)
    baseline_scores = calculate_baseline_category_scores(facts_dict, radar)

    # Top hashtags from posts
    all_hashtags = []
    for p in dataset.posts:
        all_hashtags.extend(p.hashtags)

    posting_hours = [p.posted_at.hour for p in dataset.posts if p.posted_at]
    has_enough_timed_posts = len(posting_hours) >= 12

    payload = {
        "profile": {
            "username": dataset.username,
            "full_name": dataset.full_name,
            "bio": dataset.bio,
            "followers": dataset.follower_count,
            "following": dataset.following_count,
            "verified": dataset.is_verified,
            "category": dataset.business_category,
        },
        "size_band": {
            "name": size_band.name,
            "metrics": {"lo": size_band.lo, "hi": size_band.hi, "band_hi": size_band.band_hi},
        },
        "analysis": analysis,
        "facts": facts_dict,
        "baseline_scores": baseline_scores,
        "hashtags": list(set(all_hashtags))[:20],
        "posts_count": len(dataset.posts),
        "has_enough_timed_posts": has_enough_timed_posts,
    }
    raw = json.dumps(payload)
    if len(raw) > cfg.AI_REVIEW_CHAR_BUDGET:
        # Trim hashtags list if over budget
        payload["hashtags"] = payload["hashtags"][:10]

    return payload
