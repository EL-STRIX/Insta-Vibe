"""Tests for Phase 5: Statistics, Scoring, Radar Axes, Archetypes, Baselines, and Dossier (AI Analysis §3, TRD §8)."""

from __future__ import annotations

import json

import pytest

from backend.app.core.config import get_settings
from backend.app.db.models.content import Comment, Post
from backend.app.db.models.profile import ProfileSnapshot
from backend.app.stats import (
    ARCHETYPE_REGISTRY,
    RadarScores,
    build_analyst_dossier,
    build_writer_digest,
    calculate_baseline_category_scores,
    calculate_overall_rating,
    calculate_radar_axes,
    calculate_vibe_score,
    compute_profile_facts,
    cv,
    determine_archetype,
    get_size_band,
    mean,
    median,
    norm,
    stdev,
    weighted_sum,
)
from backend.tests.mock_provider import TestMockProvider as DemoProvider


# =========================================================================
# 1. Pure Statistical Functions & Normalizers (Gate Item 1)
# =========================================================================
def test_pure_metrics_and_normalizers():
    """Verify mean, median, stdev, cv, norm, and weighted_sum handles missing data safely."""
    # Mean and median
    nums = [10, 20, 30, 40, 50]
    assert mean(nums) == 30.0
    assert median(nums) == 30.0

    even_nums = [10, 20, 30, 40]
    assert median(even_nums) == 25.0

    # Empty inputs return None, never raise
    assert mean([]) is None
    assert median([]) is None
    assert stdev([]) == 0.0

    # Coefficient of variation (CV)
    assert cv([10, 10, 10]) == 0.0
    assert cv([10, 20, 30]) > 0.0

    # Normalizer clamp [0, 100]
    assert norm(50, 0, 100) == 50.0
    assert norm(150, 0, 100) == 100.0
    assert norm(-50, 0, 100) == 0.0
    assert norm(None, 0, 100) is None

    # Weighted sum with dynamic NULL re-weighting
    # Two valid components: 80 (weight 0.5) and 60 (weight 0.5) -> 70.0
    assert weighted_sum([(80.0, 0.5), (60.0, 0.5)]) == 70.0

    # One component is None: other gets re-scaled to 100%
    assert weighted_sum([(80.0, 0.5), (None, 0.5)]) == 80.0

    # All None returns None
    assert weighted_sum([(None, 0.5), (None, 0.5)]) is None


# =========================================================================
# 2. Six Radar Axes and Vibe Score in [0, 100] (Gate Item 2)
# =========================================================================
@pytest.mark.parametrize(
    "username",
    ["luna_frames", "pixel_craft", "cozy_corner", "cringe_king", "tiny_sample", "emoji_heavy"],
)
def test_six_radar_axes_and_vibe_score_bounded(username: str):
    """Radar axes and vibe score produce numbers strictly within [0, 100] across all fixtures."""
    provider = DemoProvider()
    profile_data = provider.get_profile(username)
    raw_posts = provider.fetch_posts(username, limit=24)

    # Convert to mock Post and ProfileSnapshot objects
    posts = [
        Post(
            collection_id=1,
            shortcode=p.shortcode,
            post_type=p.post_type,
            caption=p.caption,
            posted_at=p.posted_at,
            likes_count=p.likes_count,
            comments_count=p.comments_count,
            views_count=p.views_count,
            location_name=p.location_name,
            hashtags=p.hashtags,
            mentions=p.mentions,
            media_metadata={"media_urls": p.media_urls, **p.extra_metadata},
        )
        for p in raw_posts
    ]
    snapshot = ProfileSnapshot(
        collection_id=1,
        full_name=profile_data.full_name,
        biography=profile_data.bio,
        external_url=profile_data.external_url,
        follower_count=profile_data.follower_count,
        following_count=profile_data.following_count,
        media_count=profile_data.media_count,
    )

    facts = compute_profile_facts(posts, snapshot)
    radar = calculate_radar_axes(facts)
    vibe_score = calculate_vibe_score(radar)

    for axis_name, axis_val in radar.to_dict().items():
        assert 0.0 <= axis_val <= 100.0, f"Axis {axis_name} out of bounds: {axis_val}"

    assert 0 <= vibe_score <= 100, f"Vibe score out of bounds: {vibe_score}"


