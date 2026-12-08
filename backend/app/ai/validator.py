"""Comprehensive validator implementing all 10 checks in AI Analysis Specification §7."""

from __future__ import annotations

import re
from typing import Any

from backend.app.ai.numbers import gather_known_numeric_facts, verify_text_numbers
from backend.app.ai.rubric import compute_overall_rating
from backend.app.ai.safety import contains_prompt_injection, contains_sensitive_traits
from backend.app.ai.schema import Analysis, Report, Review

# Banned generic phrases that must NOT appear without factual grounding (AI Analysis §7 rule 6)
BANNED_GENERIC_PHRASES = [
    "post consistently",
    "engage with your audience",
    "use trending audio",
    "create quality content",
    "post more often",
    "interact more with followers",
]

# Slang keywords counted for voice limits (max 3 slang terms per line)
SLANG_WORDS = {
    "lowkey",
    "highkey",
    "no cap",
    "rent free",
    "main character",
    "it's giving",
    "ate",
    "era",
    "delulu",
    "ick",
    "aura",
    "npc",
    "touch grass",
    "mid",
    "slay",
    "bestie",
}

# Emoji pattern for voice limits (max 2 emoji per line)
EMOJI_PATTERN = re.compile(
    r"[\U00010000-\U0010ffff]|[\u2600-\u27bf]|[\u2300-\u23ff]", flags=re.UNICODE
)


def count_emojis(text: str) -> int:
    return len(EMOJI_PATTERN.findall(text))


def count_slang(text: str) -> int:
    text_lower = text.lower()
    count = 0
    for term in SLANG_WORDS:
        if term in text_lower:
            count += 1
    return count


def check_specificity(text: str) -> bool:
    """Return False if text uses a banned generic phrase without tying it to a number or post."""
    text_lower = text.lower()
    for phrase in BANNED_GENERIC_PHRASES:
        if phrase in text_lower:
            # Check if tied to a specific fact, number, or post alias in same line
            if not re.search(r"\b(?:\d+|P\d{2}|#|PM|AM|%\b)", text):
                return False
    return True


# =============================================================================
# 1. Validate Pass 1: Analysis Object
# =============================================================================
def validate_analysis(
    data: dict[str, Any],
    dossier: dict[str, Any],
) -> tuple[bool, list[str]]:
    """Validate Pass 1 Analysis object against schema, rubric limits, and evidence."""
    errors: list[str] = []

    # 1. Pydantic schema validation
    try:
        Analysis.model_validate(data)
    except Exception as e:
        errors.append(f"Schema validation error: {e}")
        return False, errors

    # 2. Rubric limits: category adjustments |delta| <= 15
    adjustments = data.get("score_adjustments", [])
    for adj in adjustments:
        delta = adj.get("delta", 0)
        cat = adj.get("category", "")
        if abs(delta) > 15:
            errors.append(f"Score adjustment for '{cat}' of {delta} exceeds limit of ±15.")
        if not adj.get("reason"):
            errors.append(f"Score adjustment for '{cat}' is missing a reason.")
        if not adj.get("evidence"):
            errors.append(f"Score adjustment for '{cat}' is missing evidence.")

    # 3. Specificity
    for st in data.get("strengths", []):
        t = st.get("text", "")
        if not check_specificity(t):
            errors.append(f"Strength text is too generic: '{t}'")
    for wk in data.get("weaknesses", []):
        t = wk.get("text", "")
        if not check_specificity(t):
            errors.append(f"Weakness text is too generic: '{t}'")

    # 4. Safety & Injections
    raw_str = str(data)
    if contains_sensitive_traits(raw_str):
        errors.append(
            "Analysis contains prohibited sensitive trait or protected category mentions."
        )
    if contains_prompt_injection(raw_str):
        errors.append("Analysis contains prompt injection artifacts.")

    return len(errors) == 0, errors


