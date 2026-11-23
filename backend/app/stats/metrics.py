"""Pure statistical metrics, normalizers, and text analytics (TRD §8, AI Analysis §3)."""

from __future__ import annotations

import math
import re
from collections import Counter
from datetime import datetime
from typing import Any

# Emoji detection pattern covering common unicode emoji blocks
EMOJI_PATTERN = re.compile(
    r"[\U0001F600-\U0001F64F"  # Emoticons
    r"\U0001F300-\U0001F5FF"  # Misc Symbols and Pictographs
    r"\U0001F680-\U0001F6FF"  # Transport and Map
    r"\U0001F700-\U0001F77F"  # Alchemical Symbols
    r"\U0001F780-\U0001F7FF"  # Geometric Shapes Extended
    r"\U0001F800-\U0001F8FF"  # Supplemental Arrows-C
    r"\U0001F900-\U0001F9FF"  # Supplemental Symbols and Pictographs
    r"\U0001FA00-\U0001FA6F"  # Chess Symbols
    r"\U0001FA70-\U0001FAFF"  # Symbols and Pictographs Extended-A
    r"\U00002600-\U000026FF"  # Misc symbols (sun, coffee, etc)
    r"\U00002700-\U000027BF"  # Dingbats
    r"]+",
    flags=re.UNICODE,
)

FIRST_PERSON_WORDS = {
    "i",
    "me",
    "my",
    "mine",
    "myself",
    "we",
    "us",
    "our",
    "ours",
    "ourselves",
}


def clamp(value: float, lo: float, hi: float) -> float:
    """Clamp value between lo and hi."""
    if math.isnan(value):
        return lo
    return max(lo, min(hi, value))


def norm(x: float | None, lo: float, hi: float) -> float | None:
    """Linear normalizer to [0, 100] scale: clamp((x - lo) / (hi - lo), 0, 1) * 100.

    Returns None if x is None.
    """
    if x is None or math.isnan(x):
        return None
    if hi == lo:
        return 50.0
    val = clamp((x - lo) / (hi - lo), 0.0, 1.0) * 100.0
    return round(val, 2)


def weighted_sum(components: list[tuple[float | None, float]]) -> float | None:
    """Compute weighted sum of components, dynamically re-weighting when values are None.

    Each item is (value, target_weight).
    If all values are None, returns None.
    """
    valid = [(val, wt) for val, wt in components if val is not None and not math.isnan(val)]
    if not valid:
        return None

    total_weight = sum(wt for _, wt in valid)
    if total_weight <= 0:
        return None

    score = sum(val * (wt / total_weight) for val, wt in valid)
    return round(score, 2)


def mean(numbers: list[float | int]) -> float | None:
    """Calculate arithmetic mean of a non-empty list of numbers."""
    clean = [float(x) for x in numbers if x is not None and not math.isnan(x)]
    if not clean:
        return None
    return sum(clean) / len(clean)


def median(numbers: list[float | int]) -> float | None:
    """Calculate median of a non-empty list of numbers."""
    clean = sorted([float(x) for x in numbers if x is not None and not math.isnan(x)])
    if not clean:
        return None
    n = len(clean)
    mid = n // 2
    if n % 2 == 1:
        return clean[mid]
    return (clean[mid - 1] + clean[mid]) / 2.0


def stdev(numbers: list[float | int]) -> float | None:
    """Calculate sample standard deviation."""
    clean = [float(x) for x in numbers if x is not None and not math.isnan(x)]
    if len(clean) < 2:
        return 0.0
    m = sum(clean) / len(clean)
    variance = sum((x - m) ** 2 for x in clean) / (len(clean) - 1)
    return math.sqrt(variance)


def cv(numbers: list[float | int]) -> float:
    """Calculate coefficient of variation (stdev / mean). Returns 0.0 if mean <= 0."""
    clean = [float(x) for x in numbers if x is not None and not math.isnan(x)]
    if len(clean) < 2:
        return 0.0
    m = mean(clean)
    if not m or m <= 0:
        return 0.0
    s = stdev(clean) or 0.0
    return round(s / m, 3)


