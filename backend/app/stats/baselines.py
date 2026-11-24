"""Seven baseline category scores, size bands, and overall rating calculation (AI Analysis §3.1, §10.1)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from backend.app.stats.metrics import clamp, norm, weighted_sum
from backend.app.stats.scoring import RadarScores


@dataclass
class SizeBand:
    name: str
    lo: float
    hi: float
    band_hi: int


def get_size_band(followers: int | None) -> SizeBand:
    """Determine size band based on follower count (AI Analysis §3.1)."""
    f = followers or 0
    if f < 1000:
        return SizeBand(name="nano", lo=2.0, hi=10.0, band_hi=15)
    elif f < 10000:
        return SizeBand(name="micro", lo=1.5, hi=7.0, band_hi=30)
    elif f < 100000:
        return SizeBand(name="mid", lo=1.0, hi=5.0, band_hi=80)
    else:
        return SizeBand(name="macro", lo=0.5, hi=3.5, band_hi=250)


def get_rating_label(overall_score: int) -> str:
    """Determine rating label from score per AI Analysis §10.1 rubric bands."""
    if overall_score >= 90:
        return "Exceptional"
    if overall_score >= 75:
        return "Strong"
    if overall_score >= 60:
        return "Solid"
    if overall_score >= 40:
        return "Weak"
    return "Minimal"


def calculate_baseline_category_scores(facts: dict[str, Any], radar: RadarScores) -> dict[str, int]:
    """Calculate the seven baseline category scores [0, 100] deterministically."""
    size_band = get_size_band(facts.get("follower_count"))

    # 1. Bio (weight 0.15)
    # 0.30*norm(bio_len,20,150) + 0.25*has_link*100 + 0.20*has_keywords*100 + 0.25*norm(bio_distinct_words,5,25)
    b_c1 = norm(facts.get("bio_len"), 20.0, 150.0)
    b_c2 = 100.0 if facts.get("has_link") else 0.0
    b_c3 = 100.0 if facts.get("has_keywords", True) else 0.0
    b_c4 = norm(facts.get("bio_distinct_words"), 5.0, 25.0)
    bio_score = weighted_sum([(b_c1, 0.30), (b_c2, 0.25), (b_c3, 0.20), (b_c4, 0.25)]) or 50.0

    # 2. Content (weight 0.20)
    # 0.40*norm(type_entropy,0,1) + 0.30*(100-norm(caption_len_cv,.2,1.5)) + 0.30*norm(posts_collected,3,24)
    cnt_c1 = norm(facts.get("type_entropy"), 0.0, 1.0)
    cap_norm = norm(facts.get("caption_len_cv"), 0.2, 1.5)
    cnt_c2 = (100.0 - cap_norm) if cap_norm is not None else None
    cnt_c3 = norm(facts.get("posts_collected"), 3.0, 24.0)
    content_score = weighted_sum([(cnt_c1, 0.40), (cnt_c2, 0.30), (cnt_c3, 0.30)]) or 50.0

    # 3. Consistency (weight 0.20) - Same as radar Consistency axis
    consistency_score = radar.consistency

    # 4. Engagement (weight 0.20)
    # 0.60*norm(engagement_rate_median, lo, hi) + 0.40*norm(comment_to_like,0,.1)
    eng_c1 = norm(facts.get("estimated_engagement_rate_median"), size_band.lo, size_band.hi)
    eng_c2 = norm(facts.get("comment_to_like_ratio"), 0.0, 0.1)
    engagement_score = weighted_sum([(eng_c1, 0.60), (eng_c2, 0.40)]) or 50.0

    # 5. Hashtags (weight 0.10)
    # 0.50*(100 - min(100, abs(hashtags_per_post-6)/6*100)) + 0.50*norm(hashtag_diversity,.2,.9)
    tags_per_post = facts.get("hashtags_per_post")
    if tags_per_post is not None:
        tag_penalty = min(100.0, abs(tags_per_post - 6.0) / 6.0 * 100.0)
        tag_c1 = 100.0 - tag_penalty
    else:
        tag_c1 = None
    tag_c2 = norm(facts.get("hashtag_diversity"), 0.2, 0.9)
    hashtags_score = weighted_sum([(tag_c1, 0.50), (tag_c2, 0.50)]) or 50.0

    # 6. Audience Interaction (weight 0.10)
    # 0.50*norm(comments_per_post, 0, band_hi) + 0.50*norm(unique_commenter_share,.3,.9)
    aud_c1 = norm(facts.get("comments_per_post"), 0.0, float(size_band.band_hi))
    aud_c2 = norm(facts.get("unique_commenter_share", 0.5), 0.3, 0.9)
    audience_score = weighted_sum([(aud_c1, 0.50), (aud_c2, 0.50)]) or 50.0

    # 7. Branding (weight 0.05)
    # 0.50*aesthetic + 0.50*(100-norm(caption_len_cv,.2,1.5))
    br_c1 = radar.aesthetic
    br_c2 = (100.0 - cap_norm) if cap_norm is not None else None
    branding_score = weighted_sum([(br_c1, 0.50), (br_c2, 0.50)]) or 50.0

    return {
        "bio": int(round(clamp(bio_score, 0.0, 100.0))),
        "content": int(round(clamp(content_score, 0.0, 100.0))),
        "consistency": int(round(clamp(consistency_score, 0.0, 100.0))),
        "engagement": int(round(clamp(engagement_score, 0.0, 100.0))),
        "hashtags": int(round(clamp(hashtags_score, 0.0, 100.0))),
        "audience_interaction": int(round(clamp(audience_score, 0.0, 100.0))),
        "branding": int(round(clamp(branding_score, 0.0, 100.0))),
    }


def calculate_overall_rating(
    category_scores: dict[str, float | None],
) -> tuple[int, str]:
    """Calculate the overall rating [1, 100] and label using weighted category scores.

    Weights: Bio (0.15), Content (0.20), Consistency (0.20), Engagement (0.20),
             Hashtags (0.10), Audience interaction (0.10), Branding (0.05).
    """
    weights = [
        (category_scores.get("bio"), 0.15),
        (category_scores.get("content"), 0.20),
        (category_scores.get("consistency"), 0.20),
        (category_scores.get("engagement"), 0.20),
        (category_scores.get("hashtags"), 0.10),
        (category_scores.get("audience_interaction"), 0.10),
        (category_scores.get("branding"), 0.05),
    ]

    total = weighted_sum(weights) or 50.0
    overall = int(round(clamp(total, 1.0, 100.0)))
    label = get_rating_label(overall)
    return overall, label
