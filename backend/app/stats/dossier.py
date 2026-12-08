"""Facts engine, dossier compilation, and budget trimming (TRD §7, AI Analysis §3, §4)."""

from __future__ import annotations

import json
import re
from collections import Counter
from datetime import UTC, datetime
from typing import Any

from backend.app.core.config import get_settings
from backend.app.db.models.content import Comment, Post
from backend.app.db.models.profile import ProfileSnapshot
from backend.app.stats.baselines import (
    calculate_baseline_category_scores,
    calculate_overall_rating,
    get_size_band,
)
from backend.app.stats.derived import (
    process_module_analytics,
    process_module_collaboration,
    process_module_external_links,
    process_module_hashtags,
    process_module_history,
    process_module_likes,
    process_module_locations,
    process_module_mentions,
)
from backend.app.stats.metrics import (
    calculate_exclamation_rate,
    calculate_first_person_rate,
    calculate_gap_metrics,
    calculate_question_rate,
    calculate_type_entropy,
    cv,
    extract_emojis,
    mean,
)
from backend.app.stats.scoring import (
    calculate_radar_axes,
    calculate_vibe_score,
    determine_archetype,
)


def compute_profile_facts(
    posts: list[Post],
    snapshot: ProfileSnapshot | None,
    comments: list[Comment] | None = None,
    previous_snapshot: ProfileSnapshot | None = None,
) -> dict[str, Any]:
    """Extract and compute all deterministic profile facts without AI (AI Analysis §3)."""
    now = datetime.now(UTC)

    # 1. Follower & following counts
    followers = snapshot.follower_count if snapshot else None
    following = snapshot.following_count if snapshot else None
    ratio = None
    if followers is not None and following is not None and following > 0:
        ratio = round(followers / following, 2)

    # 2. Post counts and format shares
    n_posts = len(posts)
    post_types = [p.post_type for p in posts]
    type_counts = Counter(post_types)
    reel_share = round(type_counts.get("reel", 0) / max(1, n_posts), 3)
    carousel_share = round(type_counts.get("carousel", 0) / max(1, n_posts), 3)
    image_share = round(type_counts.get("image", 0) / max(1, n_posts), 3)
    video_share = round(type_counts.get("video", 0) / max(1, n_posts), 3)
    type_entropy = calculate_type_entropy(post_types)

    # 3. Temporal gaps and rhythm
    posted_times = [
        (p.posted_at.replace(tzinfo=UTC) if p.posted_at.tzinfo is None else p.posted_at)
        for p in posts
        if p.posted_at
    ]
    gap_median, gap_cv = calculate_gap_metrics(posted_times)

    days_since_last_post = None
    posts_last_30d = 0
    if posted_times:
        sorted_desc = sorted(posted_times, reverse=True)
        days_since_last_post = max(0, int((now - sorted_desc[0]).total_seconds() / 86400.0))
        thirty_days_ago = now.timestamp() - (30 * 86400)
        posts_last_30d = sum(1 for t in posted_times if t.timestamp() >= thirty_days_ago)

    # Peak posting hours and weekdays
    posting_hours = [t.hour for t in posted_times]
    top_hour = Counter(posting_hours).most_common(1)[0][0] if posting_hours else None

    weekdays = [t.strftime("%A") for t in posted_times]
    top_weekday = Counter(weekdays).most_common(1)[0][0] if weekdays else None

    # 4. Captions and linguistic metrics
    captions = [p.caption for p in posts if p.caption]
    caption_lens = [len(c) for c in captions]
    avg_caption_len = round(mean(caption_lens), 1) if caption_lens else 0.0
    caption_len_cv = cv(caption_lens) if caption_lens else 0.0

    first_person_rate = calculate_first_person_rate(captions)
    exclamation_rate = calculate_exclamation_rate(captions)
    question_rate = calculate_question_rate(captions)

    # Emoji metrics
    all_emojis: list[str] = []
    for c in captions:
        all_emojis.extend(extract_emojis(c))
    emoji_per_caption = round(len(all_emojis) / max(1, len(captions)), 2)
    emoji_counts = Counter(all_emojis).most_common(5)
    top_emojis = [[em, cnt] for em, cnt in emoji_counts]
    top3_emoji_share = 0.5
    if len(all_emojis) > 0 and len(emoji_counts) >= 1:
        top3_sum = sum(cnt for _, cnt in emoji_counts[:3])
        top3_emoji_share = round(top3_sum / len(all_emojis), 3)

    # 5. Derived modules metrics
    likes_meta = process_module_likes(posts)
    mentions_meta = process_module_mentions(posts, snapshot)
    locations_meta = process_module_locations(posts)
    hashtags_meta = process_module_hashtags(posts)
    collab_meta = process_module_collaboration(posts)
    links_meta = process_module_external_links(snapshot)
    analytics_meta = process_module_analytics(posts, snapshot, comments)
    history_meta = process_module_history(snapshot, previous_snapshot)

    # 6. Bio characteristics
    bio_text = snapshot.biography if snapshot and snapshot.biography else ""
    bio_len = len(bio_text)
    bio_words = re.findall(r"\b\w+\b", bio_text.lower())
    bio_distinct_words = len(set(bio_words))

    # 7. Identify standout best & flop posts (by public counters)
    best_post_id = None
    flop_post_id = None
    if posts:
        indexed_posts = [
            (
                f"P{i:02d}",
                p,
                (p.likes_count or 0) + (p.comments_count or 0),
            )
            for i, p in enumerate(posts, start=1)
        ]
        sorted_by_eng = sorted(indexed_posts, key=lambda x: x[2], reverse=True)
        best_post_id = sorted_by_eng[0][0]
        flop_post_id = sorted_by_eng[-1][0]

    facts = {
        # Core counts
        "follower_count": followers,
        "following_count": following,
        "follower_following_ratio": ratio,
        "posts_count": snapshot.media_count if snapshot else n_posts,
        "posts_collected": n_posts,
        "low_sample": n_posts < 5,
        # Format shares
        "reel_share": reel_share,
        "carousel_share": carousel_share,
        "image_share": image_share,
        "video_share": video_share,
        "type_entropy": type_entropy,
        # Rhythm & gaps
        "posts_per_week": analytics_meta.get("posts_per_week"),
        "posts_last_30d": posts_last_30d,
        "days_since_last_post": days_since_last_post,
        "gap_median_days": gap_median,
        "gap_cv": gap_cv,
        "top_hour": top_hour,
        "top_weekday": top_weekday,
        # Engagement & Likes
        "avg_likes": likes_meta.get("avg_likes"),
        "median_likes": likes_meta.get("median_likes"),
        "min_likes": likes_meta.get("min_likes"),
        "max_likes": likes_meta.get("max_likes"),
        "missing_likes_count": likes_meta.get("missing_likes_count"),
        "is_hidden_likes": likes_meta.get("is_hidden"),
        "like_to_follower_ratio": analytics_meta.get("like_to_follower_ratio"),
        "comment_to_like_ratio": analytics_meta.get("comment_to_like_ratio"),
        "estimated_engagement_rate_mean": analytics_meta.get("estimated_engagement_rate_mean"),
        "estimated_engagement_rate_median": analytics_meta.get("estimated_engagement_rate_median"),
        # Captions & Text
        "avg_caption_len": avg_caption_len,
        "caption_len_cv": caption_len_cv,
        "first_person_rate": first_person_rate,
        "exclamation_rate": exclamation_rate,
        "question_rate": question_rate,
        # Hashtags
        "hashtags_per_post": hashtags_meta.get("hashtags_per_post"),
        "hashtag_diversity": hashtags_meta.get("hashtag_diversity"),
        "hashtag_set_consistency": hashtags_meta.get("hashtag_set_consistency"),
        "top_hashtags": hashtags_meta.get("top_hashtags", []),
        # Emojis
        "emoji_per_caption": emoji_per_caption,
        "top_emojis": top_emojis,
        "top3_emoji_share": top3_emoji_share,
        # Mentions & Locations & Collab
        "mentions_per_post": mentions_meta.get("mentions_per_post"),
        "location_share": locations_meta.get("location_share"),
        "top_locations": locations_meta.get("top_locations", []),
        "collab_share": collab_meta.get("collab_share"),
        # Bio & Links
        "bio_len": bio_len,
        "bio_distinct_words": bio_distinct_words,
        "has_link": links_meta.get("has_link"),
        "link_type": links_meta.get("link_type"),
        "link_domain": links_meta.get("domain"),
        # Standouts & History
        "best_post_id": best_post_id,
        "flop_post_id": flop_post_id,
        "followers_delta": history_meta.get("followers_delta"),
        "posts_delta": history_meta.get("posts_delta"),
    }
    return facts