# =========================================================================
# 3. Archetype Decision Tree: 12 Archetypes Deterministic (Gate Item 3)
# =========================================================================
def test_12_archetypes_coverage_and_determinism():
    """Every rule in the 12-item archetype decision tree triggers its respective archetype."""
    # 1. Main Character
    r1 = RadarScores(75.0, 40.0, 50.0, 50.0, 50.0, 50.0)
    assert determine_archetype({}, r1).key == "the_main_character"

    # 2. Chaos Gremlin
    r2 = RadarScores(50.0, 75.0, 50.0, 50.0, 50.0, 50.0)
    assert determine_archetype({}, r2).key == "the_chaos_gremlin"

    # 3. Hashtag Hoarder
    r_mid = RadarScores(50.0, 50.0, 50.0, 50.0, 50.0, 50.0)
    assert determine_archetype({"hashtags_per_post": 12.0}, r_mid).key == "the_hashtag_hoarder"

    # 4. Caption Novelist
    assert determine_archetype({"avg_caption_len": 220.0}, r_mid).key == "the_caption_novelist"

    # 5. One-Emoji Philosopher
    assert (
        determine_archetype(
            {"avg_caption_len": 10.0, "emoji_per_caption": 1.0, "posts_count": 10},
            r_mid,
        ).key
        == "the_one_emoji_philosopher"
    )

    # 6. Reel Addict
    assert determine_archetype({"reel_share": 0.75}, r_mid).key == "the_reel_addict"

    # 7. Photo Dump Poet
    assert determine_archetype({"carousel_share": 0.60}, r_mid).key == "the_photo_dump_poet"

    # 8. Aesthetic Overthinker
    r_aes = RadarScores(50.0, 50.0, 75.0, 50.0, 50.0, 50.0)
    assert determine_archetype({}, r_aes).key == "the_aesthetic_overthinker"

    # 9. Consistency Machine
    r_con = RadarScores(50.0, 50.0, 50.0, 80.0, 50.0, 50.0)
    assert determine_archetype({}, r_con).key == "the_consistency_machine"

    # 10. Lurker With Receipts
    assert (
        determine_archetype(
            {"posts_per_week": 0.2, "posts_count": 5, "avg_caption_len": 50.0}, r_mid
        ).key
        == "the_lurker_with_receipts"
    )

    # 11. Mystery Box
    r_mys = RadarScores(50.0, 50.0, 50.0, 50.0, 50.0, 75.0)
    assert determine_archetype({}, r_mys).key == "the_mystery_box"

    # 12. Wholesome Menace (default)
    assert determine_archetype({}, r_mid).key == "the_wholesome_menace"

    # All 12 archetypes exist in registry with name and description
    assert len(ARCHETYPE_REGISTRY) == 12


# =========================================================================
# 4. Seven Baseline Category Scores, Size Bands & Overall Rating (Gate Item 4)
# =========================================================================
def test_baselines_size_bands_and_overall_rating():
    """Seven baseline scores compute cleanly; size bands and labels match formulas."""
    radar = RadarScores(60.0, 40.0, 75.0, 70.0, 65.0, 50.0)

    # Nano band (< 1k)
    assert get_size_band(450).name == "nano"
    # Micro band (1k - 10k)
    assert get_size_band(5000).name == "micro"
    # Mid band (10k - 100k)
    assert get_size_band(25000).name == "mid"
    # Macro band (> 100k)
    assert get_size_band(250000).name == "macro"

    facts = {
        "follower_count": 14200,
        "bio_len": 80,
        "bio_distinct_words": 15,
        "has_link": True,
        "type_entropy": 0.8,
        "caption_len_cv": 0.4,
        "posts_collected": 24,
        "estimated_engagement_rate_median": 4.5,
        "comment_to_like_ratio": 0.05,
        "hashtags_per_post": 5.0,
        "hashtag_diversity": 0.6,
        "comments_per_post": 12.0,
        "unique_commenter_share": 0.7,
    }

    baselines = calculate_baseline_category_scores(facts, radar)
    expected_categories = {
        "bio",
        "content",
        "consistency",
        "engagement",
        "hashtags",
        "audience_interaction",
        "branding",
    }
    assert set(baselines.keys()) == expected_categories

    for cat, score in baselines.items():
        assert 0.0 <= score <= 100.0, f"Category {cat} out of bounds: {score}"

    # Overall rating computation
    overall, label = calculate_overall_rating(baselines)
    assert 1 <= overall <= 100
    assert label in ("Exceptional", "Strong", "Solid", "Weak", "Minimal")

    # NULL re-weighting leaves no NaN or None
    incomplete_baselines = {
        "bio": 80.0,
        "content": None,
        "consistency": 70.0,
        "engagement": None,
        "hashtags": 65.0,
        "audience_interaction": None,
        "branding": 75.0,
    }
    reweighted_score, reweighted_label = calculate_overall_rating(incomplete_baselines)
    assert isinstance(reweighted_score, int)
    assert 1 <= reweighted_score <= 100
    assert reweighted_label in ("Exceptional", "Strong", "Solid", "Weak", "Minimal")


