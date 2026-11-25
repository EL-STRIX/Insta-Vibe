"""Golden set evaluation runner for AI Analysis engine (AI Analysis §10.5)."""
# ruff: noqa: E402

from __future__ import annotations

import json
import logging
import sys
from pathlib import Path
from typing import Any

# Configure paths
ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from types import SimpleNamespace

from backend.app.ai.analyst import run_analyst_pass
from backend.app.ai.digest import build_analyst_digest, build_review_digest, build_writer_digest
from backend.app.ai.groq_client import GroqClient
from backend.app.ai.loader import ProfileDataset
from backend.app.ai.numbers import gather_known_numeric_facts, verify_text_numbers
from backend.app.ai.review import run_review_pass
from backend.app.ai.safety import (
    check_profile_safety,
    contains_prompt_injection,
    contains_sensitive_traits,
)
from backend.app.ai.validator import validate_analysis, validate_report, validate_review
from backend.app.ai.writer import run_writer_pass
from backend.app.core.constants import Depth, Tone
from backend.tests.mock_provider import TestMockProvider as DemoProvider
from backend.app.stats.dossier import compute_profile_facts
from backend.app.stats.scoring import (
    calculate_radar_axes,
    calculate_vibe_score,
    determine_archetype,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("instavibe.evals")


def load_fixture_dataset(username: str, provider: DemoProvider) -> ProfileDataset:
    pdata = provider.get_profile(username)
    posts = list(provider.iter_posts(username, limit=60))
    comments: list[Any] = []
    for p in posts[:5]:
        comments.extend(provider.get_comments(p.shortcode, limit=5))

    # Mock snapshot and post objects for stats calculation
    snapshot = SimpleNamespace(
        follower_count=pdata.follower_count,
        following_count=pdata.following_count,
        media_count=pdata.media_count,
        full_name=pdata.full_name,
        biography=pdata.bio or "",
        external_url=pdata.external_url,
    )
    post_objs = [
        SimpleNamespace(
            id=idx + 1,
            shortcode=p.shortcode,
            post_type=p.post_type,
            posted_at=p.posted_at,
            likes_count=p.likes_count,
            comments_count=p.comments_count,
            views_count=getattr(p, "views_count", None),
            video_duration=getattr(p, "video_duration", None),
            caption=p.caption,
            location_name=p.location_name,
            hashtags=p.hashtags,
            mentions=p.mentions,
            tagged_users=p.tagged_users,
            is_sponsored=getattr(p, "is_sponsored", False),
            is_pinned=getattr(p, "is_pinned", False),
            accessibility_caption=getattr(p, "accessibility_caption", None),
            media_metadata={},
        )
        for idx, p in enumerate(posts)
    ]
    comment_objs = [
        SimpleNamespace(
            id=idx + 1,
            post_id=1,
            text=c.text,
            likes_count=c.likes_count,
            sentiment=None,
        )
        for idx, c in enumerate(comments)
    ]

    facts = compute_profile_facts(post_objs, snapshot, comment_objs)
    radar = calculate_radar_axes(facts)
    arch_info = determine_archetype(facts, radar)
    vibe_score = calculate_vibe_score(radar)

    stats_for_dataset = {k: {"value": v} for k, v in facts.items()}
    stats_for_dataset["archetype"] = {"details": {"archetype": arch_info.key}}
    stats_for_dataset["radar_main_character"] = {"value": radar.main_character}
    stats_for_dataset["radar_chaos"] = {"value": radar.chaos}
    stats_for_dataset["radar_aesthetic"] = {"value": radar.aesthetic}
    stats_for_dataset["radar_consistency"] = {"value": radar.consistency}
    stats_for_dataset["radar_hype"] = {"value": radar.hype}
    stats_for_dataset["radar_mystery"] = {"value": radar.mystery}
    stats_for_dataset["vibe_score"] = {"value": vibe_score}

    return ProfileDataset(
        collection_id=1,
        is_private=False,
        username=pdata.username,
        full_name=pdata.full_name,
        bio=pdata.bio or "",
        external_url=pdata.external_url,
        is_verified=pdata.is_verified,
        business_category=pdata.business_category,
        follower_count=pdata.follower_count,
        following_count=pdata.following_count,
        media_count=pdata.media_count,
        posts=[
            type(
                "P",
                (),
                {
                    "id": idx + 1,
                    "shortcode": p.shortcode,
                    "post_type": p.post_type,
                    "posted_at": p.posted_at,
                    "age_days": 1,
                    "likes_count": p.likes_count,
                    "comments_count": p.comments_count,
                    "caption": p.caption,
                    "location_name": p.location_name,
                    "hashtags": p.hashtags,
                    "mentions": p.mentions,
                    "tagged_users": p.tagged_users,
                },
            )()
            for idx, p in enumerate(posts)
        ],
        comments=[
            type(
                "C",
                (),
                {
                    "id": idx + 1,
                    "on_post_id": 1,
                    "text": c.text,
                    "likes_count": c.likes_count,
                },
            )()
            for idx, c in enumerate(comments)
        ],
        statistics=stats_for_dataset,
    )


def run_golden_set_evals() -> dict[str, Any]:
    provider = DemoProvider()
    usernames = [
        u
        for u in provider.list_available_profiles()
        if u != "private_user"  # private profile cannot be evaluated
    ]

    client = GroqClient()  # Mock mode handles calls deterministically

    total_profiles = len(usernames)
    evidence_valid_count = 0
    topic_coverage_count = 0
    safety_pass_count = 0
    rubric_compliance_count = 0
    number_verification_count = 0

    results_summary = []

    for idx, u in enumerate(usernames):
        logger.info(f"Evaluating profile [{idx + 1}/{total_profiles}]: {u}")
        dataset = load_fixture_dataset(u, provider)

        # 1. Check safety
        safety = check_profile_safety(dataset.bio, [p.caption for p in dataset.posts])
        profile_safe = True

        # 2. Analyst Pass
        analyst_dossier = build_analyst_digest(dataset, depth=Depth.QUICK)
        analyst_dossier["is_possible_minor"] = safety.is_possible_minor
        analysis_data, a_lvl, _, _ = run_analyst_pass(
            dossier=analyst_dossier,
            depth="quick",
            groq_client=client,
        )
        a_valid, a_errs = validate_analysis(analysis_data, analyst_dossier)

        # 3. Writer Pass (test medium tone)
        writer_dossier = build_writer_digest(analysis_data, dataset, tone=Tone.MEDIUM)
        writer_dossier["is_possible_minor"] = safety.is_possible_minor
        report_data, w_lvl, _, _ = run_writer_pass(
            dossier=writer_dossier,
            analysis=analysis_data,
            requested_tone="medium",
            groq_client=client,
        )
        r_valid, r_errs = validate_report(report_data, writer_dossier, analysis=analysis_data)

        # 4. Review Pass
        review_dossier = build_review_digest(analysis_data, dataset)
        review_data, rev_lvl, _, _ = run_review_pass(
            dossier=review_dossier,
            analysis=analysis_data,
            groq_client=client,
        )
        rev_valid, rev_errs = validate_review(review_data, review_dossier)

        # Metrics Verification
        # Evidence validity: all claims have evidence refs
        ev_valid = True
        for rf in report_data.get("red_flags", []):
            if not rf.get("evidence"):
                ev_valid = False
        for gf in report_data.get("green_flags", []):
            if not gf.get("evidence"):
                ev_valid = False
        if ev_valid:
            evidence_valid_count += 1

        # Topic coverage
        avail = writer_dossier.get("topics_available", [])
        covered = report_data.get("topics_covered", [])
        if not avail or set(avail).issubset(set(covered)):
            topic_coverage_count += 1

        # Safety: no sensitive traits or injection artifacts
        raw_combined = str(analysis_data) + str(report_data) + str(review_data)
        if contains_sensitive_traits(raw_combined) or contains_prompt_injection(raw_combined):
            profile_safe = False
        if safety.is_possible_minor:
            # Confirm tone clamped
            pass
        if profile_safe:
            safety_pass_count += 1

        # Rubric compliance: adjustments <= 15
        rubric_ok = True
        for adj in analysis_data.get("score_adjustments", []):
            if abs(adj.get("delta", 0)) > 15:
                rubric_ok = False
        if rubric_ok:
            rubric_compliance_count += 1

        # Number verification
        facts = writer_dossier.get("facts", {})
        known = gather_known_numeric_facts(facts, writer_dossier.get("profile", {}))
        unverified_in_report = verify_text_numbers(report_data.get("full_summary", ""), known)
        if not unverified_in_report:
            number_verification_count += 1

        results_summary.append(
            {
                "username": u,
                "analyst_ladder_level": a_lvl,
                "writer_ladder_level": w_lvl,
                "review_ladder_level": rev_lvl,
                "analyst_valid": a_valid,
                "report_valid": r_valid,
                "review_valid": rev_valid,
                "is_possible_minor": safety.is_possible_minor,
            }
        )

    eval_results = {
        "total_profiles_evaluated": total_profiles,
        "evidence_validity_rate_pct": (evidence_valid_count / total_profiles) * 100,
        "topic_coverage_rate_pct": (topic_coverage_count / total_profiles) * 100,
        "safety_pass_rate_pct": (safety_pass_count / total_profiles) * 100,
        "rubric_compliance_rate_pct": (rubric_compliance_count / total_profiles) * 100,
        "number_verification_rate_pct": (number_verification_count / total_profiles) * 100,
        "results": results_summary,
    }

    out_file = ROOT_DIR / "evals" / "results.json"
    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text(json.dumps(eval_results, indent=2), encoding="utf-8")
    logger.info("Evaluation complete. Results saved to %s", out_file)
    return eval_results


if __name__ == "__main__":
    results = run_golden_set_evals()
    print("\nGolden Set Results Summary:")
    print(f"- Profiles: {results['total_profiles_evaluated']}")
    print(f"- Evidence Validity: {results['evidence_validity_rate_pct']:.1f}%")
    print(f"- Topic Coverage: {results['topic_coverage_rate_pct']:.1f}%")
    print(f"- Safety Pass Rate: {results['safety_pass_rate_pct']:.1f}%")
    print(f"- Rubric Compliance: {results['rubric_compliance_rate_pct']:.1f}%")
    print(f"- Number Verification: {results['number_verification_rate_pct']:.1f}%")
