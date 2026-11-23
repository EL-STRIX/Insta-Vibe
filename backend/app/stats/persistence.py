"""Persistence helper saving computed statistics and scores into the database (Database §6)."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.db.models.statistics import Statistic
from backend.app.stats.scoring import ArchetypeInfo, RadarScores


def save_statistic(
    db: Session,
    collection_id: int,
    metric_key: str,
    value: float | int | Decimal | None,
    sample_size: int | None = None,
    period: str | None = None,
    is_estimate: bool = False,
    details: dict[str, Any] | None = None,
) -> Statistic:
    """Idempotently save or update a row in the statistics table."""
    now = datetime.now(UTC)
    stmt = select(Statistic).where(
        Statistic.collection_id == collection_id,
        Statistic.metric_key == metric_key,
    )
    stat = db.scalars(stmt).first()

    dec_val = None
    if value is not None:
        dec_val = Decimal(str(value))

    if not stat:
        stat = Statistic(
            collection_id=collection_id,
            metric_key=metric_key,
            value=dec_val,
            sample_size=sample_size,
            period=period,
            is_estimate=is_estimate,
            details=details,
            calculated_at=now,
        )
        db.add(stat)
    else:
        stat.value = dec_val
        stat.sample_size = sample_size
        stat.period = period
        stat.is_estimate = is_estimate
        stat.details = details
        stat.calculated_at = now

    db.flush()
    return stat


def save_all_statistics(
    db: Session,
    collection_id: int,
    facts: dict[str, Any],
    radar: RadarScores,
    vibe_score: int,
    archetype: ArchetypeInfo,
    baselines: dict[str, float],
    overall_rating: int,
    overall_label: str,
) -> None:
    """Save the full suite of facts, radar scores, vibe score, baselines, and archetype."""
    n_posts = facts.get("posts_collected", 0)
    period = f"last {n_posts} posts"

    # Radar scores
    for axis, val in radar.to_dict().items():
        save_statistic(
            db,
            collection_id=collection_id,
            metric_key=f"radar_{axis}",
            value=val,
            sample_size=n_posts,
            period=period,
            is_estimate=False,
        )

    # Vibe Score
    save_statistic(
        db,
        collection_id=collection_id,
        metric_key="vibe_score",
        value=vibe_score,
        sample_size=n_posts,
        period=period,
        is_estimate=False,
    )

    # Archetype row
    save_statistic(
        db,
        collection_id=collection_id,
        metric_key="archetype",
        value=None,
        details={"key": archetype.key, "name": archetype.name, "emoji": archetype.emoji},
    )

    # Baselines and Overall Rating
    for cat, val in baselines.items():
        save_statistic(
            db,
            collection_id=collection_id,
            metric_key=f"baseline_{cat}",
            value=val,
            sample_size=n_posts,
            period=period,
        )

    save_statistic(
        db,
        collection_id=collection_id,
        metric_key="overall_rating",
        value=overall_rating,
        sample_size=n_posts,
        period=period,
        details={"label": overall_label},
    )

    # Core Facts
    key_metrics = [
        ("posts_per_week", facts.get("posts_per_week"), False),
        ("gap_median_days", facts.get("gap_median_days"), False),
        ("gap_cv", facts.get("gap_cv"), False),
        ("avg_likes", facts.get("avg_likes"), False),
        ("median_likes", facts.get("median_likes"), False),
        ("avg_caption_len", facts.get("avg_caption_len"), False),
        ("hashtags_per_post", facts.get("hashtags_per_post"), False),
        ("emoji_per_caption", facts.get("emoji_per_caption"), False),
        ("estimated_engagement_rate_median", facts.get("estimated_engagement_rate_median"), True),
        ("first_person_rate", facts.get("first_person_rate"), False),
        ("location_share", facts.get("location_share"), False),
    ]

    for key, val, is_est in key_metrics:
        save_statistic(
            db,
            collection_id=collection_id,
            metric_key=key,
            value=val,
            sample_size=n_posts,
            period=period,
            is_estimate=is_est,
        )

    db.flush()
