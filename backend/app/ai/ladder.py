"""Six-level repair ladder and section merging for AI generation passes (AI Analysis §7, §8)."""

from __future__ import annotations

import json
import logging
import time
from collections.abc import Callable
from functools import lru_cache
from pathlib import Path
from typing import Any

from backend.app.core.config import get_settings

settings = get_settings()

logger = logging.getLogger(__name__)

PROMPTS_DIR = Path(__file__).resolve().parent / "prompts"
EXAMPLES_DIR = PROMPTS_DIR / "examples"


@lru_cache(maxsize=32)
def load_prompt(name: str) -> str:
    path = PROMPTS_DIR / name
    if path.exists():
        return path.read_text(encoding="utf-8")
    return ""


@lru_cache(maxsize=16)
def load_few_shot(filename: str, output_key: str = "output") -> str:
    path = EXAMPLES_DIR / filename
    if not path.exists():
        return ""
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
    except (OSError, json.JSONDecodeError) as exc:
        logger.warning("Failed to load few-shot examples from %s: %s", filename, exc)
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
        if not isinstance(cand, dict):
            return False, ["Model output is not a JSON object"]
        if pass_name == "writer":
            # Auto-hydrate deterministic fields from dossier if omitted or incomplete
            raw_radar = dossier.get("radar") or dossier.get("scores", {}).get("radar") or {}
            cand["radar"] = {
                k: int(round((cand.get("radar") or {}).get(k, raw_radar.get(k, 50))))
                for k in ("main_character", "chaos", "aesthetic", "consistency", "hype", "mystery")
            }

            arch_raw = dossier.get("archetype") or dossier.get("scores", {}).get("archetype")
            arch_key = (
                arch_raw
                if isinstance(arch_raw, str)
                else (
                    (arch_raw.get("key") if isinstance(arch_raw, dict) else None)
                    or "the_main_character"
                )
            )
            from backend.app.stats.scoring import ARCHETYPE_REGISTRY

            reg_arch = ARCHETYPE_REGISTRY.get(arch_key, ARCHETYPE_REGISTRY["the_main_character"])
            cand_arch = cand.get("archetype")
            if not cand_arch or not isinstance(cand_arch, dict):
                cand["archetype"] = {
                    "key": reg_arch.key,
                    "name": reg_arch.name,
                    "tagline": reg_arch.tagline,
                    "alt_taglines": [],
                    "aura": "dusk-violet",
                }
            else:
                cand["archetype"].setdefault("key", reg_arch.key)
                cand["archetype"].setdefault("name", reg_arch.name)
                cand["archetype"].setdefault("tagline", reg_arch.tagline)
                cand["archetype"].setdefault("alt_taglines", [])
                cand["archetype"].setdefault("aura", "dusk-violet")

            if "vibe_score" not in cand or cand["vibe_score"] is None:
                cand["vibe_score"] = int(
                    round(
                        dossier.get("vibe_score") or dossier.get("scores", {}).get("vibe_score", 50)
                    )
                )
            elif isinstance(cand["vibe_score"], (int, float)):
                cand["vibe_score"] = int(round(cand["vibe_score"]))

            if (
                not cand.get("profile_type")
                or not isinstance(cand.get("profile_type"), dict)
                or not cand["profile_type"].get("label")
            ):
                cand["profile_type"] = {
                    "label": (analysis_for_validation or {})
                    .get("profile_type", {})
                    .get("label", "creator"),
                    "niche": (analysis_for_validation or {})
                    .get("niche", {})
                    .get("primary", "general"),
                    "confidence": "high",
                }
            elif not cand["profile_type"].get("niche"):
                cand["profile_type"]["niche"] = (
                    cand["profile_type"].pop("nische", None)
                    or (analysis_for_validation or {}).get("niche", {}).get("primary")
                    or "general"
                )

            if not cand.get("full_summary"):
                cand["full_summary"] = cand.get("tldr") or "Grid vibe analyzed."

            # Enforce topics covered rule
            avail_topics = dossier.get(
                "topics_available", ["rhythm", "captions", "hashtags", "limits"]
            )
            cand["topics_covered"] = list(avail_topics)

            real_handle = str(dossier.get("profile", {}).get("username") or "").lstrip("@")
            import re

            def _clean_text(text: Any, fix_lead: bool = False) -> Any:
                if not isinstance(text, str) or not text:
                    return text
                out = re.sub(r"(#[A-Za-z0-9_]{12})[A-Za-z0-9_]{10,}", r"\1...", text)
                if real_handle:
                    out = re.sub(r"@user\b", f"@{real_handle}", out, flags=re.IGNORECASE)
                    if fix_lead:
                        out = re.sub(r"^@[A-Za-z0-9_.]+", f"@{real_handle}", out)
                        out = re.sub(
                            r"^[A-Za-z0-9_.]+(?=\s+(?:curates|operates|runs|brings|keeps|posts|drops|blends|is|has|creates|shares)\b)",
                            f"@{real_handle}",
                            out,
                        )
                return out

            for key_field in ("tldr", "full_summary"):
                cand[key_field] = _clean_text(cand.get(key_field), fix_lead=True)
            if isinstance(cand.get("archetype"), dict):
                raw_tl = str(cand["archetype"].get("tagline") or "")
                cleaned_tl = re.sub(
                    r"\b(?:in a |with |over )?\d[\d,]*[- ]?(?:post|posts|follower|followers|following|slide|slides|day|days|week|weeks|month|months|char|chars|character|characters|word|words|tag|tags)\b",
                    "",
                    raw_tl,
                    flags=re.IGNORECASE,
                )
                cleaned_tl = re.sub(r"\s{2,}", " ", cleaned_tl).strip(" ,.-")
                if not cleaned_tl or re.search(r"\d", cleaned_tl):
                    alts = [
                        str(a).strip()
                        for a in (cand["archetype"].get("alt_taglines") or [])
                        if isinstance(a, str) and not re.search(r"\d", a)
                    ]
                    cleaned_tl = alts[0] if alts else "Curated visuals and distinct feed energy."
                cand["archetype"]["tagline"] = cleaned_tl
            for list_field in ("roast_lines", "green_flags", "red_flags"):
                for item in cand.get(list_field) or []:
                    if isinstance(item, dict) and "text" in item:
                        item["text"] = _clean_text(item["text"])
            for q in cand.get("quests") or []:
                if isinstance(q, dict):
                    if "title" in q:
                        q["title"] = _clean_text(q["title"])
                    if "why" in q:
                        q["why"] = _clean_text(q["why"])

            if not cand.get("meta") or not isinstance(cand.get("meta"), dict):
                cand["meta"] = {
                    "provider": "groq",
                    "model": settings.GROQ_MODEL,
                    "prompt_version": settings.PROMPT_VERSION,
                    "schema_version": 2,
                    "fallback": False,
                }
            return validator_fn(cand, dossier, analysis=analysis_for_validation)
        if pass_name == "review":
            # Auto-hydrate deterministic rating & baseline categories
            if not cand.get("profile_type") or not isinstance(cand.get("profile_type"), dict):
                cand["profile_type"] = {
                    "label": dossier.get("profile", {}).get("size_band", "creator"),
                    "confidence": "high",
                }
            if not cand.get("niche") or not isinstance(cand.get("niche"), dict):
                cand["niche"] = {"primary": "general", "secondary": []}
            if not cand.get("meta") or not isinstance(cand.get("meta"), dict):
                cand["meta"] = {
                    "provider": "groq",
                    "model": settings.GROQ_MODEL,
                    "prompt_version": settings.PROMPT_VERSION,
                    "schema_version": 2,
                    "fallback": False,
                }
            rating = cand.setdefault("rating", {})
            cats = rating.setdefault("categories", {})
            baseline_scores = dossier.get("baseline_scores") or dossier.get("scores", {}).get(
                "baseline_category_scores", {}
            )
            for cat_name in (
                "bio",
                "content",
                "consistency",
                "engagement",
                "hashtags",
                "audience_interaction",
                "branding",
            ):
                base_val = int(round(baseline_scores.get(cat_name, 50)))
                if cat_name not in cats or not isinstance(cats[cat_name], dict):
                    cats[cat_name] = {
                        "score": base_val,
                        "baseline": base_val,
                        "reason": f"Baseline performance in {cat_name}.",
                        "evidence": ["profile_metrics"],
                    }
                else:
                    cats[cat_name].setdefault("baseline", base_val)
                    cats[cat_name].setdefault("score", base_val)
                    cats[cat_name].setdefault("reason", f"Evaluation for {cat_name}.")
                    if not cats[cat_name].get("evidence"):
                        cats[cat_name]["evidence"] = ["profile_metrics"]
            return validator_fn(cand, dossier)
        return validator_fn(cand, dossier)

    def record_usage(usage: dict[str, int]) -> None:
        for k in ("prompt_tokens", "completion_tokens", "total_tokens"):
            total_tokens[k] += usage.get(k, 0)

    # =========================================================================
    # Level 1: Primary Call
    # =========================================================================
    primary_unavailable = False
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
        primary_unavailable = True

    if max_level <= 1:
        fb = fallback_fn()
        return fb, 6, total_tokens, time.time() - start_time

    # =========================================================================
    # Level 2: Compact Repair Call (skip if primary model is rate-limited/down)
    # =========================================================================
    repair_prompt = load_prompt("repair.txt")
    if not primary_unavailable and last_candidate and repair_prompt:
        try:
            error_list_str = "\n".join(f"- {err}" for err in last_errors)
            compact_prev = json.dumps(last_candidate, separators=(",", ":"), ensure_ascii=False)
            repair_user = (
                f"Previous JSON That Failed:\n{compact_prev}\n\n"
                f"Specific Validation Errors To Fix:\n{error_list_str}\n\n"
                "Fix ONLY those errors while keeping valid fields intact. Output ONLY the corrected compact JSON."
            )
            data, usage = groq_client.generate_json(
                system_prompt=repair_prompt,
                user_prompt=repair_user,
                model=settings.GROQ_MODEL,
                temperature=max(0.0, temperature - 0.1),
                max_tokens=max_tokens,
            )
            record_usage(usage)
            # If repair model fixed specific fields but omitted existing valid sections, preserve them
            if last_candidate and isinstance(last_candidate, dict) and isinstance(data, dict):
                for k in (
                    "roast_lines",
                    "red_flags",
                    "green_flags",
                    "quests",
                    "plot_twist",
                    "profile_story",
                ):
                    if not data.get(k) and last_candidate.get(k):
                        data[k] = last_candidate[k]
            last_candidate = data
            is_valid, errors = validate_candidate(data)
            if is_valid:
                return data, 2, total_tokens, time.time() - start_time
            last_errors = errors
            logger.warning(
                f"[{pass_name}] Level 2 repair failed with {len(errors)} errors: {errors[:3]}"
            )
        except Exception as exc:
            logger.warning(f"[{pass_name}] Level 2 repair call failed: {exc}")
            last_errors.append(f"Level 2 error: {exc}")
            primary_unavailable = True

    if max_level <= 2:
        fb = fallback_fn()
        return fb, 6, total_tokens, time.time() - start_time

    # =========================================================================
    # Level 3: Clean Trimmed Retry (skip if primary model is rate-limited/down)
    # =========================================================================
    if not primary_unavailable:
        try:
            import re as _re

            trimmed_prompt = _re.sub(
                r"<comments_sample>.*?</comments_sample>\s*",
                "",
                user_prompt,
                flags=_re.DOTALL,
            )
            data, usage = groq_client.generate_json(
                system_prompt=system_prompt,
                user_prompt=trimmed_prompt,
                model=settings.GROQ_MODEL,
                temperature=max(0.0, temperature - 0.2),
                max_tokens=max_tokens,
            )
            record_usage(usage)
            last_candidate = data
            is_valid, errors = validate_candidate(data)
            if is_valid:
                return data, 3, total_tokens, time.time() - start_time
            last_errors = errors
            logger.warning(
                f"[{pass_name}] Level 3 retry failed with {len(errors)} errors: {errors[:3]}"
            )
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
            # If repair model fixed specific fields but omitted existing valid sections, preserve them
            if last_candidate and isinstance(last_candidate, dict) and isinstance(data, dict):
                for k in (
                    "roast_lines",
                    "red_flags",
                    "green_flags",
                    "quests",
                    "plot_twist",
                    "profile_story",
                ):
                    if not data.get(k) and last_candidate.get(k):
                        data[k] = last_candidate[k]
            last_candidate = data
            is_valid, errors = validate_candidate(data)
            if is_valid:
                return data, 4, total_tokens, time.time() - start_time
            last_errors = errors
            logger.warning(
                f"[{pass_name}] Level 4 fallback model failed with {len(errors)} errors: {errors[:3]}"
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
