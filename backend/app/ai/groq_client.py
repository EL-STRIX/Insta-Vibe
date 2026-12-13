"""Groq API client wrapper with JSON mode, retries, backoff, and mock support (AI Analysis §5)."""

from __future__ import annotations

import json
import logging
import random
import threading
import time
from dataclasses import dataclass
from typing import Any

from backend.app.core.config import Settings, get_settings
from backend.app.core.exceptions import AIUnavailableException

logger = logging.getLogger("instavibe.ai.groq")


@dataclass
class GroqResponse:
    content: str
    parsed_json: dict[str, Any]
    model_name: str
    token_usage: dict[str, int]
    latency_ms: int


class GroqClient:
    """Wrapper around Groq SDK with JSON mode, timeouts, retries, and local mock fallback."""

    _semaphore: threading.Semaphore | None = None

    def __init__(self, settings: Settings | None = None):
        self.settings = settings or get_settings()
        self.api_key = self.settings.GROQ_API_KEY
        if GroqClient._semaphore is None:
            # Concurrency limit for free tier
            GroqClient._semaphore = threading.Semaphore(3)

    def _call_mock_groq(
        self,
        system_prompt: str,
        user_message: str,
        temperature: float,
        model_name: str,
    ) -> GroqResponse:
        """Deterministic mock response for offline CI, testing, and evaluation."""
        start_time = time.perf_counter()

        # Parse user message to extract details if available
        dossier_data: dict[str, Any] = {}
        try:
            if "<profile_data>" in user_message and "</profile_data>" in user_message:
                raw_json = (
                    user_message.split("<profile_data>")[1].split("</profile_data>")[0].strip()
                )
                dossier_data = json.loads(raw_json)
            for tag in (
                "facts",
                "scores",
                "archetype",
                "radar",
                "baseline_scores",
                "analysis",
                "topics_available",
            ):
                open_t, close_t = f"<{tag}>", f"</{tag}>"
                if open_t in user_message and close_t in user_message:
                    raw = user_message.split(open_t)[1].split(close_t)[0].strip()
                    try:
                        dossier_data[tag] = json.loads(raw)
                    except Exception:
                        pass
        except Exception:
            pass

        # Check prompt type
        if "produce the `analysis` JSON" in system_prompt or "InstaVibe Analyst" in system_prompt:
            # Generate synthetic analysis
            mock_data = {
                "profile_type": {
                    "label": "personal creator",
                    "confidence": "medium",
                    "evidence": ["metric:content_mix", "post:P01"],
                },
                "niche": {
                    "primary": "street and lifestyle photography",
                    "secondary": ["urban exploration"],
                    "evidence": ["metric:top_hashtags", "post:P01"],
                },
                "audience": {
                    "summary": "Engaged visual culture enthusiasts.",
                    "interaction_quality": "medium",
                    "evidence": ["metric:engagement_rate"],
                },
                "content": {
                    "themes": [
                        {"name": "street aesthetic", "weight": "high", "evidence": ["post:P01"]},
                        {"name": "city lifestyle", "weight": "medium", "evidence": ["post:P02"]},
                    ],
                    "caption_style": "minimal one-line reflections",
                    "formats": "mixed stills and carousels",
                    "best_pattern": "golden light with local geotag",
                    "weak_pattern": "generic sunset shots with no caption context",
                },
                "branding": {
                    "identity": "ambient urban visualist",
                    "coherence": "high",
                    "evidence": ["post:P01", "post:P02"],
                },
                "bio_review": {
                    "clarity": "clear theme and location",
                    "has_call_to_action": True,
                    "issues": ["missing external gallery link"],
                    "evidence": ["metric:bio_length"],
                },
                "hashtag_review": {
                    "summary": "11.4 hashtags per post with high generic share",
                    "generic_share": "high",
                    "evidence": ["metric:hashtags_per_post"],
                },
                "engagement_review": {
                    "vs_size_band": "typical",
                    "notes": ["estimated 2.7% engagement aligns with size band"],
                    "is_estimate": True,
                    "evidence": ["metric:engagement_rate"],
                },
                "strengths": [
                    {
                        "text": "Disciplined posting frequency of 3.1 posts per week.",
                        "evidence": ["metric:posts_per_week"],
                    },
                    {
                        "text": "Distinct and recognizable visual palette across 20 of 24 posts.",
                        "evidence": ["post:P01", "post:P02"],
                    },
                ],
                "weaknesses": [
                    {
                        "text": "Heavy reliance on generic hashtags diluting niche community discovery.",
                        "evidence": ["metric:hashtags_per_post"],
                    },
                    {
                        "text": "Brief captions offer limited hooks for comment conversations.",
                        "evidence": ["metric:avg_caption_len"],
                    },
                ],
                "score_adjustments": [
                    {
                        "category": "hashtags",
                        "delta": -10,
                        "reason": "Overuse of high-competition generic tags",
                        "evidence": ["metric:hashtags_per_post"],
                    },
                    {
                        "category": "branding",
                        "delta": 8,
                        "reason": "Strong aesthetic continuity throughout posts",
                        "evidence": ["post:P01", "post:P02"],
                    },
                ],
                "limitations": ["Based on 24 public sampled posts."],
            }
            content_str = json.dumps(mock_data)

        elif "Gen-Z group-chat bestie" in system_prompt or "InstaVibe" in system_prompt:
            from backend.app.ai.templates.composer import compose_template_report

            mock_data = compose_template_report(dossier_data, tone="medium")
            mock_data["meta"]["provider"] = "groq"
            mock_data["meta"]["model"] = model_name
            mock_data["meta"]["fallback"] = False
            content_str = json.dumps(mock_data)

        elif "social media coach" in system_prompt or "Profile Review" in system_prompt:
            from backend.app.ai.templates.composer import compose_template_review

            mock_data = compose_template_review(dossier_data)
            mock_data["meta"]["provider"] = "groq"
            mock_data["meta"]["model"] = model_name
            mock_data["meta"]["fallback"] = False
            content_str = json.dumps(mock_data)

        else:
            content_str = json.dumps({"status": "ok", "message": "mock response"})

        latency_ms = int((time.perf_counter() - start_time) * 1000)
        return GroqResponse(
            content=content_str,
            parsed_json=json.loads(content_str),
            model_name=model_name,
            token_usage={"prompt_tokens": 1200, "completion_tokens": 800, "total_tokens": 2000},
            latency_ms=max(10, latency_ms),
        )

    def complete(
        self,
        system_prompt: str,
        user_message: str,
        temperature: float = 0.5,
        max_tokens: int = 2500,
        model_name: str | None = None,
    ) -> GroqResponse:
        """Execute chat completion with JSON mode, retries, and token usage tracking."""
        selected_model = model_name or self.settings.GROQ_MODEL

        # Offline / testing / demo without API key -> mock response
        if (
            self.settings.APP_ENV == "testing"
            or not self.api_key
            or self.api_key.startswith("mock_")
        ):
            return self._call_mock_groq(
                system_prompt=system_prompt,
                user_message=user_message,
                temperature=temperature,
                model_name=selected_model,
            )

        # Real Groq execution
        from groq import Groq

        client = Groq(
            api_key=self.api_key,
            timeout=self.settings.AI_CALL_TIMEOUT_SECONDS,
            max_retries=0,
        )
        max_retries = self.settings.AI_MAX_RETRIES

        use_json_format = True
        for attempt in range(1, max_retries + 1):
            with GroqClient._semaphore:
                start_time = time.perf_counter()
                try:
                    kwargs: dict[str, Any] = {
                        "model": selected_model,
                        "messages": [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": user_message},
                        ],
                        "temperature": temperature,
                        "max_tokens": max_tokens,
                    }
                    if use_json_format:
                        kwargs["response_format"] = {"type": "json_object"}
                    resp = client.chat.completions.create(**kwargs)
                    latency_ms = int((time.perf_counter() - start_time) * 1000)
                    choice = resp.choices[0]
                    content = (choice.message.content or "{}").strip()
                    if content.startswith("```"):
                        content = content.strip("`").lstrip("json").strip()
                    parsed = json.loads(content)

                    usage = {
                        "prompt_tokens": resp.usage.prompt_tokens if resp.usage else 0,
                        "completion_tokens": resp.usage.completion_tokens if resp.usage else 0,
                        "total_tokens": resp.usage.total_tokens if resp.usage else 0,
                    }

                    return GroqResponse(
                        content=content,
                        parsed_json=parsed,
                        model_name=selected_model,
                        token_usage=usage,
                        latency_ms=latency_ms,
                    )
                except json.JSONDecodeError as err:
                    logger.warning(
                        "Groq output failed JSON decoding on attempt %d: %s", attempt, err
                    )
                    if attempt == max_retries:
                        raise
                except Exception as e:
                    err_msg = str(e).lower()
                    logger.warning("Groq API call error on attempt %d: %s", attempt, e)
                    # Retry once without strict response_format if fallback model rejects json_object
                    if (
                        "json_validate_failed" in err_msg
                        and use_json_format
                        and attempt < max_retries
                    ):
                        use_json_format = False
                        continue
                    # Non-retryable client/schema errors: fail fast without wasting calls/tokens
                    if any(
                        code in err_msg
                        for code in (
                            "400",
                            "401",
                            "403",
                            "invalid_request_error",
                            "json_validate_failed",
                        )
                    ):
                        raise AIUnavailableException(f"Groq API call failed: {e}") from e

                    if "429" in err_msg or "rate limit" in err_msg or "503" in err_msg:
                        import re as _re

                        m_wait = _re.search(r"try again in\s+(\d+(?:\.\d+)?)s", err_msg)
                        wait_s = float(m_wait.group(1)) if m_wait else 0.0
                        # If rate-limit window is >8s or we already retried, fail fast to fallback model
                        if wait_s > 8.0 or attempt >= min(2, max_retries):
                            raise AIUnavailableException(f"Groq rate-limited: {e}") from e
                        backoff = max(wait_s + 0.5, (2**attempt) + random.uniform(0.3, 0.8))
                        time.sleep(min(backoff, 9.0))
                    elif attempt >= max_retries:
                        raise AIUnavailableException(f"Groq API call failed: {e}") from e

        raise AIUnavailableException("Groq API calls exhausted all retry attempts.")

    def generate_json(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.5,
        max_tokens: int = 2500,
        model: str | None = None,
    ) -> tuple[dict[str, Any], dict[str, int]]:
        """Convenience method calling complete and returning (parsed_json, token_usage)."""
        resp = self.complete(
            system_prompt=system_prompt,
            user_message=user_prompt,
            temperature=temperature,
            max_tokens=max_tokens,
            model_name=model,
        )
        return resp.parsed_json, resp.token_usage
