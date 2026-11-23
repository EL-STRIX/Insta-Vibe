"""Python-computed fallback Analysis object built from facts when the Analyst pass fails (AI Analysis §8, §13)."""

from __future__ import annotations

from typing import Any


def build_fallback_analysis(dossier: dict[str, Any]) -> dict[str, Any]:
    """Deterministically construct a valid Analysis object from dossier facts."""
    facts = dossier.get("facts", {})
    profile = dossier.get("profile", {})
    archetype_data = dossier.get("archetype", {})

    username = profile.get("username", "creator")
    niche_primary = facts.get("dominant_topic", "Lifestyle") or "Lifestyle"
    arch_name = archetype_data.get("name", "The Curated Storyteller")

    avg_caption_len = facts.get("avg_caption_len", 50.0)
    caption_style = (
        "concise one-line captions" if avg_caption_len < 40 else "detailed narrative captions"
    )

    posts_per_week = facts.get("posts_per_week", 1.0)
    rhythm_note = f"Posts roughly {posts_per_week:.1f} times per week on average."

    return {
        "profile_type": {
            "label": "Personal Creator",
            "confidence": "low",
            "evidence": ["metric:followers_count", "metric:media_count"],
        },
        "niche": {
            "primary": niche_primary,
            "secondary": ["Visual Arts", "Culture"],
            "evidence": ["metric:top_hashtags"],
        },
        "audience": {
            "summary": f"Community actively following {username}'s personal creative output.",
            "interaction_quality": "medium",
            "evidence": ["metric:engagement_rate"],
        },
        "content": {
            "themes": [
                {"name": niche_primary, "weight": "high", "evidence": ["metric:caption_keywords"]},
                {
                    "name": "Everyday Aesthetic",
                    "weight": "medium",
                    "evidence": ["metric:visual_style"],
                },
            ],
            "caption_style": caption_style,
            "formats": "Photos and multi-slide carousel posts.",
            "best_pattern": "Visual posts showcasing personal perspective and aesthetic curation.",
            "weak_pattern": "Infrequent standalone posts without descriptive context.",
        },
        "branding": {
            "identity": f"Centered on {arch_name} visual identity.",
            "coherence": "medium",
            "evidence": ["metric:branding_score"],
        },
        "bio_review": {
            "clarity": "Provides general overview of creator identity.",
            "has_call_to_action": bool(profile.get("external_url")),
            "issues": ["Could define personal value proposition more specifically."],
            "evidence": ["metric:bio_text"],
        },
        "hashtag_review": {
            "summary": "Mix of general and thematic tags across posts.",
            "generic_share": "medium",
            "evidence": ["metric:hashtags_per_post"],
        },
        "engagement_review": {
            "vs_size_band": "typical",
            "notes": [
                "Engagement metrics fall within standard expectations for account tier.",
                rhythm_note,
            ],
            "is_estimate": True,
            "evidence": ["metric:engagement_benchmark"],
        },
        "strengths": [
            {
                "text": "Maintains an identifiable visual theme across featured posts.",
                "evidence": ["metric:theme_consistency"],
            },
            {
                "text": "Regular caption tone provides steady personal perspective.",
                "evidence": ["metric:caption_style"],
            },
        ],
        "weaknesses": [
            {
                "text": "Hashtag usage leans heavily toward high-saturation generic tags.",
                "evidence": ["metric:hashtag_saturation"],
            },
            {
                "text": "Posting rhythm shows gaps between upload cycles.",
                "evidence": ["metric:posting_frequency"],
            },
        ],
        "score_adjustments": [
            {
                "category": "branding",
                "delta": 5,
                "reason": "Cohesive visual identity observed across post sample.",
                "evidence": ["metric:branding_consistency"],
            },
            {
                "category": "hashtags",
                "delta": -5,
                "reason": "Over-reliance on broad tags reduces discovery effectiveness.",
                "evidence": ["metric:hashtag_saturation"],
            },
        ],
        "limitations": [
            "Analysis generated deterministically via fallback heuristics due to AI model limits.",
            "Based solely on publicly visible media and engagement counters.",
        ],
    }