# =========================================================================
# 5. Character Budget Trimming & Facts Preservation (Gate Item 5)
# =========================================================================
def test_dossier_and_digest_character_budgets():
    """Dossier and digest JSON strictly stay within character budgets while preserving facts."""
    settings = get_settings()
    provider = DemoProvider()
    profile_data = provider.get_profile("luna_frames")
    raw_posts = provider.fetch_posts("luna_frames", limit=24)

    posts = [
        Post(
            id=i,
            collection_id=1,
            shortcode=p.shortcode,
            post_type=p.post_type,
            caption=p.caption * 3,  # Intentionally long to test trimming
            posted_at=p.posted_at,
            likes_count=p.likes_count,
            comments_count=p.comments_count,
            location_name=p.location_name,
            hashtags=p.hashtags,
        )
        for i, p in enumerate(raw_posts, start=1)
    ]
    comments = [
        Comment(
            id=i,
            collection_id=1,
            post_id=1,
            external_id=f"c_{i}",
            text="Very long comment text " * 10,
            likes_count=5,
        )
        for i in range(1, 20)
    ]
    snapshot = ProfileSnapshot(
        collection_id=1,
        full_name=profile_data.full_name,
        biography=profile_data.bio,
        external_url=profile_data.external_url,
        follower_count=profile_data.follower_count,
        following_count=profile_data.following_count,
        media_count=profile_data.media_count,
    )

    # 1. Writer digest <= AI_WRITER_CHAR_BUDGET (7,000 chars)
    writer_digest = build_writer_digest(
        "luna_frames",
        tone="medium",
        posts=posts,
        snapshot=snapshot,
        comments=comments,
    )
    writer_json = json.dumps(writer_digest, ensure_ascii=False)
    assert len(writer_json) <= settings.AI_WRITER_CHAR_BUDGET
    # Core facts are never dropped
    assert "follower_count" in writer_digest["facts"]
    assert "posts_per_week" in writer_digest["facts"]

    # 2. Analyst dossier <= AI_ANALYST_CHAR_BUDGET (12,000 chars)
    analyst_dossier = build_analyst_dossier(
        "luna_frames",
        posts=posts,
        snapshot=snapshot,
        comments=comments,
    )
    analyst_json = json.dumps(analyst_dossier, ensure_ascii=False)
    assert len(analyst_json) <= settings.AI_ANALYST_CHAR_BUDGET
    assert "baseline_category_scores" in analyst_dossier["scores"]
    assert "overall_rating" in analyst_dossier["scores"]


# =========================================================================
# 6. Determinism Test (Gate Item 6)
# =========================================================================
def test_pure_determinism_identical_runs():
    """Identical input facts produce bit-for-bit identical radar, vibe score, archetype, and overall rating."""
    provider = DemoProvider()
    profile_data = provider.get_profile("pixel_craft")
    raw_posts = provider.fetch_posts("pixel_craft", limit=24)

    def run_calculation():
        posts = [
            Post(
                collection_id=1,
                shortcode=p.shortcode,
                post_type=p.post_type,
                caption=p.caption,
                posted_at=p.posted_at,
                likes_count=p.likes_count,
                comments_count=p.comments_count,
                location_name=p.location_name,
                hashtags=p.hashtags,
            )
            for p in raw_posts
        ]
        snapshot = ProfileSnapshot(
            collection_id=1,
            full_name=profile_data.full_name,
            biography=profile_data.bio,
            external_url=profile_data.external_url,
            follower_count=profile_data.follower_count,
            following_count=profile_data.following_count,
            media_count=profile_data.media_count,
        )
        facts = compute_profile_facts(posts, snapshot)
        radar = calculate_radar_axes(facts)
        vibe = calculate_vibe_score(radar)
        archetype = determine_archetype(facts, radar)
        baselines = calculate_baseline_category_scores(facts, radar)
        overall, label = calculate_overall_rating(baselines)
        return facts, radar.to_dict(), vibe, archetype.key, baselines, overall, label

    run1 = run_calculation()
    run2 = run_calculation()

    assert run1 == run2, "Scoring calculation must be 100% deterministic"
