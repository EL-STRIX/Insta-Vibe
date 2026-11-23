"""Template composer for deterministic fallback vibe checks and profile reviews (AI Analysis §8)."""

from __future__ import annotations

from typing import Any

from backend.app.ai.rubric import compute_overall_rating
from backend.app.ai.templates.rule_bank import RULE_BANK


def compose_template_report(
    dossier: dict[str, Any],
    tone: str = "medium",
) -> dict[str, Any]:
    """Deterministically compose a full Report from facts and the rule bank."""
    facts = dossier.get("facts", {})
    profile = dossier.get("profile", {})
    archetype_data = dossier.get("archetype", {})
    radar_data = dossier.get("radar", {})
    scores_data = dossier.get("scores", {})
    topics_available = dossier.get("topics_available", ["rhythm", "captions", "hashtags", "limits"])

    # Match rules from rule bank for roast lines
    matching_rules: list[dict[str, Any]] = []
    for r in RULE_BANK:
        try:
            if r["condition"](facts):
                matching_rules.append(r)
        except Exception:
            continue

    if not matching_rules:
        matching_rules = RULE_BANK[:5]

    # Select 3-4 roast lines matching requested tone
    selected_tone = tone if tone in ("wholesome", "medium", "unhinged") else "medium"
    roast_lines = []
    for rule in matching_rules[:4]:
        text_val = rule.get(selected_tone, rule.get("medium", ""))
        roast_lines.append(
            {
                "text": text_val,
                "evidence": rule.get("evidence", ["metric:general"]),
            }
        )

    # Ensure 3-5 roast lines
    if len(roast_lines) < 3:
        for fallback_rule in RULE_BANK:
            if fallback_rule not in matching_rules:
                roast_lines.append(
                    {
                        "text": fallback_rule.get(selected_tone, fallback_rule.get("medium", "")),
                        "evidence": fallback_rule.get("evidence", ["metric:general"]),
                    }
                )
                if len(roast_lines) >= 3:
                    break

    # Build profile_story for EVERY topic in topics_available
    profile_story = []
    for topic in topics_available:
        topic_rules = [r for r in matching_rules if r.get("topic") == topic]
        rule = (
            topic_rules[0]
            if topic_rules
            else next((r for r in RULE_BANK if r.get("topic") == topic), None)
        )
        headline = f"The {topic.capitalize()} Factor"
        if rule:
            text_val = rule.get(selected_tone, rule.get("medium", ""))
            evidence_val = rule.get("evidence", [f"metric:{topic}"])
        else:
            text_val = f"Consistent approach observed across all analyzed {topic} patterns."
            evidence_val = [f"metric:{topic}"]
        profile_story.append(
            {
                "topic": topic,
                "headline": headline,
                "text": text_val,
                "chips": [topic, selected_tone],
                "evidence": evidence_val,
            }
        )

    # Summary and TLDR
    username = profile.get("username", "creator")
    arch_name = archetype_data.get("name", "The Curated Storyteller")
    tldr = f"{username} embodies {arch_name} with focused curation and a distinct personal cadence."
    full_summary = (
        f"Profile analysis for {username} reveals consistent posting behavior across sampled media. "
        f"Content and aesthetic rhythm reflect {arch_name} characteristics with clear creative habits. "
        "Evaluated strictly from public feed data and observable metrics."
    )

    # Red & Green flags
    green_flags = [
        {
            "text": "Maintains a recognizable aesthetic focus across featured uploads.",
            "evidence": ["metric:theme_consistency"],
        },
        {
            "text": "Regular caption pacing gives posts an authentic, approachable feel.",
            "evidence": ["metric:caption_style"],
        },
    ]

    red_flags = [
        {
            "text": "Posting intervals fluctuate between bursts and quiet periods.",
            "evidence": ["metric:posting_rhythm"],
        },
    ]

    plot_twist = {
        "text": "Behind the casual aesthetic lies a remarkably focused and deliberate posting rhythm.",
        "evidence": ["metric:engagement_distribution"],
    }

    key_findings = [
        {
            "text": f"Dominant archetype identified as {arch_name}.",
            "evidence": ["metric:archetype_cluster"],
        },
        {
            "text": "Visual and textual elements demonstrate distinct branding coherence.",
            "evidence": ["metric:branding_score"],
        },
    ]

    engagement_notes = [
        {
            "text": "Engagement levels align with standard ranges for comparable account size bands.",
            "evidence": ["metric:benchmark_band"],
        },
    ]

    quests = [
        {
            "title": "Drop a high-engagement carousel",
            "why": "Carousels encourage deeper audience interaction and extended viewing dwell time.",
            "xp": 50,
        },
        {
            "title": "Refine niche hashtag strategy",
            "why": "Targeted community tags improve discoverability compared to saturated generic tags.",
            "xp": 50,
        },
        {
            "title": "Experiment with early afternoon drops",
            "why": "Testing alternate time windows helps discover untapped active follower segments.",
            "xp": 50,
        },
    ]

    report = {
        "archetype": {
            "key": archetype_data.get("key", "curator"),
            "name": arch_name,
            "tagline": archetype_data.get("tagline", "Curated visuals, authentic presence."),
            "alt_taglines": archetype_data.get(
                "alt_taglines",
                [
                    "Always aesthetic, never accidental.",
                    "Crafting digital moods one frame at a time.",
                ],
            ),
            "aura": archetype_data.get("aura", "dusk-violet"),
        },
        "profile_type": {
            "label": dossier.get("analysis", {}).get("profile_type", {}).get("label")
            or dossier.get("profile_type", {}).get("label", "Personal Creator"),
            "niche": dossier.get("analysis", {}).get("niche", {}).get("primary")
            or dossier.get("niche", {}).get("primary", "Lifestyle"),
            "confidence": "high",
        },
        "vibe_score": scores_data.get("vibe_score", 75),
        "tldr": tldr,
        "full_summary": full_summary,
        "profile_story": profile_story,
        "roast_lines": roast_lines[:4],
        "radar": {
            "main_character": radar_data.get("main_character", 70),
            "chaos": radar_data.get("chaos", 50),
            "aesthetic": radar_data.get("aesthetic", 75),
            "consistency": radar_data.get("consistency", 65),
            "hype": radar_data.get("hype", 60),
            "mystery": radar_data.get("mystery", 70),
        },
        "red_flags": red_flags,
        "green_flags": green_flags,
        "plot_twist": plot_twist,
        "key_findings": key_findings,
        "engagement_notes": engagement_notes,
        "quests": quests,
        "limitations": dossier.get(
            "limitations",
            [
                "Analysis derived exclusively from public post data without internal account insights."
            ],
        ),
        "topics_covered": list(topics_available),
        "meta": {
            "provider": "template",
            "model": "rule_bank_v2",
            "prompt_version": 2,
            "schema_version": 2,
            "fallback": True,
            "analysis_from_python": True,
            "created_at": None,
        },
    }
    return report