def build_writer_digest(
    username: str,
    tone: str,
    posts: list[Post],
    snapshot: ProfileSnapshot | None,
    comments: list[Comment] | None = None,
    previous_snapshot: ProfileSnapshot | None = None,
) -> dict[str, Any]:
    """Build the Writer pass AI digest JSON strictly capped under AI_WRITER_CHAR_BUDGET (7,000 chars)."""
    settings = get_settings()
    budget = settings.AI_WRITER_CHAR_BUDGET

    facts = compute_profile_facts(posts, snapshot, comments, previous_snapshot)
    radar = calculate_radar_axes(facts)
    vibe_score = calculate_vibe_score(radar)
    archetype = determine_archetype(facts, radar)

    # Indexed post representations P01..Pnn
    post_entries: list[dict[str, Any]] = []
    for i, p in enumerate(posts, start=1):
        posted_at_tz = (
            p.posted_at.replace(tzinfo=UTC)
            if p.posted_at and p.posted_at.tzinfo is None
            else p.posted_at
        )
        age_days = (
            int((datetime.now(UTC) - posted_at_tz).total_seconds() / 86400.0) if posted_at_tz else 0
        )
        visual_desc = (p.media_metadata or {}).get("accessibility_caption")
        post_entries.append(
            {
                "id": f"P{i:02d}",
                "type": p.post_type,
                "age_days": age_days,
                "likes": p.likes_count,
                "comments": p.comments_count,
                "caption": (p.caption[:150] + "...")
                if p.caption and len(p.caption) > 150
                else p.caption,
                "visual_tags": visual_desc[:120] if visual_desc else None,
                "location": p.location_name,
            }
        )

    # Comments sample
    comments_sample: list[dict[str, Any]] = []
    if comments:
        # Map post_id to alias
        post_id_to_alias = {p.id: f"P{i:02d}" for i, p in enumerate(posts, start=1)}
        for c in comments[:8]:
            alias = post_id_to_alias.get(c.post_id, "P01")
            comments_sample.append({"on": alias, "text": c.text[:80], "likes": c.likes_count or 0})

    raw_extra = getattr(snapshot, "extra", None) if snapshot else None
    snap_extra = raw_extra if isinstance(raw_extra, dict) else {}
    bio_links = snap_extra.get("bio_links") or []
    limitations_list = [f"Based on {len(posts)} public posts"]
    if posts and all(p.likes_count is None for p in posts):
        limitations_list.append("Per-post like and comment counters are hidden on public grid view")

    digest: dict[str, Any] = {
        "tone": tone,
        "language_out": settings.AI_OUTPUT_LANGUAGE,
        "sample": {
            "posts": len(posts),
            "comments": len(comments_sample),
            "low_sample": len(posts) < 5,
        },
        "profile": {
            "username": username,
            "full_name": snapshot.full_name if snapshot else None,
            "bio": (snapshot.biography[:200] if snapshot and snapshot.biography else None),
            "bio_has_link": bool((snapshot and snapshot.external_url) or bio_links),
            "bio_links_count": len(bio_links),
            "bio_link_titles": [lnk.get("title") for lnk in bio_links if lnk.get("title")][:4],
            "verified": bool(snapshot and snapshot.is_verified),
            "category": snapshot.business_category if snapshot else None,
            "followers": snapshot.follower_count if snapshot else None,
            "following": snapshot.following_count if snapshot else None,
            "threads_connected": bool(snap_extra.get("threads_connected", False)),
            "has_public_story": bool(snap_extra.get("has_public_story", False)),
            "has_any_clips": bool(snap_extra.get("has_any_clips", False)),
            "pronouns": list(snap_extra.get("pronouns") or []),
        },
        "facts": facts,
        "radar": radar.to_dict(),
        "vibe_score": vibe_score,
        "archetype": {
            "key": archetype.key,
            "name": archetype.name,
            "tagline": archetype.tagline,
            "aura": "dusk-violet",
        },
        "scores": {
            "radar": radar.to_dict(),
            "vibe_score": vibe_score,
            "archetype": archetype.key,
        },
        "top_hashtags": facts.get("top_hashtags", []),
        "top_emojis": facts.get("top_emojis", []),
        "posts": post_entries,
        "best_post": facts.get("best_post_id"),
        "flop_post": facts.get("flop_post_id"),
        "comments_sample": comments_sample,
        "tagged": {"count": len(posts)},
        "locations": facts.get("top_locations", []),
        "topics_available": [
            "identity",
            "numbers",
            "content_mix",
            "themes",
            "captions",
            "hashtags",
            "emojis",
            "rhythm",
            "engagement",
        ],
        "limitations": limitations_list,
    }

    # Budget enforcement: Trim in order: comments -> shorten captions -> drop middle posts
    encoded = json.dumps(digest, ensure_ascii=False)
    if len(encoded) > budget:
        digest["comments_sample"] = []
        encoded = json.dumps(digest, ensure_ascii=False)

    if len(encoded) > budget:
        for p in digest["posts"]:
            if p.get("caption") and len(p["caption"]) > 60:
                p["caption"] = p["caption"][:60] + "..."
        encoded = json.dumps(digest, ensure_ascii=False)

    if len(encoded) > budget and len(digest["posts"]) > 10:
        # Keep best, flop, and top 8 newest
        best_id = digest.get("best_post")
        flop_id = digest.get("flop_post")
        kept = []
        for p in digest["posts"]:
            if p["id"] in (best_id, flop_id) or len(kept) < 8:
                kept.append(p)
        digest["posts"] = kept

    return digest


