"""Six-level repair ladder and section merging for AI generation passes (AI Analysis §7, §8)."""

from __future__ import annotations

import json
import logging
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from backend.app.core.config import get_settings

settings = get_settings()

logger = logging.getLogger(__name__)

PROMPTS_DIR = Path(__file__).resolve().parent / "prompts"


def load_prompt(name: str) -> str:
    path = PROMPTS_DIR / name
    if path.exists():
        return path.read_text(encoding="utf-8")
    return ""


def execute_ladder(
    pass_name: str,
    system_prompt: str,
    user_prompt: str,
    dossier: dict[str, Any],
    groq_client: Any,
    validator_fn: Callable[..., tuple[bool, list[str]]],
    fallback_fn: Callable[[], dict[str, Any]],
    temperature: float = 0.5,
    max_tokens: int = 2500,
    analysis_for_validation: dict[str, Any] | None = None,
    max_level: int = 6,
) -> tuple[dict[str, Any], int, dict[str, int], float]:
    """Execute the 6-level repair ladder.

    Returns:
        (result_data, ladder_level_reached, aggregated_token_usage, elapsed_seconds)
    """
    start_time = time.time()
    total_tokens = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}
    last_candidate: dict[str, Any] | None = None
    last_errors: list[str] = []

    def validate_candidate(cand: dict[str, Any]) -> tuple[bool, list[str]]:
        if pass_name == "writer":
            return validator_fn(cand, dossier, analysis=analysis_for_validation)
        return validator_fn(cand, dossier)

    def record_usage(usage: dict[str, int]) -> None:
        for k in ("prompt_tokens", "completion_tokens", "total_tokens"):
            total_tokens[k] += usage.get(k, 0)

    # =========================================================================
    # Level 1: Primary Call
    # =========================================================================
    try:
        data, usage = groq_client.generate_json(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            model=settings.GROQ_MODEL,
            temperature=temperature,
            max_tokens=max_tokens,
        )
        record_usage(usage)
        last_candidate = data
        is_valid, errors = validate_candidate(data)
        if is_valid:
            return data, 1, total_tokens, time.time() - start_time
        last_errors = errors
        logger.warning(
            f"[{pass_name}] Level 1 validation failed with {len(errors)} errors: {errors[:2]}"
        )
    except Exception as exc:
        logger.warning(f"[{pass_name}] Level 1 call failed: {exc}")
        last_errors = [f"Execution error: {exc}"]

    if max_level <= 1:
        fb = fallback_fn()
        return fb, 6, total_tokens, time.time() - start_time

    # =========================================================================
    # Level 2: Repair Call with Validation Error Feedback
    # =========================================================================
    repair_prompt = load_prompt("repair.txt")
    if last_candidate and repair_prompt:
        try:
            error_list_str = "\n".join(f"- {err}" for err in last_errors)
            repair_user = (
                f"Original Task Prompt:\n{user_prompt}\n\n"
                f"Previous Attempt That Failed:\n{json.dumps(last_candidate, indent=2)}\n\n"
                f"Specific Validation Errors To Fix:\n{error_list_str}\n\n"
                "Fix each error completely. Output ONLY the corrected full JSON."
            )
            data, usage = groq_client.generate_json(
                system_prompt=repair_prompt,
                user_prompt=repair_user,
                model=settings.GROQ_MODEL,
                temperature=max(0.0, temperature - 0.1),
                max_tokens=max_tokens,
            )
            record_usage(usage)
            last_candidate = data
            is_valid, errors = validate_candidate(data)
            if is_valid:
                return data, 2, total_tokens, time.time() - start_time
            last_errors = errors
            logger.warning(f"[{pass_name}] Level 2 repair failed with {len(errors)} errors.")
        except Exception as exc:
            logger.warning(f"[{pass_name}] Level 2 repair call failed: {exc}")
            last_errors.append(f"Level 2 error: {exc}")

    if max_level <= 2:
        fb = fallback_fn()
        return fb, 6, total_tokens, time.time() - start_time

    # =========================================================================
    # Level 3: 60% Budget Retry with Lower Temperature
    # =========================================================================
    try:
        # Trim user prompt to 60% if possible
        trimmed_prompt = (
            user_prompt[: int(len(user_prompt) * 0.6)] if len(user_prompt) > 500 else user_prompt
        )
        data, usage = groq_client.generate_json(
            system_prompt=system_prompt,
            user_prompt=trimmed_prompt,
            model=settings.GROQ_MODEL,
            temperature=max(0.0, temperature - 0.2),
            max_tokens=int(max_tokens * 0.8),
        )
        record_usage(usage)
        last_candidate = data
        is_valid, errors = validate_candidate(data)
        if is_valid:
            return data, 3, total_tokens, time.time() - start_time
        last_errors = errors
        logger.warning(f"[{pass_name}] Level 3 retry failed with {len(errors)} errors.")
    except Exception as exc:
        logger.warning(f"[{pass_name}] Level 3 retry call failed: {exc}")
        last_errors.append(f"Level 3 error: {exc}")

    if max_level <= 3:
        fb = fallback_fn()
        return fb, 6, total_tokens, time.time() - start_time

    # =========================================================================
    # Level 4: Fallback Model
    # =========================================================================
    try:
        fallback_model = settings.GROQ_FALLBACK_MODEL
        if fallback_model and fallback_model != settings.GROQ_MODEL:
            data, usage = groq_client.generate_json(
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                model=fallback_model,
                temperature=temperature,
                max_tokens=max_tokens,
            )
            record_usage(usage)
            last_candidate = data
            is_valid, errors = validate_candidate(data)
            if is_valid:
                return data, 4, total_tokens, time.time() - start_time
            last_errors = errors
            logger.warning(
                f"[{pass_name}] Level 4 fallback model failed with {len(errors)} errors."
            )
    except Exception as exc:
        logger.warning(f"[{pass_name}] Level 4 fallback model call failed: {exc}")
        last_errors.append(f"Level 4 error: {exc}")

    if max_level <= 4:
        fb = fallback_fn()
        return fb, 6, total_tokens, time.time() - start_time

    # =========================================================================
    # Level 5: Section Merge (Keep valid sections, fill invalid from templates)
    # =========================================================================
    fallback_data = fallback_fn()
    if isinstance(last_candidate, dict):
        merged_data = dict(fallback_data)
        merged_sections: list[str] = []
        for key, val in last_candidate.items():
            if key in merged_data:
                # Test substituting this section alone
                test_candidate = dict(merged_data)
                test_candidate[key] = val
                is_valid, _ = validate_candidate(test_candidate)
                if is_valid:
                    merged_data[key] = val
                    merged_sections.append(key)

        is_valid, _ = validate_candidate(merged_data)
        if is_valid:
            if "meta" in merged_data and isinstance(merged_data["meta"], dict):
                merged_data["meta"]["fallback"] = True
                merged_data["meta"]["sections_from_templates"] = [
                    k for k in merged_data if k not in merged_sections
                ]
            return merged_data, 5, total_tokens, time.time() - start_time

    # =========================================================================
    # Level 6: Complete Full Fallback
    # =========================================================================
    final_fallback = fallback_fn()
    if "meta" in final_fallback and isinstance(final_fallback["meta"], dict):
        final_fallback["meta"]["fallback"] = True
        final_fallback["meta"]["sections_from_templates"] = list(final_fallback.keys())
    return final_fallback, 6, total_tokens, time.time() - start_time