# =============================================================================
# 2. Validate Pass 2: Report Object
# =============================================================================
def validate_report(
    data: dict[str, Any],
    dossier: dict[str, Any],
    analysis: dict[str, Any] | None = None,
) -> tuple[bool, list[str]]:
    """Validate Pass 2 Report object against schema, numbers, coverage, and voice rules."""
    import copy

    errors: list[str] = []

    # 1. Check required narrative sections BEFORE Report.model_validate (which normalizes/pads missing lists)
    roast_lines = data.get("roast_lines") or []
    if not isinstance(roast_lines, list) or not (3 <= len(roast_lines) <= 5):
        errors.append(
            f"Roast lines count must be 3–5, got {len(roast_lines) if isinstance(roast_lines, list) else 0}."
        )

    red_flags = data.get("red_flags") or []
    green_flags = data.get("green_flags") or []
    if not isinstance(red_flags, list) or not (1 <= len(red_flags) <= 5):
        errors.append(
            f"Red flags count should be 1–5, got {len(red_flags) if isinstance(red_flags, list) else 0}."
        )
    if not isinstance(green_flags, list) or not (1 <= len(green_flags) <= 5):
        errors.append(
            f"Green flags count should be 1–5, got {len(green_flags) if isinstance(green_flags, list) else 0}."
        )

    quests = data.get("quests") or []
    if not isinstance(quests, list) or len(quests) != 3:
        errors.append(
            f"Quests count must be exactly 3, got {len(quests) if isinstance(quests, list) else 0}."
        )

    plot_twist = data.get("plot_twist")
    if not plot_twist or (isinstance(plot_twist, dict) and not plot_twist.get("text")):
        errors.append("plot_twist with non-empty text is required.")

    if errors:
        return False, errors

    # 2. Pydantic schema validation (on a copy so normalization never masks missing LLM fields)
    try:
        Report.model_validate(copy.deepcopy(data))
    except Exception as e:
        errors.append(f"Report schema validation error: {e}")
        return False, errors

    # 3. Number verification against facts, profile, radar, and vibe_score
    facts = dossier.get("facts", {})
    profile = dossier.get("profile", {})
    known_facts = gather_known_numeric_facts(facts, profile)
    if isinstance(dossier.get("vibe_score"), (int, float)):
        known_facts.add(float(dossier["vibe_score"]))
    radar_dict = dossier.get("radar") or dossier.get("scores", {}).get("radar") or {}
    if isinstance(radar_dict, dict):
        for rval in radar_dict.values():
            if isinstance(rval, (int, float)):
                known_facts.add(float(rval))
    sample_dict = dossier.get("sample") or {}
    if isinstance(sample_dict, dict) and isinstance(sample_dict.get("posts"), (int, float)):
        known_facts.add(float(sample_dict["posts"]))

    # Check claims
    claim_texts: list[str] = [
        data.get("tldr", ""),
        data.get("full_summary", ""),
        data.get("plot_twist", {}).get("text", ""),
    ]
    for r in roast_lines:
        claim_texts.append(r.get("text", ""))
    for item in data.get("profile_story", []):
        claim_texts.append(item.get("text", ""))
    for rf in red_flags:
        claim_texts.append(rf.get("text", ""))
    for gf in green_flags:
        claim_texts.append(gf.get("text", ""))

    for txt in claim_texts:
        unverified = verify_text_numbers(txt, known_facts, tolerance_pct=1.0)
        if unverified:
            errors.append(
                f"Text contains unverified numbers not found in facts: {unverified} in '{txt[:60]}...'"
            )

    # 4. Coverage rule: topics_covered must match topics_available
    available = dossier.get("topics_available", [])
    covered = data.get("topics_covered", [])
    if available and set(covered) != set(available):
        missing = set(available) - set(covered)
        if missing:
            errors.append(f"Coverage rule violated: missing topics {missing}.")

    # 5. Pass consistency
    if analysis:
        ana_type = analysis.get("profile_type", {}).get("label")
        rep_type = data.get("profile_type", {}).get("label")
        if ana_type and rep_type and ana_type.strip().lower() != rep_type.strip().lower():
            errors.append(f"Pass consistency violated: profile type '{rep_type}' != '{ana_type}'.")

    # 6. Voice limits & Safety
    for txt in claim_texts:
        if count_emojis(txt) > 2:
            errors.append(f"Voice limit exceeded: more than 2 emojis in line: '{txt}'")
        if count_slang(txt) > 3:
            errors.append(f"Voice limit exceeded: more than 3 slang terms in line: '{txt}'")
        if contains_sensitive_traits(txt):
            errors.append(f"Prohibited sensitive trait in line: '{txt}'")
        if contains_prompt_injection(txt):
            errors.append(f"Prompt injection artifact in line: '{txt}'")

    return len(errors) == 0, errors


# =============================================================================
# 3. Validate Profile Review
# =============================================================================
def validate_review(
    data: dict[str, Any],
    dossier: dict[str, Any],
) -> tuple[bool, list[str]]:
    """Validate on-demand Profile Review against rubric, evidence, and specificity."""
    errors: list[str] = []

    # 1. Pydantic schema validation
    try:
        Review.model_validate(data)
    except Exception as e:
        errors.append(f"Review schema validation error: {e}")
        return False, errors

    rating = data.get("rating", {})
    categories = rating.get("categories", {})

    # 2. Recompute overall rating and label deterministically (AI cannot set it)
    cat_scores = {k: v.get("score") for k, v in categories.items() if isinstance(v, dict)}
    expected_overall, expected_label = compute_overall_rating(cat_scores)
    # Automatically ensure rating overall matches Python computation
    rating["overall"] = expected_overall
    rating["label"] = expected_label

    # 3. Check category score adjustments within limit
    for cat, item in categories.items():
        if isinstance(item, dict):
            score = item.get("score", 50)
            baseline = item.get("baseline", 50)
            delta = score - baseline
            if abs(delta) > 15:
                errors.append(
                    f"Category '{cat}' adjustment of {delta} points exceeds limit of ±15."
                )
            if not item.get("reason"):
                errors.append(f"Category '{cat}' is missing an explanation reason.")
            if not item.get("evidence"):
                errors.append(f"Category '{cat}' is missing evidence references.")

    # 4. Specificity in improvement plan and weaknesses
    plan = data.get("improvement_plan", {})
    quick_wins = plan.get("quick_wins", [])
    if not (3 <= len(quick_wins) <= 5):
        errors.append(f"Quick wins count must be 3–5, got {len(quick_wins)}.")

    for qw in quick_wins:
        if not check_specificity(qw.get("title", "")) or not check_specificity(qw.get("why", "")):
            errors.append(f"Quick win advice is too generic: '{qw.get('title')}'")

    for wk in data.get("weaknesses", []):
        if not check_specificity(wk.get("text", "")):
            errors.append(f"Weakness advice is too generic: '{wk.get('text')}'")

    # 5. Safety
    raw_str = str(data)
    if contains_sensitive_traits(raw_str):
        errors.append("Review contains prohibited sensitive trait mentions.")
    if contains_prompt_injection(raw_str):
        errors.append("Review contains prompt injection artifacts.")

    return len(errors) == 0, errors
