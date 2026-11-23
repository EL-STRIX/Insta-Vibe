"""Derived module processors executed over stored collection records (PRD §8, Architecture §6)."""

from __future__ import annotations

import re
from datetime import UTC
from typing import Any
from urllib.parse import urlparse

from backend.app.db.models.content import Comment, Post
from backend.app.db.models.profile import ProfileSnapshot
from backend.app.stats.metrics import (
    calculate_hashtag_metrics,
    mean,
    median,
)

MENTION_PATTERN = re.compile(r"@([A-Za-z0-9_.]+)")


def process_module_likes(posts: list[Post]) -> dict[str, Any]:
    """Module 07: Likes analytics (Database §5, PRD §8)."""
    likes = [p.likes_count for p in posts if p.likes_count is not None]
    missing_count = sum(1 for p in posts if p.likes_count is None)

    return {
        "sample_size": len(posts),
        "available_likes_count": len(likes),
        "missing_likes_count": missing_count,
        "avg_likes": round(mean(likes), 1) if likes else None,
        "median_likes": round(median(likes), 1) if likes else None,
        "min_likes": min(likes) if likes else None,
        "max_likes": max(likes) if likes else None,
        "is_hidden": missing_count == len(posts) and len(posts) > 0,
    }


def process_module_mentions(
    posts: list[Post], snapshot: ProfileSnapshot | None = None
) -> dict[str, Any]:
    """Module 11: Mentions analysis from captions and bio."""
    mentions: list[str] = []

    if snapshot and snapshot.biography:
        mentions.extend([m.lower() for m in MENTION_PATTERN.findall(snapshot.biography)])

    for post in posts:
        if post.caption:
            mentions.extend([m.lower() for m in MENTION_PATTERN.findall(post.caption)])
        if post.mentions:
            mentions.extend([m.lower().lstrip("@") for m in post.mentions])

    total_mentions = len(mentions)
    n_posts = max(1, len(posts))
    mentions_per_post = round(total_mentions / n_posts, 2)

    return {
        "total_mentions": total_mentions,
        "unique_mentions": len(set(mentions)),
        "mentions_per_post": mentions_per_post,
    }


def process_module_locations(posts: list[Post]) -> dict[str, Any]:
    """Module 14: Geotags and location distribution."""
    locations = [p.location_name for p in posts if p.location_name]
    n_posts = max(1, len(posts))
    location_share = round(len(locations) / n_posts, 3)

    return {
        "tagged_posts_count": len(locations),
        "total_posts": len(posts),
        "location_share": location_share,
        "unique_locations_count": len(set(locations)),
        "top_locations": list(set(locations))[:5],
    }


def process_module_hashtags(posts: list[Post]) -> dict[str, Any]:
    """Module 15: Hashtag statistics."""
    hashtags_by_post = [p.hashtags or [] for p in posts]
    return calculate_hashtag_metrics(hashtags_by_post)


def process_module_collaboration(posts: list[Post]) -> dict[str, Any]:
    """Module 17: Detected sponsor/co-author collaborations."""
    collab_count = 0
    for p in posts:
        if p.is_sponsored:
            collab_count += 1
        elif p.media_metadata and p.media_metadata.get("tagged_users"):
            collab_count += 1

    return {
        "collab_posts_count": collab_count,
        "collab_share": round(collab_count / max(1, len(posts)), 3),
    }


def process_module_external_links(snapshot: ProfileSnapshot | None) -> dict[str, Any]:
    """Module 20: Bio external links categorization."""
    if not snapshot or not snapshot.external_url:
        return {
            "has_link": False,
            "url": None,
            "link_type": None,
            "domain": None,
        }

    url = snapshot.external_url.strip()
    domain = ""
    try:
        parsed = urlparse(url if "://" in url else f"https://{url}")
        domain = parsed.netloc.lower()
    except Exception:
        domain = "unknown"

    link_type = "website"
    if any(k in domain for k in ("linktr.ee", "bio.link", "beacons.ai", "campsite.bio")):
        link_type = "bio_link"
    elif any(k in domain for k in ("youtube.com", "youtu.be", "tiktok.com", "twitch.tv")):
        link_type = "social"
    elif any(k in domain for k in ("shopify.com", "etsy.com", "gumroad.com")):
        link_type = "store"

    return {
        "has_link": True,
        "url": url,
        "link_type": link_type,
        "domain": domain,
    }


def process_module_analytics(
    posts: list[Post],
    snapshot: ProfileSnapshot | None,
    comments: list[Comment] | None = None,
) -> dict[str, Any]:
    """Module 21: Derived public engagement and rhythm analytics."""
    followers = snapshot.follower_count if snapshot else None

    # Posts per week
    posts_per_week = 0.0
    if len(posts) >= 2:
        sorted_times = sorted(
            [
                (p.posted_at.replace(tzinfo=UTC) if p.posted_at.tzinfo is None else p.posted_at)
                for p in posts
                if p.posted_at
            ]
        )
        if len(sorted_times) >= 2:
            span_days = max(1.0, (sorted_times[-1] - sorted_times[0]).total_seconds() / 86400.0)
            posts_per_week = round(len(posts) / (span_days / 7.0), 2)
    elif len(posts) == 1:
        posts_per_week = 1.0

    # Engagement rate estimate
    engagement_rates: list[float] = []
    like_to_followers: list[float] = []
    comment_to_likes: list[float] = []

    for p in posts:
        likes = p.likes_count
        comms = p.comments_count or 0
        if likes is not None and followers and followers > 0:
            rate = ((likes + comms) / followers) * 100.0
            engagement_rates.append(rate)
            like_to_followers.append(likes / followers)
            if likes > 0:
                comment_to_likes.append(comms / likes)

    avg_eng = round(mean(engagement_rates), 2) if engagement_rates else None
    med_eng = round(median(engagement_rates), 2) if engagement_rates else None

    return {
        "posts_per_week": posts_per_week,
        "estimated_engagement_rate_mean": avg_eng,
        "estimated_engagement_rate_median": med_eng,
        "like_to_follower_ratio": round(mean(like_to_followers), 4) if like_to_followers else None,
        "comment_to_like_ratio": round(mean(comment_to_likes), 4) if comment_to_likes else None,
        "is_estimate": True,
    }


def process_module_history(
    current_snapshot: ProfileSnapshot | None,
    previous_snapshot: ProfileSnapshot | None = None,
) -> dict[str, Any]:
    """Module 22: Historical deltas between profile snapshots."""
    if not current_snapshot or not previous_snapshot:
        return {
            "has_previous_snapshot": False,
            "followers_delta": 0,
            "posts_delta": 0,
            "days_between": None,
        }

    f_curr = current_snapshot.follower_count or 0
    f_prev = previous_snapshot.follower_count or 0
    p_curr = current_snapshot.media_count or 0
    p_prev = previous_snapshot.media_count or 0

    return {
        "has_previous_snapshot": True,
        "followers_delta": f_curr - f_prev,
        "posts_delta": p_curr - p_prev,
        "days_between": 30,  # approximate or derived from snapshot timestamps
    }
