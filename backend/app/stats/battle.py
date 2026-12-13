"""Deterministic Head-to-Head Vibe Battle & Compatibility Engine."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

AXIS_LABELS: list[tuple[str, str]] = [
    ("main_char", "Main Char"),
    ("aesthetic", "Aesthetic"),
    ("consistency", "Consistency"),
    ("chaos", "Chaos"),
    ("hype", "Hype"),
    ("mystery", "Mystery"),
]


@dataclass(frozen=True)
class AxisBattle:
    key: str
    label: str
    score_a: int
    score_b: int
    winner: str  # "a" | "b" | "tie"
    delta: int


def _clamp_int(val: float, lo: int = 0, hi: int = 100) -> int:
    return max(lo, min(hi, int(round(val))))


def _normalize_radar(radar: dict[str, Any] | None) -> dict[str, int]:
    raw = radar or {}
    out: dict[str, int] = {}
    for key, _ in AXIS_LABELS:
        val = raw.get(key)
        if val is None and key == "main_char":
            val = raw.get("main_character")
        out[key] = _clamp_int(float(val if val is not None else 50))
    return out


def _cosine_similarity(vec_a: list[int], vec_b: list[int]) -> float:
    dot = sum(a * b for a, b in zip(vec_a, vec_b, strict=True))
    mag_a = math.sqrt(sum(a * a for a in vec_a))
    mag_b = math.sqrt(sum(b * b for b in vec_b))
    if mag_a == 0.0 or mag_b == 0.0:
        return 0.5
    return max(0.0, min(1.0, dot / (mag_a * mag_b)))


def _pick_tier(score: int) -> tuple[str, str]:
    if score >= 85:
        return ("Soulmate Algorithm", "Practically sharing one braincell and the same moodboard.")
    if score >= 70:
        return ("Main Character Duo", "Balanced chaos and aesthetic — the feed crossover people actually want.")
    if score >= 52:
        return ("Chaotic Situationship", "Different energies colliding in the best (or wildest) way possible.")
    if score >= 35:
        return ("Parallel Universes", "One is curating cinema while the other is dropping pure impulse.")
    return ("Oil & Water", "Zero overlap on the grid — pure chaotic contrast if you ever collab.")


def compute_vibe_battle(
    profile_a: dict[str, Any],
    profile_b: dict[str, Any],
) -> dict[str, Any]:
    """Compute deterministic Vibe Battle compatibility, axis winners, and Gen-Z duo roast.

    Args:
        profile_a: Dict with handle, vibe_score, archetype, archetype_title, radar.
        profile_b: Dict with handle, vibe_score, archetype, archetype_title, radar.
    """
    handle_a = str(profile_a.get("handle") or "user_a").lstrip("@")
    handle_b = str(profile_b.get("handle") or "user_b").lstrip("@")

    radar_a = _normalize_radar(profile_a.get("radar"))
    radar_b = _normalize_radar(profile_b.get("radar"))

    score_a = _clamp_int(float(profile_a.get("vibe_score") or 50))
    score_b = _clamp_int(float(profile_b.get("vibe_score") or 50))

    vec_a = [radar_a[k] for k, _ in AXIS_LABELS]
    vec_b = [radar_b[k] for k, _ in AXIS_LABELS]

    # 1. Cosine shape similarity (0..1) + L1 proximity (0..1) + Vibe Score closeness (0..1)
    cos_sim = _cosine_similarity(vec_a, vec_b)
    mean_diff = sum(abs(a - b) for a, b in zip(vec_a, vec_b, strict=True)) / (len(AXIS_LABELS) * 100.0)
    l1_sim = 1.0 - mean_diff
    vibe_closeness = 1.0 - (abs(score_a - score_b) / 100.0)

    # Complementary bonus: Mystery x Hype or Aesthetic x Chaos balance
    mystery_hype_spark = (
        abs(radar_a["mystery"] - radar_b["hype"]) <= 25
        or abs(radar_b["mystery"] - radar_a["hype"]) <= 25
    )
    spark_bonus = 6.0 if mystery_hype_spark else 0.0

    raw_compat = (cos_sim * 42.0) + (l1_sim * 34.0) + (vibe_closeness * 18.0) + spark_bonus
    compatibility_score = _clamp_int(raw_compat, 5, 99)
    tier_title, tier_tagline = _pick_tier(compatibility_score)

    # 2. Per-axis head-to-head breakdown
    axis_battles: list[dict[str, Any]] = []
    wins_a = 0
    wins_b = 0
    for key, label in AXIS_LABELS:
        va = radar_a[key]
        vb = radar_b[key]
        delta = abs(va - vb)
        if delta <= 2:
            winner = "tie"
        elif va > vb:
            winner = "a"
            wins_a += 1
        else:
            winner = "b"
            wins_b += 1
        axis_battles.append(
            {
                "key": key,
                "label": label,
                "score_a": va,
                "score_b": vb,
                "winner": winner,
                "delta": delta,
            }
        )

    # 3. Overall Vibe Battle Winner
    if score_a > score_b or (score_a == score_b and wins_a > wins_b):
        overall_winner = "a"
        winner_handle = f"@{handle_a}"
    elif score_b > score_a or (score_b == score_a and wins_b > wins_a):
        overall_winner = "b"
        winner_handle = f"@{handle_b}"
    else:
        overall_winner = "tie"
        winner_handle = "Tie"

    # 4. Superlatives & strongest contrast axis
    sorted_by_delta = sorted(axis_battles, key=lambda x: x["delta"], reverse=True)
    biggest_gap = sorted_by_delta[0]
    closest_axis = sorted_by_delta[-1]

    arch_a = str(profile_a.get("archetype_title") or profile_a.get("archetype") or "Grid Curator")
    arch_b = str(profile_b.get("archetype_title") or profile_b.get("archetype") or "Grid Curator")

    superlatives: list[dict[str, str]] = []
    for key, title in (
        ("main_char", "Bigger Main Character"),
        ("aesthetic", "Higher Aesthetic"),
        ("consistency", "Steadier Drops"),
        ("chaos", "More Chaotic"),
        ("hype", "Higher Hype"),
        ("mystery", "More Mysterious"),
    ):
        row = next(r for r in axis_battles if r["key"] == key)
        hi, lo = max(row["score_a"], row["score_b"]), min(row["score_a"], row["score_b"])
        if row["winner"] == "a":
            superlatives.append({"label": title, "winner": f"@{handle_a}", "detail": f"{hi} vs {lo}"})
        elif row["winner"] == "b":
            superlatives.append({"label": title, "winner": f"@{handle_b}", "detail": f"{hi} vs {lo}"})
        else:
            superlatives.append({"label": title, "winner": "Tie", "detail": f"{row['score_a']} vs {row['score_b']}"})

    # 5. Dynamic Gen-Z Duo Verdict & Roast Lines grounded in actual axis data
    gap_winner = handle_a if biggest_gap["winner"] == "a" else handle_b
    gap_loser = handle_b if biggest_gap["winner"] == "a" else handle_a

    duo_verdict = (
        f"@{handle_a} ({arch_a}) meets @{handle_b} ({arch_b}) at {compatibility_score}% aura sync. "
        f"{tier_tagline}"
    )

    roast_1 = (
        f"@{gap_winner} dominates {biggest_gap['label']} "
        f"({max(biggest_gap['score_a'], biggest_gap['score_b'])} vs "
        f"{min(biggest_gap['score_a'], biggest_gap['score_b'])}) over @{gap_loser} — biggest gap on the board."
    )
    # Highlight the other side's strongest category win so both profiles' strengths are clear
    other_side = "b" if overall_winner == "a" else "a"
    other_wins = [ax for ax in sorted_by_delta if ax["winner"] == other_side]
    if other_wins and overall_winner != "tie":
        best_other = other_wins[0]
        other_h = handle_b if other_side == "b" else handle_a
        roast_2 = (
            f"@{other_h} still claps back in {best_other['label']} "
            f"({max(best_other['score_a'], best_other['score_b'])} vs "
            f"{min(best_other['score_a'], best_other['score_b'])}), so it isn't a total sweep."
        )
    elif closest_axis["delta"] <= 5:
        roast_2 = (
            f"Both of you are neck-and-neck on {closest_axis['label']} "
            f"({closest_axis['score_a']} vs {closest_axis['score_b']}), "
            f"which explains the {tier_title.lower()} energy."
        )
    else:
        roast_2 = (
            f"The closest matchup is {closest_axis['label']} "
            f"({closest_axis['score_a']} vs {closest_axis['score_b']}), "
            f"just {closest_axis['delta']} points apart."
        )

    if overall_winner == "tie":
        roast_3 = (
            f"@{handle_a} and @{handle_b} deadlocked at {score_a}/100 — "
            f"the algorithm couldn't pick a favorite even if it tried."
        )
    else:
        loser_handle = handle_b if overall_winner == "a" else handle_a
        win_score = max(score_a, score_b)
        lose_score = min(score_a, score_b)
        roast_3 = (
            f"Overall verdict: {winner_handle} takes the crown ({win_score} vs {lose_score}), "
            f"leaving @{loser_handle} to defend the vibe shift in the group chat."
        )

    return {
        "compatibility_score": compatibility_score,
        "compatibility_tier": tier_title,
        "compatibility_tagline": tier_tagline,
        "overall_winner": overall_winner,
        "winner_handle": winner_handle,
        "wins_a": wins_a,
        "wins_b": wins_b,
        "axis_battles": axis_battles,
        "superlatives": superlatives,
        "duo_verdict": duo_verdict,
        "duo_roast": [roast_1, roast_2, roast_3],
    }
