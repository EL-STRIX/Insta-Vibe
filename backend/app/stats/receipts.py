"""Deterministic selector for standout 'Receipts' posts shown in the Dossier."""

from __future__ import annotations

from typing import Any
from urllib.parse import quote

from backend.app.db.models.content import Post


def _truncate_caption(text: str | None, max_len: int = 90) -> str:
    if not text:
        return "No caption"
    clean = " ".join(text.split())
    if len(clean) <= max_len:
        return clean
    return clean[: max_len - 1].rstrip() + "…"


def _engagement_score(post: Post) -> int:
    likes = post.likes_count or 0
    comments = post.comments_count or 0
    views = post.views_count or 0
    if likes > 0 or comments > 0:
        return likes + (comments * 3)
    return views


def _serialize_receipt(post: Post, badge: str) -> dict[str, Any]:
    thumb = (
        f"/api/v1/media/proxy?u={quote(post.thumbnail_source_url, safe='')}"
        if post.thumbnail_source_url
        else None
    )
    return {
        "shortcode": post.shortcode,
        "badge": badge,
        "post_type": post.post_type,
        "caption_preview": _truncate_caption(post.caption),
        "posted_at": post.posted_at.isoformat() if post.posted_at else None,
        "thumbnail_url": thumb,
        "permalink": post.permalink,
        "likes_hidden": post.likes_count is None,
    }


def select_receipt_posts(posts: list[Post], limit: int = 4) -> list[dict[str, Any]]:
    """Pick up to `limit` unique standout posts with Gen-Z receipt badges."""
    if not posts or limit <= 0:
        return []

    picked: list[tuple[Post, str]] = []
    seen: set[str] = set()

    def _add(candidate: Post | None, badge: str) -> None:
        if candidate is None or candidate.shortcode in seen or len(picked) >= limit:
            return
        seen.add(candidate.shortcode)
        picked.append((candidate, badge))

    # 1. Top Hype Drop (highest visible engagement / views)
    engaged = [p for p in posts if _engagement_score(p) > 0]
    if engaged:
        top_post = max(engaged, key=_engagement_score)
        _add(top_post, "Top Hype Drop")

    # 2. Hidden-Likes Mystery
    hidden = [p for p in posts if p.likes_count is None]
    if hidden:
        _add(hidden[0], "Hidden-Likes Mystery")

    # 3. Caption Story (richest caption)
    captioned = [p for p in posts if p.caption and len(p.caption.strip()) >= 15]
    if captioned:
        richest = max(captioned, key=lambda p: len((p.caption or "").strip()))
        _add(richest, "Caption Story")

    # 4. Latest Drop (most recent by posted_at)
    dated = sorted(
        posts,
        key=lambda p: (p.posted_at is not None, p.posted_at),
        reverse=True,
    )
    if dated:
        _add(dated[0], "Latest Drop")

    # Backfill remaining slots up to `limit`
    for post in dated:
        if len(picked) >= limit:
            break
        _add(post, "Grid Receipt")

    return [_serialize_receipt(post, badge) for post, badge in picked]