def extract_emojis(text: str | None) -> list[str]:
    """Extract all individual emoji characters from text."""
    if not text:
        return []
    matches = EMOJI_PATTERN.findall(text)
    # Split into individual chars
    emojis: list[str] = []
    for m in matches:
        emojis.extend(list(m))
    return emojis


def calculate_first_person_rate(captions: list[str]) -> float:
    """Calculate fraction of words that are first-person pronouns."""
    total_words = 0
    fp_words = 0
    for caption in captions:
        if not caption:
            continue
        words = re.findall(r"\b\w+\b", caption.lower())
        total_words += len(words)
        for w in words:
            if w in FIRST_PERSON_WORDS:
                fp_words += 1

    if total_words == 0:
        return 0.0
    return round(fp_words / total_words, 4)


def calculate_exclamation_rate(captions: list[str]) -> float:
    """Calculate average number of exclamation marks per caption."""
    if not captions:
        return 0.0
    total_excl = sum(c.count("!") for c in captions if c)
    return round(total_excl / len(captions), 2)


def calculate_question_rate(captions: list[str]) -> float:
    """Calculate average number of question marks per caption."""
    if not captions:
        return 0.0
    total_q = sum(c.count("?") for c in captions if c)
    return round(total_q / len(captions), 2)


def calculate_gap_metrics(posted_at_times: list[datetime]) -> tuple[float | None, float]:
    """Calculate median gap (in days) and gap variation (CV) across chronological posts."""
    if len(posted_at_times) < 2:
        return None, 0.0

    sorted_times = sorted(posted_at_times)
    gaps_days: list[float] = []
    for i in range(1, len(sorted_times)):
        delta = (sorted_times[i] - sorted_times[i - 1]).total_seconds() / 86400.0
        if delta >= 0:
            gaps_days.append(delta)

    if not gaps_days:
        return None, 0.0

    med_gap = median(gaps_days)
    gap_variation = cv(gaps_days)
    return (round(med_gap, 2) if med_gap is not None else None, gap_variation)


def calculate_type_entropy(post_types: list[str]) -> float:
    """Calculate normalized Shannon entropy [0, 1] of post formats ('image', 'video', 'carousel', 'reel')."""
    if not post_types:
        return 0.0

    counts = Counter(post_types)
    total = len(post_types)
    entropy = 0.0
    for count in counts.values():
        p = count / total
        if p > 0:
            entropy -= p * math.log2(p)

    # Max entropy for 4 categories is log2(4) = 2.0
    max_entropy = math.log2(4)
    normalized_entropy = entropy / max_entropy
    return round(clamp(normalized_entropy, 0.0, 1.0), 3)


def calculate_hashtag_metrics(hashtags_by_post: list[list[str]]) -> dict[str, Any]:
    """Calculate hashtag statistics: total, unique, diversity, consistency, top hashtags."""
    flat_tags: list[str] = []
    post_tag_sets: list[set[str]] = []

    for tags in hashtags_by_post:
        cleaned = [t.lower().lstrip("#") for t in tags if t]
        flat_tags.extend(cleaned)
        if cleaned:
            post_tag_sets.append(set(cleaned))

    total_tags = len(flat_tags)
    unique_tags = len(set(flat_tags))
    n_posts = max(1, len(hashtags_by_post))

    hashtags_per_post = round(total_tags / n_posts, 2)
    diversity = round(unique_tags / total_tags, 3) if total_tags > 0 else 0.0

    # Consistency: average pairwise Jaccard similarity across posts with tags
    consistency = 50.0  # default
    if len(post_tag_sets) >= 2:
        similarities = []
        for i in range(min(len(post_tag_sets), 10)):
            for j in range(i + 1, min(len(post_tag_sets), 10)):
                s1, s2 = post_tag_sets[i], post_tag_sets[j]
                union = len(s1 | s2)
                inter = len(s1 & s2)
                similarities.append(inter / union if union > 0 else 0.0)
        if similarities:
            consistency = round(mean(similarities) * 100.0, 2)

    top_tags = [[f"#{tag}", count] for tag, count in Counter(flat_tags).most_common(10)]

    return {
        "total_tags": total_tags,
        "unique_tags": unique_tags,
        "hashtags_per_post": hashtags_per_post,
        "hashtag_diversity": diversity,
        "hashtag_set_consistency": consistency,
        "top_hashtags": top_tags,
    }
