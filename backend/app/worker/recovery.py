"""Stale job recovery and heartbeat updates (TRD §5.2, Architecture §5)."""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta

from sqlalchemy import and_, select, update
from sqlalchemy.orm import Session

from backend.app.core.constants import JobStatus
from backend.app.db.models.job import Job

logger = logging.getLogger("instavibe.worker.recovery")


def update_job_heartbeat(db: Session, job_id: int) -> None:
    """Update heartbeat timestamp for a currently running job."""
    now = datetime.now(UTC)
    stmt = update(Job).where(Job.id == job_id).values(heartbeat_at=now)
    db.execute(stmt)
    db.flush()


def recover_stale_jobs(db: Session, stale_seconds: int = 90) -> list[int]:
    """Scan for running jobs whose heartbeat is older than stale_seconds.

    Requeues jobs if attempts < max_attempts, or marks them FAILED.
    Returns list of recovered job IDs.
    """
    now = datetime.now(UTC)
    stale_threshold = now - timedelta(seconds=stale_seconds)

    stmt = select(Job).where(
        and_(
            Job.status == JobStatus.RUNNING.value,
            Job.heartbeat_at < stale_threshold,
        )
    )
    stale_jobs = list(db.scalars(stmt).all())
    recovered_ids: list[int] = []

    for job in stale_jobs:
        if job.attempts < job.max_attempts:
            job.status = JobStatus.QUEUED.value
            job.locked_by = None
            job.heartbeat_at = None
            # Exponential backoff delay
            job.run_after = now + timedelta(seconds=min(60, 5 * (2**job.attempts)))
            logger.warning(
                "Stale job id=%s (attempts=%s/%s) requeued. Heartbeat older than %ss.",
                job.id,
                job.attempts,
                job.max_attempts,
                stale_seconds,
            )
        else:
            job.status = JobStatus.FAILED.value
            job.error_code = "JOB_TIMED_OUT"
            job.error_message = f"Job timed out and exceeded max attempts ({job.max_attempts})."
            logger.error(
                "Stale job id=%s marked FAILED: exceeded max attempts (%s/%s).",
                job.id,
                job.attempts,
                job.max_attempts,
            )
        recovered_ids.append(job.id)

    if recovered_ids:
        db.flush()

    return recovered_ids