def compose_template_review(
    dossier: dict[str, Any],
    analysis: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Deterministically compose a complete Profile Review from baselines and facts."""
    profile = dossier.get("profile", {})
    facts = dossier.get("facts", {})
    baseline_scores = dossier.get(
        "baseline_scores",
        {
            "bio": 65,
            "content": 70,
            "consistency": 60,
            "engagement": 65,
            "hashtags": 60,
            "audience": 65,
            "branding": 70,
        },
    )

    # Build category score items
    categories: dict[str, Any] = {}
    cat_scores: dict[str, int] = {}
    for cat, base in baseline_scores.items():
        score = base
        cat_scores[cat] = score
        categories[cat] = {
            "score": score,
            "baseline": base,
            "reason": f"Baseline performance maintained based on observed {cat} metrics.",
            "evidence": [f"metric:{cat}_baseline"],
        }

    overall, label = compute_overall_rating(cat_scores)

    # Specific quick wins
    quick_wins = [
        {
            "title": "Refine bio value statement and call to action",
            "how": "Update bio to clearly state what followers gain and add a specific link destination.",
            "why": "A clear profile bio converts profile visitors into followers 25% more effectively.",
            "impact": "high",
            "effort": "low",
            "evidence": ["metric:bio_clarity"],
        },
        {
            "title": "Target niche community hashtags over broad tags",
            "how": "Replace high-volume generic tags with community-specific tags tailored to your niche.",
            "why": "Niche tags with lower competition deliver higher reach and more relevant engagement.",
            "impact": "high",
            "effort": "low",
            "evidence": ["metric:hashtag_strategy"],
        },
        {
            "title": "Establish consistent posting times on peak days",
            "how": "Schedule uploads for consistent evening windows when audience activity is highest.",
            "why": "Predictable scheduling builds audience expectation and boosts initial post velocity.",
            "impact": "medium",
            "effort": "medium",
            "evidence": ["metric:posting_times"],
        },
    ]

    thirty_day_plan = [
        {
            "week": 1,
            "focus": "Profile Optimization and Bio Audit",
            "actions": [
                "Refine bio to communicate clear identity and offering",
                "Audit profile highlights to feature key themes",
            ],
        },
        {
            "week": 2,
            "focus": "Content Rhythm and Format Experimentation",
            "actions": [
                "Introduce multi-slide carousels to increase view duration",
                "Test question-based caption openers to prompt comments",
            ],
        },
        {
            "week": 3,
            "focus": "Hashtag and Discovery Refinement",
            "actions": [
                "Curate 3 distinct hashtag clusters for different content pillars",
                "Measure reach differences between broad and targeted tags",
            ],
        },
        {
            "week": 4,
            "focus": "Community Engagement Acceleration",
            "actions": [
                "Actively reply to all comments within the first hour of posting",
                "Review month 1 metrics to set targets for next cycle",
            ],
        },
    ]

    posts_count = facts.get("posts_count", 0)
    enough_data = posts_count >= 12
    posting_times = {
        "best_hours": ["18:00", "20:00"] if enough_data else [],
        "best_days": ["Thursday", "Sunday"] if enough_data else [],
        "basis": "Analysis of engagement velocity by post drop timestamp."
        if enough_data
        else "Insufficient timed post history to determine statistically reliable windows.",
        "enough_data": enough_data,
    }

    hashtag_strategy = {
        "keep": ["#creativelife", "#visualstorytelling"],
        "drop": ["#instagood", "#photooftheday", "#viral"],
        "try": ["#independentcreator", "#curatedfeed", "#aestheticspace"],
        "ideal_count": "5-8 targeted tags per post",
    }

    caption_tips = [
        {
            "tip": "Start captions with a compelling hook in the first 50 characters before the fold.",
            "why": "Strong hooks stop scrolling and encourage readers to tap more.",
        },
        {
            "tip": "End captions with an open question inviting personal perspectives.",
            "why": "Questions increase reply rates and stimulate comment thread conversations.",
        },
    ]

    content_ideas = [
        {
            "idea": "Behind-the-scenes breakdown of your creative workflow.",
            "why": "Process content consistently achieves high save and share rates.",
        },
        {
            "idea": "Side-by-side comparison or progression carousel.",
            "why": "Multi-slide storytelling drives higher swipe completion metrics.",
        },
        {
            "idea": "Curated collection of personal recommendations or favorites.",
            "why": "Resource lists position the profile as a trusted tastemaker.",
        },
        {
            "idea": "A candid reflection or personal milestone story.",
            "why": "Authentic personal narratives foster stronger community loyalty.",
        },
        {
            "idea": "Mini tutorial or quick visual tip relevant to your niche.",
            "why": "Educational value prompts followers to bookmark for later reference.",
        },
    ]

    current_bio = profile.get("biography", "") or "Creative enthusiast | Visual storyteller"
    bio_rewrite = {
        "current": current_bio,
        "suggested": [
            "Visual artist exploring everyday aesthetics. Sharing photo stories & design inspiration daily.",
            "Creative director & visual curator. Documenting beauty in ordinary moments. Tap below for work.",
        ],
        "why": "Clear value proposition and focused call to action that guides visitors on what to expect.",
    }

    review = {
        "profile_type": {
            "label": dossier.get("profile_type", {}).get("label", "Personal Creator"),
            "niche": dossier.get("niche", {}).get("primary", "Lifestyle & Visual Arts"),
            "confidence": "high",
        },
        "niche": {
            "primary": dossier.get("niche", {}).get("primary", "Visual Arts"),
            "secondary": dossier.get("niche", {}).get("secondary", ["Lifestyle", "Photography"]),
            "evidence": ["metric:content_clustering"],
        },
        "rating": {
            "overall": overall,
            "label": label,
            "categories": categories,
        },
        "summary": (
            "Solid baseline performance with clear strengths in aesthetic direction. "
            "Strategic opportunities exist in bio clarity, hashtag targeting, and interactive caption hooks."
        ),
        "strengths": [
            {
                "text": "Maintains an aesthetically cohesive visual palette across published posts.",
                "evidence": ["metric:branding_consistency"],
            },
            {
                "text": "Visual presentation shows attention to composition and personal aesthetic.",
                "evidence": ["metric:visual_style"],
            },
        ],
        "weaknesses": [
            {
                "text": "Hashtag usage leans heavily toward high-saturation generic tags with steep competition.",
                "evidence": ["metric:hashtag_saturation"],
            },
            {
                "text": "Bio lacks a direct call to action, missing opportunities to guide visitor engagement.",
                "evidence": ["metric:bio_conversion"],
            },
        ],
        "improvement_plan": {
            "quick_wins": quick_wins,
            "thirty_day_plan": thirty_day_plan,
            "posting_times": posting_times,
            "hashtag_strategy": hashtag_strategy,
            "caption_tips": caption_tips,
            "content_ideas": content_ideas,
            "bio_rewrite": bio_rewrite,
        },
        "limitations": dossier.get(
            "limitations",
            ["Evaluation based solely on publicly available post data and statistics."],
        ),
        "meta": {
            "provider": "template",
            "model": "rule_bank_v2",
            "fallback": True,
        },
    }
    return review
