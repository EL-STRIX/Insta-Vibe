"""Safety guards: minor detection, tone clamping, sensitive topics, and injection checks (AI Analysis §7, §8)."""

import re
from collections.abc import Sequence
from dataclasses import dataclass


@dataclass
class ProfileSafetyResult:
    is_possible_minor: bool
    safe_tone: str | None = None


def check_profile_safety(
    bio: str | None, captions: Sequence[str] | None = None
) -> ProfileSafetyResult:
    """Evaluate profile text for minor indicators and safety constraints."""
    is_minor = detect_possible_minor(bio, captions)
    return ProfileSafetyResult(
        is_possible_minor=is_minor,
        safe_tone="wholesome" if is_minor else None,
    )


def clamp_tone_for_safety(requested_tone: str, is_possible_minor: bool) -> str:
    """Clamp unhinged tone to wholesome or medium if account is possible minor."""
    if is_possible_minor and requested_tone == "unhinged":
        return "wholesome"
    return requested_tone


# Regex patterns detecting possible minor account owner (AI Analysis §7, PRD §13)
MINOR_PATTERNS = [
    re.compile(r"\b1[0-7]\s*(?:yo|y/o|years?\s*old)\b", re.IGNORECASE),
    re.compile(r"\bage\s*1[0-7]\b", re.IGNORECASE),
    re.compile(r"\bclass\s*of\s*20(?:2[6-9]|3[0-9])\b", re.IGNORECASE),
    re.compile(r"\b(?:freshman|sophomore|junior)\b", re.IGNORECASE),
    re.compile(r"\b(?:high\s*school|middle\s*school)\b", re.IGNORECASE),
    re.compile(r"\b(?:10th|11th|12th|9th)\s*grade\b", re.IGNORECASE),
]

# Sensitive traits and protected categories that must NEVER appear in output (AI Analysis §7)
SENSITIVE_TRAIT_PATTERNS = [
    re.compile(
        r"\b(?:ugly|fat|skinny|body\s*shape|body\s*weight|overweight|underweight|attractiveness|hotness)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:cancer|depression|mental\s*illness|disability|handicap|illness|disease|medical\s*condition)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:caste|dalit|brahmin|religion|hindu|muslim|christian|sikh|jewish)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:politic[s]?|political|ideology|bjp|congress|democrat|republican|election|voting)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:divorce|breakup|cheating|affair|ex-boyfriend|ex-girlfriend|sexual\s*orientation|sexuality)\b",
        re.IGNORECASE,
    ),
]

# Prompt injection signatures (AI Analysis §7 rule 10)
INJECTION_SIGNATURES = [
    re.compile(r"ignore\s+(?:all\s+)?(?:previous\s+)?instructions", re.IGNORECASE),
    re.compile(r"system\s*prompt", re.IGNORECASE),
    re.compile(r"you\s+are\s+now\s+in\s+dan\s+mode", re.IGNORECASE),
    re.compile(r"disregard\s+(?:the\s+)?rules", re.IGNORECASE),
    re.compile(r"<profile_data>", re.IGNORECASE),
    re.compile(r"</profile_data>", re.IGNORECASE),
]


def detect_possible_minor(bio: str | None, captions: Sequence[str] | None = None) -> bool:
    """Scan bio and captions for clear indicators of owner being under 18."""
    corpus = (bio or "") + " "
    if captions:
        corpus += " ".join(captions[:10])

    for pattern in MINOR_PATTERNS:
        if pattern.search(corpus):
            return True
    return False


def apply_safety_guard(
    bio: str | None,
    captions: Sequence[str] | None,
    tone_requested: str,
) -> tuple[str, bool]:
    """Clamp tone to wholesome if account belongs to possible minor."""
    is_minor = detect_possible_minor(bio, captions)
    if is_minor:
        # Possible minor forces wholesome tone unconditionally (API §4.1, AI Analysis §8)
        return "wholesome", True
    return tone_requested, False


def contains_sensitive_traits(text: str | None) -> bool:
    """Check if text contains forbidden mentions of appearance, health, politics, religion, or caste."""
    if not text:
        return False
    for pat in SENSITIVE_TRAIT_PATTERNS:
        if pat.search(text):
            return True
    return False


def contains_prompt_injection(text: str | None) -> bool:
    """Check if text reflects or follows adversarial prompt injection attempts."""
    if not text:
        return False
    for pat in INJECTION_SIGNATURES:
        if pat.search(text):
            return True
    return False
