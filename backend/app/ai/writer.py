"""Pass 2: Writer implementation for Gen-Z tone vibe check report (AI Analysis §3, §10)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from backend.app.ai.ladder import execute_ladder, load_prompt
from backend.app.ai.safety import clamp_tone_for_safety
from backend.app.ai.templates.composer import compose_template_report
from backend.app.ai.validator import validate_report
from backend.app.core.config import get_settings

settings = get_settings()

EXAMPLES_DIR = Path(__file__).resolve().parent / "prompts" / "examples"


def load_few_shot(filename: str, output_key: str = "report") -> str:
    path = EXAMPLES_DIR / filename
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if data:
                item = data[0]
                inp = item.get("input") or item.get("input_summary") or {}
                out = item.get(output_key) or item.get("output") or {}
                return (
                    f"Example Input:\n{json.dumps(inp, separators=(',', ':'))}\n"
                    f"Example Output:\n{json.dumps(out, separators=(',', ':'))}"
                )
        except Exception:
            return ""
    return ""


# Temperature and explicit voice direction by requested tone (AI Analysis §3.2)
TONE_TEMPERATURES = {
    "wholesome": 0.5,
    "medium": 0.6,
    "unhinged": 0.7,
}

TONE_GUIDES = {
    "wholesome": (
        "Soft / Wholesome mode: Act like an affectionate, hype-up best friend. "
        "Keep every roast gentle, warm, and encouraging—celebrate what makes their feed special "
        "with lighthearted teasing and zero harsh burns."
    ),
    "medium": (
        "Medium mode: Sharp, witty Gen-Z group-chat banter. "
        "Balance clever, affectionate teasing about their bio, captions, hashtags, and habits "
        "with genuine appreciation for their aesthetic."
    ),
    "unhinged": (
        "Unhinged mode: Feral, dramatic, zero-chill Gen-Z comedy roast. "
        "Drag their chaotic posting habits, cryptic bio, and hashtag choices with maximum punchy humor—"
        "while staying 100% faithful to real profile facts (no slurs, no personal/appearance attacks)."
    ),
}


def run_writer_pass(
    dossier: dict[str, Any],
    analysis: dict[str, Any],
    requested_tone: str = "medium",
    groq_client: Any = None,
) -> tuple[dict[str, Any], int, dict[str, int], float]:
    """Execute Pass 2: Writer pass.

    Returns:
        (report_dict, ladder_level, token_usage, latency)
    """
    system_prompt = load_prompt("writer.txt")
    few_shot = load_few_shot("writer_examples.json")
    if few_shot:
        system_prompt += f"\n\nFew-shot examples for guidance:\n{few_shot}"

    # Safety clamp: if user is possibly minor, clamp 'unhinged' to 'wholesome' or 'medium'
    is_possible_minor = dossier.get("is_possible_minor", False)
    effective_tone = clamp_tone_for_safety(requested_tone, is_possible_minor=is_possible_minor)
    temperature = TONE_TEMPERATURES.get(effective_tone, 0.6)

    facts = dossier.get("facts", {})
    scores = dossier.get("scores", {})
    raw_arch = dossier.get("archetype", {})
    archetype = {
        "key": raw_arch.get("key", "the_main_character"),
        "name": raw_arch.get("name", "The Main Character"),
        "aura": raw_arch.get("aura", "dusk-violet"),
    }
    radar = dossier.get("radar", {})
    prof_raw = dossier.get("profile", {})
    profile_ctx = {
        "username": prof_raw.get("username", "creator"),
        "full_name": prof_raw.get("full_name"),
        "bio": prof_raw.get("bio"),
        "category": prof_raw.get("category"),
        "verified": prof_raw.get("verified", False),
        "bio_link_titles": prof_raw.get("bio_link_titles", []),
        "threads_connected": prof_raw.get("threads_connected", False),
        "has_public_story": prof_raw.get("has_public_story", False),
        "pronouns": prof_raw.get("pronouns", []),
    }
    handle = profile_ctx["username"] or "creator"
    posts_sample = dossier.get("posts", [])[:10]
    raw_tags = dossier.get("top_hashtags", [])[:8]
    top_hashtags = [
        (
            f"#{t.lstrip('#')}"
            if isinstance(t, str)
            else (
                {**t, "tag": f"#{str(t.get('tag', '')).lstrip('#')}"}
                if isinstance(t, dict) and "tag" in t
                else t
            )
        )
        for t in raw_tags
    ]
    top_emojis = dossier.get("top_emojis", [])[:8]
    locations = dossier.get("locations", [])[:5]
    comments_sample = dossier.get("comments_sample", [])[:5]
    topics_available = dossier.get("topics_available", ["rhythm", "captions", "hashtags", "limits"])

    user_prompt = (
        f"<handle>@{handle}</handle>\n\n"
        f"<profile>\n{json.dumps(profile_ctx, separators=(',', ':'), ensure_ascii=False)}\n</profile>\n\n"
        f"<analysis>\n{json.dumps(analysis, separators=(',', ':'), ensure_ascii=False)}\n</analysis>\n\n"
        f"<facts>\n{json.dumps(facts, separators=(',', ':'))}\n</facts>\n\n"
        f"<posts_sample>\n{json.dumps(posts_sample, separators=(',', ':'), ensure_ascii=False)}\n</posts_sample>\n\n"
        f"<top_hashtags>\n{json.dumps(top_hashtags, separators=(',', ':'), ensure_ascii=False)}\n</top_hashtags>\n\n"
        f"<top_emojis>\n{json.dumps(top_emojis, separators=(',', ':'), ensure_ascii=False)}\n</top_emojis>\n\n"
        f"<locations>\n{json.dumps(locations, separators=(',', ':'), ensure_ascii=False)}\n</locations>\n\n"
        f"<comments_sample>\n{json.dumps(comments_sample, separators=(',', ':'), ensure_ascii=False)}\n</comments_sample>\n\n"
        f"<scores>\n{json.dumps(scores, separators=(',', ':'))}\n</scores>\n\n"
        f"<archetype>\n{json.dumps(archetype, separators=(',', ':'))}\n</archetype>\n\n"
        f"<radar>\n{json.dumps(radar, separators=(',', ':'))}\n</radar>\n\n"
        f"<tone>{effective_tone}</tone>\n\n"
        f"<tone_guide>{TONE_GUIDES.get(effective_tone, TONE_GUIDES['medium'])}</tone_guide>\n\n"
        f"<topics_available>{json.dumps(topics_available)}</topics_available>\n\n"
        "Generate the vibe report JSON matching the schema and rules."
    )

    return execute_ladder(
        pass_name="writer",
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        dossier=dossier,
        groq_client=groq_client,
        validator_fn=validate_report,
        fallback_fn=lambda: compose_template_report(dossier, tone=effective_tone),
        temperature=temperature,
        max_tokens=settings.AI_MAX_OUTPUT_TOKENS_WRITER,
        analysis_for_validation=analysis,
    )