def build_analyst_dossier(
    username: str,
    posts: list[Post],
    snapshot: ProfileSnapshot | None,
    comments: list[Comment] | None = None,
    previous_snapshot: ProfileSnapshot | None = None,
) -> dict[str, Any]:
    """Build the Analyst pass dossier JSON strictly capped under AI_ANALYST_CHAR_BUDGET (12,000 chars)."""
    settings = get_settings()
    budget = settings.AI_ANALYST_CHAR_BUDGET

    facts = compute_profile_facts(posts, snapshot, comments, previous_snapshot)
    radar = calculate_radar_axes(facts)
    vibe_score = calculate_vibe_score(radar)
    archetype = determine_archetype(facts, radar)
    baselines = calculate_baseline_category_scores(facts, radar)
    overall_rating, overall_label = calculate_overall_rating(baselines)
    size_band = get_size_band(facts.get("follower_count"))

    raw_extra_a = getattr(snapshot, "extra", None) if snapshot else None
    snap_extra_a = raw_extra_a if isinstance(raw_extra_a, dict) else {}
    bio_links_a = snap_extra_a.get("bio_links") or []

    post_entries: list[dict[str, Any]] = []
    cap_limit = settings.AI_ANALYST_CAPTION_CHARS
    for i, p in enumerate(posts, start=1):
        cap = p.caption[:cap_limit] if p.caption else None
        visual_desc = (p.media_metadata or {}).get("accessibility_caption")
        post_entries.append(
            {
                "id": f"P{i:02d}",
                "type": p.post_type,
                "posted_at": p.posted_at.strftime("%Y-%m-%d %H:%M") if p.posted_at else None,
                "likes": p.likes_count,
                "comments": p.comments_count,
                "caption": cap,
                "visual_tags": visual_desc[:140] if visual_desc else None,
                "hashtags": p.hashtags,
                "location": p.location_name,
            }
        )

    dossier: dict[str, Any] = {
        "profile": {
            "username": username,
            "full_name": snapshot.full_name if snapshot else None,
            "bio": snapshot.biography if snapshot else None,
            "external_url": snapshot.external_url if snapshot else None,
            "bio_links_count": len(bio_links_a),
            "bio_link_titles": [lnk.get("title") for lnk in bio_links_a if lnk.get("title")][:4],
            "followers": snapshot.follower_count if snapshot else None,
            "following": snapshot.following_count if snapshot else None,
            "size_band": size_band.name,
            "threads_connected": bool(snap_extra_a.get("threads_connected", False)),
            "has_public_story": bool(snap_extra_a.get("has_public_story", False)),
            "has_any_clips": bool(snap_extra_a.get("has_any_clips", False)),
            "pronouns": list(snap_extra_a.get("pronouns") or []),
        },
        "facts": facts,
        "radar": radar.to_dict(),
        "vibe_score": vibe_score,
        "archetype": {
            "key": archetype.key,
            "name": archetype.name,
            "tagline": archetype.tagline,
            "aura": "dusk-violet",
        },
        "scores": {
            "radar": radar.to_dict(),
            "vibe_score": vibe_score,
            "archetype": archetype.key,
            "baseline_category_scores": baselines,
            "overall_rating": overall_rating,
            "rating_label": overall_label,
        },
        "posts": post_entries,
        "best_post": facts.get("best_post_id"),
        "flop_post": facts.get("flop_post_id"),
        "comments_sample": [
            {"text": c.text[:100], "likes": c.likes_count or 0} for c in (comments or [])[:12]
        ],
        "rubric_rules": {
            "max_adjustment": settings.AI_SCORE_ADJUST_MAX,
            "categories": [
                "bio",
                "content",
                "consistency",
                "engagement",
                "hashtags",
                "audience_interaction",
                "branding",
            ],
        },
    }

    # Budget trimming: comments -> shorten captions -> prune middle posts
    encoded = json.dumps(dossier, ensure_ascii=False)
    if len(encoded) > budget:
        dossier["comments_sample"] = []
        encoded = json.dumps(dossier, ensure_ascii=False)

    if len(encoded) > budget:
        for p in dossier["posts"]:
            if p.get("caption") and len(p["caption"]) > 80:
                p["caption"] = p["caption"][:80] + "..."
        encoded = json.dumps(dossier, ensure_ascii=False)

    if len(encoded) > budget and len(dossier["posts"]) > 12:
        best_id = dossier.get("best_post")
        flop_id = dossier.get("flop_post")
        kept = []
        for p in dossier["posts"]:
            if p["id"] in (best_id, flop_id) or len(kept) < 10:
                kept.append(p)
        dossier["posts"] = kept

    return dossier
