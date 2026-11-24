"""Pass 1: Analyst implementation for Quick scans and batched Full scans (AI Analysis §3, §10)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from backend.app.ai.fallback_analysis import build_fallback_analysis
from backend.app.ai.ladder import execute_ladder, load_prompt
from backend.app.ai.validator import validate_analysis
from backend.app.core.config import get_settings

settings = get_settings()

EXAMPLES_DIR = Path(__file__).resolve().parent / "prompts" / "examples"


def load_few_shot(filename: str, output_key: str = "analysis") -> str:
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


def run_analyst_pass(
    dossier: dict[str, Any],
    depth: str = "quick",
    groq_client: Any = None,
    saved_batch_stages: list[dict[str, Any]] | None = None,
    batch_saver_cb: Any = None,
) -> tuple[dict[str, Any], int, dict[str, int], float]:
    """Execute Pass 1: Analyst pass.

    Returns:
        (analysis_dict, ladder_level, token_usage, latency)
    """
    system_prompt = load_prompt("analyst.txt")
    few_shot = load_few_shot("analyst_examples.json")
    if few_shot:
        system_prompt += f"\n\nFew-shot examples for guidance:\n{few_shot}"

    posts = dossier.get("posts", [])
    batch_size = settings.AI_BATCH_SIZE

    # Full scan with more than AI_BATCH_SIZE posts: run batched pass
    if depth == "full" and len(posts) > batch_size:
        batch_notes_list = list(saved_batch_stages or [])
        num_batches = (len(posts) + batch_size - 1) // batch_size
        batch_system_prompt = load_prompt("analyst_batch.txt")
        total_tokens = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}

        # Run or resume batches
        for b_idx in range(len(batch_notes_list), num_batches):
            b_posts = posts[b_idx * batch_size : (b_idx + 1) * batch_size]
            b_user_prompt = (
                f"<batch_meta>\nBatch: {b_idx + 1} of {num_batches}\n</batch_meta>\n"
                f"<batch_posts>\n{json.dumps(b_posts, indent=2)}\n</batch_posts>"
            )
            try:
                b_data, b_usage = groq_client.generate_json(
                    system_prompt=batch_system_prompt,
                    user_prompt=b_user_prompt,
                    model=settings.GROQ_MODEL,
                    temperature=0.3,
                    max_tokens=800,
                )
                for k in total_tokens:
                    total_tokens[k] += b_usage.get(k, 0)
                b_data["batch_no"] = b_idx
                batch_notes_list.append(b_data)
                if batch_saver_cb:
                    batch_saver_cb(b_idx, b_data)
            except Exception:
                # If a batch fails, continue with fallback notes
                fallback_note = {
                    "batch_no": b_idx,
                    "themes": ["Lifestyle"],
                    "caption_patterns": "Standard captions",
                    "standout_posts": [],
                    "weak_posts": [],
                    "notes": "Batch processed via fallback.",
                }
                batch_notes_list.append(fallback_note)
                if batch_saver_cb:
                    batch_saver_cb(b_idx, fallback_note)

        # Synthesis call with combined batch notes
        synth_user_prompt = (
            f"<profile_data>\n{json.dumps(dossier, indent=2)}\n</profile_data>\n\n"
            f"<batch_notes_synthesis>\n{json.dumps(batch_notes_list, indent=2)}\n</batch_notes_synthesis>\n\n"
            "Produce the final comprehensive analysis JSON."
        )

        analysis, level, usage, latency = execute_ladder(
            pass_name="analyst",
            system_prompt=system_prompt,
            user_prompt=synth_user_prompt,
            dossier=dossier,
            groq_client=groq_client,
            validator_fn=validate_analysis,
            fallback_fn=lambda: build_fallback_analysis(dossier),
            temperature=0.3,
            max_tokens=settings.AI_MAX_OUTPUT_TOKENS_ANALYST,
        )
        for k in total_tokens:
            total_tokens[k] += usage.get(k, 0)
        return analysis, level, total_tokens, latency

    # Quick scan (or full with <= batch_size posts): exactly 1 Analyst call through ladder
    user_prompt = (
        f"<profile_data>\n{json.dumps(dossier, indent=2)}\n</profile_data>\n\n"
        "Produce the final comprehensive analysis JSON."
    )

    return execute_ladder(
        pass_name="analyst",
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        dossier=dossier,
        groq_client=groq_client,
        validator_fn=validate_analysis,
        fallback_fn=lambda: build_fallback_analysis(dossier),
        temperature=0.3,
        max_tokens=settings.AI_MAX_OUTPUT_TOKENS_ANALYST,
    )
