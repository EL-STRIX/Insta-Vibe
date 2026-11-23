"""Scoring rubric, category weights, size bands, and overall rating computation (AI Analysis §3.1, §10.1)."""

# Seven baseline categories and their configured weights (AI Analysis §3.1)
CATEGORY_WEIGHTS: dict[str, float] = {
    "bio": 0.15,
    "content": 0.20,
    "consistency": 0.20,
    "engagement": 0.20,
    "hashtags": 0.10,
    "interaction": 0.10,
    "branding": 0.05,
}

# Score bands and their labels (AI Analysis §10.1)
RUBRIC_BANDS: list[tuple[int, int, str, str]] = [
    (90, 100, "Exceptional", "Deliberate, polished, hard to improve in this category"),
    (75, 89, "Strong", "Works well, with small gaps"),
    (60, 74, "Solid, with clear upside", "Typical performance, with clear fixable gaps"),
    (40, 59, "Weak", "Inconsistent or underused"),
    (0, 39, "Minimal", "Missing, or working against the profile"),
]

# Maximum point adjustment allowed for the AI Analyst (AI Analysis §3.1, §7)
AI_SCORE_ADJUST_MAX = 15


def get_rubric_label(score: int | float) -> str:
    """Return the rubric label corresponding to a 0-100 overall score."""
    val = round(score)
    for lo, hi, label, _ in RUBRIC_BANDS:
        if lo <= val <= hi:
            return label
    if val > 100:
        return "Exceptional"
    return "Minimal"


def compute_overall_rating(category_scores: dict[str, int | float]) -> tuple[int, str]:
    """Compute overall rating and rubric label from the seven category scores deterministically.

    Re-weights automatically when any category score is missing or None.
    The AI model NEVER sets the overall score or its label.
    """
    total_weight = 0.0
    weighted_sum = 0.0

    for cat, weight in CATEGORY_WEIGHTS.items():
        score = category_scores.get(cat)
        if score is not None:
            # Clamp to [0, 100]
            clamped = max(0.0, min(100.0, float(score)))
            weighted_sum += clamped * weight
            total_weight += weight

    if total_weight <= 0.0:
        return 50, "Solid, with clear upside"

    final_score = int(round(weighted_sum / total_weight))
    final_score = max(0, min(100, final_score))
    label = get_rubric_label(final_score)
    return final_score, label


def get_rubric_instructions() -> str:
    """Return formatted rubric guidance to include in Analyst or Review system prompts."""
    lines = ["Scoring Rubric (Bands and Expectations):"]
    for lo, hi, label, desc in RUBRIC_BANDS:
        lines.append(f"- {lo}–{hi} ({label}): {desc}")
    lines.append(
        "\nCategory adjustments rule: Every category change must be within [-15, +15] points with specific evidence and reason."
    )
    return "\n".join(lines)
