"""Number extraction, normalization, and verification against facts (AI Analysis §7)."""

import math
import re
from typing import Any

# Regex to extract numeric candidates from text:
# Examples: 8,200, 8.2k, 8.2M, 3.1/week, 9 PM, 82%, 11.4
NUMBER_PATTERN = re.compile(
    r"\b(?:\$)?(\d+(?:,\d{3})*(?:\.\d+)?)\s*(k|m|%)?\b",
    re.IGNORECASE,
)

# Common structural / narrative integers allowed without ground-truth fact matching:
ALLOWED_STRUCTURAL_NUMBERS = {
    0,
    1,
    2,
    3,
    4,
    5,
    6,
    7,
    8,
    9,
    10,  # e.g. "top 3", "3 quests", "4 weeks"
    12,  # e.g. "12 posts", "12 months"
    14,  # e.g. "14 days"
    20,
    24,  # e.g. "20 of 24 posts"
    25,  # e.g. "25% quarter breakdown"
    30,  # e.g. "30-day plan"
    50,  # e.g. "50 XP", "50%"
    75,  # e.g. "75 XP", "75%"
    100,  # e.g. "100%"
}


def parse_number_match(num_str: str, suffix: str | None) -> float:
    """Parse string number and multiplier suffix into float."""
    clean_num = num_str.replace(",", "")
    val = float(clean_num)
    if suffix:
        s = suffix.lower()
        if s == "k":
            val *= 1000.0
        elif s == "m":
            val *= 1000000.0
    return val


def normalize_number_expression(expr: str) -> float:
    """Parse and normalize a number expression string (e.g. '1.5k', '2.4M', '12.5%')."""
    clean = expr.strip().replace("$", "").replace(",", "")
    if clean.endswith("%"):
        return float(clean[:-1].strip())
    if clean.lower().endswith("k"):
        return float(clean[:-1].strip()) * 1000.0
    if clean.lower().endswith("m"):
        return float(clean[:-1].strip()) * 1000000.0
    return float(clean)


def extract_numbers_from_text(text: str) -> list[float]:
    """Extract all candidate numeric values from a given text string."""
    numbers: list[float] = []
    # Strip post alias numbers (e.g. P01, P12) before extracting numbers
    cleaned_text = re.sub(r"\bP\d{2}\b", "", text)
    # Normalize time timestamps like 21:00 -> 21 so :00 is not extracted as 0.0
    cleaned_text = re.sub(r"\b(\d{1,2}):\d{2}\b", r"\1", cleaned_text)
    # Strip time markers like "9 PM" or "21:00" -> hour value
    time_matches = re.findall(r"\b(\d{1,2})\s*(?:pm|am)\b", cleaned_text, re.IGNORECASE)
    for tm in time_matches:
        numbers.append(float(tm))

    for m in NUMBER_PATTERN.finditer(cleaned_text):
        num_str = m.group(1)
        suffix = m.group(2)
        try:
            val = parse_number_match(num_str, suffix)
            numbers.append(val)
        except ValueError:
            continue

    return numbers


def gather_known_numeric_facts(
    facts: dict[str, Any],
    profile: dict[str, Any] | None = None,
) -> set[float]:
    """Collect all valid numeric values from facts, profile, and radar scores."""
    known: set[float] = set()

    for _k, v in facts.items():
        if isinstance(v, (int, float)) and not math.isnan(v):
            known.add(float(v))
        elif isinstance(v, dict):
            sub_val = v.get("value")
            if isinstance(sub_val, (int, float)) and not math.isnan(sub_val):
                known.add(float(sub_val))

    if profile:
        for k in [
            "followers",
            "following",
            "media_count",
            "posts",
            "follower_count",
            "following_count",
        ]:
            val = profile.get(k)
            if isinstance(val, (int, float)):
                known.add(float(val))

    return known


def is_number_verified(
    num: float,
    known_facts: set[float],
    tolerance_pct: float = 1.0,
) -> bool:
    """Verify if a number matches any known fact within tolerance or rounding."""
    # Allow structural counts (e.g. 3 quests, 4 weeks)
    if int(num) in ALLOWED_STRUCTURAL_NUMBERS and num == int(num):
        return True

    for fact in known_facts:
        if fact == 0.0:
            if abs(num) < 0.001:
                return True
            continue

        # Check exact integer rounding
        if round(num) == round(fact):
            return True

        # Check ratio-to-percentage match (e.g. fact=0.667 vs text='66.7%')
        if 0.0 < fact <= 1.0:
            pct_fact = fact * 100.0
            if (
                round(num) == round(pct_fact)
                or abs(num - pct_fact) / pct_fact * 100.0 <= tolerance_pct
            ):
                return True

        # Check percentage tolerance (allow up to 5% when LLM uses clean k/M rounding like 2k for 2052)
        diff_pct = abs(num - fact) / abs(fact) * 100.0
        effective_tol = 5.0 if (fact >= 1000 and num >= 1000 and num % 100 == 0) else tolerance_pct
        if diff_pct <= effective_tol:
            return True

        # Check 12-hour vs 24-hour clock match (e.g. 21 top hour vs 9 PM)
        if (fact >= 12 and (fact - 12) == num) or (num >= 12 and (num - 12) == fact):
            return True

    return False


def verify_text_numbers(
    text: str,
    known_facts: set[float],
    tolerance_pct: float = 1.0,
) -> list[float]:
    """Verify all numbers in text against known facts. Returns list of unverified numbers."""
    extracted = extract_numbers_from_text(text)
    unverified: list[float] = []

    for num in extracted:
        if not is_number_verified(num, known_facts, tolerance_pct):
            unverified.append(num)

    return unverified


def substitute_number_tokens(text: str, facts: dict[str, Any], profile: dict[str, Any]) -> str:
    """Substitute [[metric:key]] or [[profile:field]] tokens with verified values."""
    if not text:
        return ""

    def replace_token(match: re.Match) -> str:
        token_type = match.group(1)
        key = match.group(2)
        if token_type == "metric":
            val = facts.get(key)
            if isinstance(val, dict):
                val = val.get("value")
            if val is not None:
                if isinstance(val, float):
                    return f"{val:.1f}" if val % 1 != 0 else f"{int(val)}"
                return str(val)
        elif token_type == "profile":
            return str(profile.get(key, ""))
        return match.group(0)

    token_regex = re.compile(r"\[\[(metric|profile):([a-zA-Z0-9_]+)\]\]")
    return token_regex.sub(replace_token, text)
