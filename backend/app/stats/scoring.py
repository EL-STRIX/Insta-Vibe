"""Deterministic scoring formulas: six radar axes, vibe score, and 12 archetypes (AI Analysis §3)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from backend.app.stats.metrics import clamp, norm, weighted_sum


@dataclass
class RadarScores:
    main_character: float
    chaos: float
    aesthetic: float
    consistency: float
    hype: float
    mystery: float

    def to_dict(self) -> dict[str, float]:
        return {
            "main_character": round(self.main_character, 1),
            "chaos": round(self.chaos, 1),
            "aesthetic": round(self.aesthetic, 1),
            "consistency": round(self.consistency, 1),
            "hype": round(self.hype, 1),
            "mystery": round(self.mystery, 1),
        }


@dataclass
class ArchetypeInfo:
    key: str
    name: str
    emoji: str
    tagline: str
    description: str


ARCHETYPE_REGISTRY: dict[str, ArchetypeInfo] = {
    "the_main_character": ArchetypeInfo(
        key="the_main_character",
        name="The Main Character",
        emoji="👑",
        tagline="Living life like the camera was always rolling for them",
        description="Every photo is framed like a cinematic movie poster.",
    ),
    "the_chaos_gremlin": ArchetypeInfo(
        key="the_chaos_gremlin",
        name="The Chaos Gremlin",
        emoji="💀",
        tagline="Turning personal existential crises into viral dopamine",
        description="Unhinged captions, volatile posting hours, and pure meme energy.",
    ),
    "the_hashtag_hoarder": ArchetypeInfo(
        key="the_hashtag_hoarder",
        name="The Hashtag Hoarder",
        emoji="🏷️",
        tagline="Never leaving a single hashtag un-used under any circumstance",
        description="A walking keyword encyclopedia in every caption footer.",
    ),
    "the_caption_novelist": ArchetypeInfo(
        key="the_caption_novelist",
        name="The Caption Novelist",
        emoji="📜",
        tagline="Writing profound multi-chapter essays beneath every selfie",
        description="Turning Instagram captions into serialized memoirs.",
    ),
    "the_one_emoji_philosopher": ArchetypeInfo(
        key="the_one_emoji_philosopher",
        name="The One-Emoji Philosopher",
        emoji="🗿",
        tagline="Letting a single ambiguous emoji carry the weight of the universe",
        description="Zero words, maximum mystique, deep stoic vibes.",
    ),
    "the_reel_addict": ArchetypeInfo(
        key="the_reel_addict",
        name="The Reel Addict",
        emoji="🎬",
        tagline="If it isn't set to trending audio in 9:16, it doesn't exist",
        description="Relentless video pace and algorithm-chasing kinetic energy.",
    ),
    "the_photo_dump_poet": ArchetypeInfo(
        key="the_photo_dump_poet",
        name="The Photo Dump Poet",
        emoji="🎞️",
        tagline="10 slides of glorious unfiltered life moments in every drop",
        description="Master of the carousel archive and aesthetic randomness.",
    ),
    "the_aesthetic_overthinker": ArchetypeInfo(
        key="the_aesthetic_overthinker",
        name="The Aesthetic Overthinker",
        emoji="🎨",
        tagline="Obsessing over color palette harmony to the nanometer",
        description="Turning the grid into a strictly curated contemporary art museum.",
    ),
    "the_consistency_machine": ArchetypeInfo(
        key="the_consistency_machine",
        name="The Consistency Machine",
        emoji="⏰",
        tagline="Posting on a clockwork schedule that NASA could calibrate against",
        description="Steady, reliable, disciplined posting cadence with zero gaps.",
    ),
    "the_lurker_with_receipts": ArchetypeInfo(
        key="the_lurker_with_receipts",
        name="The Lurker With Receipts",
        emoji="🕵️",
        tagline="Posts once a blue moon but watches every single story in seconds",
        description="Infrequent poster holding court silently in the audience.",
    ),
    "the_mystery_box": ArchetypeInfo(
        key="the_mystery_box",
        name="The Mystery Box",
        emoji="🔮",
        tagline="Minimal clues, zero locations, letting curiosity drive engagement",
        description="Leaves followers constantly guessing their origin and destination.",
    ),
    "the_wholesome_menace": ArchetypeInfo(
        key="the_wholesome_menace",
        name="The Wholesome Menace",
        emoji="✨",
        tagline="Pure friendly energy with a hint of playful chaotic flair",
        description="Sweet, warm, engaging, and delightfully unpredictable.",
    ),
}


def calculate_radar_axes(facts: dict[str, Any]) -> RadarScores:
    """Compute the six radar axes [0, 100] deterministically from facts (AI Analysis §3)."""
    # 1. Main Character
    # 0.4*norm(first_person_rate,0,.25) + 0.3*norm(posts_per_week,0,10) + 0.3*(100-norm(mentions_per_post,0,2))
    mc_c1 = norm(facts.get("first_person_rate"), 0.0, 0.25)
    mc_c2 = norm(facts.get("posts_per_week"), 0.0, 10.0)
    mentions_norm = norm(facts.get("mentions_per_post"), 0.0, 2.0)
    mc_c3 = (100.0 - mentions_norm) if mentions_norm is not None else None
    main_character = weighted_sum([(mc_c1, 0.4), (mc_c2, 0.3), (mc_c3, 0.3)]) or 50.0

    # 2. Chaos
    # 0.5*norm(gap_cv,.3,2) + 0.3*norm(emoji_per_caption,0,6) + 0.2*norm(type_entropy,0,1)
    ch_c1 = norm(facts.get("gap_cv"), 0.3, 2.0)
    ch_c2 = norm(facts.get("emoji_per_caption"), 0.0, 6.0)
    ch_c3 = norm(facts.get("type_entropy"), 0.0, 1.0)
    chaos = weighted_sum([(ch_c1, 0.5), (ch_c2, 0.3), (ch_c3, 0.2)]) or 50.0

    # 3. Aesthetic
    # 0.4*hashtag_set_consistency + 0.3*(100-norm(caption_len_cv,.2,1.5)) + 0.3*norm(top3_emoji_share,.2,.9)
    aes_c1 = facts.get("hashtag_set_consistency")
    cap_cv_norm = norm(facts.get("caption_len_cv"), 0.2, 1.5)
    aes_c2 = (100.0 - cap_cv_norm) if cap_cv_norm is not None else None
    aes_c3 = norm(facts.get("top3_emoji_share"), 0.2, 0.9)
    aesthetic = weighted_sum([(aes_c1, 0.4), (aes_c2, 0.3), (aes_c3, 0.3)]) or 50.0

    # 4. Consistency
    # 0.6*(100-norm(gap_cv,.2,2)) + 0.4*norm(posts_last_30d,0,12)
    gap_norm = norm(facts.get("gap_cv"), 0.2, 2.0)
    con_c1 = (100.0 - gap_norm) if gap_norm is not None else None
    con_c2 = norm(facts.get("posts_last_30d"), 0.0, 12.0)
    consistency = weighted_sum([(con_c1, 0.6), (con_c2, 0.4)]) or 50.0

    # 5. Hype
    # 0.5*norm(like_to_follower,.005,.15) + 0.3*norm(comment_to_like,0,.1) + 0.2*norm(exclamation_rate,0,2)
    hyp_c1 = norm(facts.get("like_to_follower_ratio"), 0.005, 0.15)
    hyp_c2 = norm(facts.get("comment_to_like_ratio"), 0.0, 0.1)
    hyp_c3 = norm(facts.get("exclamation_rate"), 0.0, 2.0)
    hype = weighted_sum([(hyp_c1, 0.5), (hyp_c2, 0.3), (hyp_c3, 0.2)]) or 50.0

    # 6. Mystery
    # 100 - (0.35*norm(bio_len,0,150) + 0.35*norm(avg_caption_len,0,200) + 0.30*norm(location_share,0,.6))
    mys_c1 = norm(facts.get("bio_len"), 0.0, 150.0)
    mys_c2 = norm(facts.get("avg_caption_len"), 0.0, 200.0)
    mys_c3 = norm(facts.get("location_share"), 0.0, 0.6)
    openness = weighted_sum([(mys_c1, 0.35), (mys_c2, 0.35), (mys_c3, 0.30)]) or 50.0
    mystery = 100.0 - openness

    return RadarScores(
        main_character=clamp(main_character, 0.0, 100.0),
        chaos=clamp(chaos, 0.0, 100.0),
        aesthetic=clamp(aesthetic, 0.0, 100.0),
        consistency=clamp(consistency, 0.0, 100.0),
        hype=clamp(hype, 0.0, 100.0),
        mystery=clamp(mystery, 0.0, 100.0),
    )


def calculate_vibe_score(radar: RadarScores) -> int:
    """Calculate overall vibe score (0 to 100) combining radar axes."""
    # 0.25*aesthetic + 0.25*consistency + 0.20*hype + 0.15*main_character + 0.15*(100 - abs(chaos-50)*2)
    chaos_penalty = abs(radar.chaos - 50.0) * 2.0
    balanced_chaos = clamp(100.0 - chaos_penalty, 0.0, 100.0)

    score = (
        0.25 * radar.aesthetic
        + 0.25 * radar.consistency
        + 0.20 * radar.hype
        + 0.15 * radar.main_character
        + 0.15 * balanced_chaos
    )
    return int(round(clamp(score, 0.0, 100.0)))


def determine_archetype(facts: dict[str, Any], radar: RadarScores) -> ArchetypeInfo:
    """Determine profile archetype using deterministic 12-item decision tree (first match wins)."""
    # 1. The Main Character: main_character >= 70
    if radar.main_character >= 70.0:
        return ARCHETYPE_REGISTRY["the_main_character"]

    # 2. The Chaos Gremlin: chaos >= 70
    if radar.chaos >= 70.0:
        return ARCHETYPE_REGISTRY["the_chaos_gremlin"]

    # 3. The Hashtag Hoarder: hashtags_per_post >= 10
    if (facts.get("hashtags_per_post") or 0.0) >= 10.0:
        return ARCHETYPE_REGISTRY["the_hashtag_hoarder"]

    # 4. The Caption Novelist: avg_caption_len >= 180
    if (facts.get("avg_caption_len") or 0.0) >= 180.0:
        return ARCHETYPE_REGISTRY["the_caption_novelist"]

    # 5. The One-Emoji Philosopher: avg_caption_len <= 25 and emoji_per_caption <= 1.5
    avg_cap = facts.get("avg_caption_len")
    emoji_rate = facts.get("emoji_per_caption")
    if (
        avg_cap is not None
        and emoji_rate is not None
        and 0.0 < avg_cap <= 25.0
        and emoji_rate <= 1.5
        and (facts.get("posts_count") or 0) > 0
    ):
        return ARCHETYPE_REGISTRY["the_one_emoji_philosopher"]

    # 6. The Reel Addict: reel share >= 60%
    if (facts.get("reel_share") or 0.0) >= 0.60:
        return ARCHETYPE_REGISTRY["the_reel_addict"]

    # 7. The Photo Dump Poet: carousel share >= 50%
    if (facts.get("carousel_share") or 0.0) >= 0.50:
        return ARCHETYPE_REGISTRY["the_photo_dump_poet"]

    # 8. The Aesthetic Overthinker: aesthetic >= 70
    if radar.aesthetic >= 70.0:
        return ARCHETYPE_REGISTRY["the_aesthetic_overthinker"]

    # 9. The Consistency Machine: consistency >= 75
    if radar.consistency >= 75.0:
        return ARCHETYPE_REGISTRY["the_consistency_machine"]

    # 10. The Lurker With Receipts: posts_per_week <= 0.5
    posts_pw = facts.get("posts_per_week")
    if posts_pw is not None and posts_pw <= 0.5 and (facts.get("posts_count") or 0) > 0:
        return ARCHETYPE_REGISTRY["the_lurker_with_receipts"]

    # 11. The Mystery Box: mystery >= 70
    if radar.mystery >= 70.0:
        return ARCHETYPE_REGISTRY["the_mystery_box"]

    # 12. The Wholesome Menace: default
    return ARCHETYPE_REGISTRY["the_wholesome_menace"]
