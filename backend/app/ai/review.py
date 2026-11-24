"""Pass 3: On-demand Profile Review implementation (AI Analysis §3.3, §10.3)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from backend.app.ai.ladder import execute_ladder, load_prompt
from backend.app.ai.rubric import compute_overall_rating
from backend.app.ai.templates.composer import compose_template_review
from backend.app.ai.validator import validate_review
from backend.app.core.config import get_settings

settings = get_settings()

EXAMPLES_DIR = Path(__file__).resolve().parent / "prompts" / "examples"


def load_few_shot(filename: str, output_key: str = "review") -> str:
    path = EXAMPLES_DIR / filename
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            formatted = []
            for item in data:
                inp = item.get("input") or item.get("input_summary") or {}
                out = item.get(output_key) or item.get("output") or {}
                formatted.append(
                    f"Example Input:\n{json.dumps(inp, indent=2)}\n"
                    f"Example Output (must match this JSON schema exactly):\n{json.dumps(out, indent=2)}"
                )
            return "\n\n".join(formatted)
        except Exception:
            return ""
    return ""


def run_review_pass(
    dossier: dict[str, Any],
    analysis: dict[str, Any],
    groq_client: Any = None,
) -> tuple[dict[str, Any], int, dict[str, int], float]:
    """Execute On-demand Profile Review pass.

    Returns:
        (review_dict, ladder_level, token_usage, latency)
    """
    system_prompt = load_prompt("review.txt")
    few_shot = load_few_shot("review_examples.json")
    if few_shot:
        system_prompt += f"\n\nFew-shot examples for guidance:\n{few_shot}"

    facts = dossier.get("facts", {})
    scores = dossier.get("scores", {})
    baseline_scores = dossier.get("baseline_scores", {})

    user_prompt = (
        f"<analysis>\n{json.dumps(analysis, indent=2)}\n</analysis>\n\n"
        f"<facts>\n{json.dumps(facts, indent=2)}\n</facts>\n\n"
        f"<scores>\n{json.dumps(scores, indent=2)}\n</scores>\n\n"
        f"<baseline_scores>\n{json.dumps(baseline_scores, indent=2)}\n</baseline_scores>\n\n"
        "Generate the coaching profile review JSON matching the schema and rubric rules."
    )

    review_data, level, tokens, latency = execute_ladder(
        pass_name="review",
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        dossier=dossier,
        groq_client=groq_client,
        validator_fn=validate_review,
        fallback_fn=lambda: compose_template_review(dossier, analysis=analysis),
        temperature=0.3,
        max_tokens=settings.AI_MAX_OUTPUT_TOKENS_REVIEW,
    )

    # Re-enforce deterministic Python overall rating computation
    categories = review_data.get("rating", {}).get("categories", {})
    cat_scores = {k: v.get("score") for k, v in categories.items() if isinstance(v, dict)}
    overall, label = compute_overall_rating(cat_scores)
    if "rating" not in review_data:
        review_data["rating"] = {}
    review_data["rating"]["overall"] = overall
    review_data["rating"]["label"] = label

    return review_data, level, tokens, latency
