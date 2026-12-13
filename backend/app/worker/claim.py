"""Atomic job claiming and single-collector concurrency control (Architecture §5, TRD §5)."""

from __future__ import annotations

import logging
from datetime import UTC, datetime

from sqlalchemy import and_, select, update
from sqlalchemy.orm import Session

from backend.app.core.constants import JobStatus, JobType
from backend.app.db.models.job import Job

logger = logging.getLogger("instavibe.worker.claim")


def is_collector_busy(db: Session) -> bool:
    """Check if any collection job is currently in 'running' state across the system."""
    stmt = (
        select(Job.id)
        .where(
            and_(
                Job.job_type == JobType.COLLECTION.value,
                Job.status == JobStatus.RUNNING.value,
            )
        )
        .limit(1)
    )
    return db.scalars(stmt).first() is not None


def claim_next_job(
    db: Session,
    worker_id: str,
    allow_collection: bool = True,
) -> Job | None:
    """Claim the next available queued job using SKIP LOCKED on MySQL or safe query on SQLite.

    Enforces the single-collector lock: if a collection job is already running,
    skip queued collection jobs and only claim other jobs (ai_analysis, ai_review, purge).
    """
    now = datetime.now(UTC)
    bind = db.get_bind()
    is_sqlite = bind.dialect.name == "sqlite"

    # Check if a collection job is already running
    collector_locked = not allow_collection or is_collector_busy(db)

    conditions = [
        Job.status == JobStatus.QUEUED.value,
        Job.run_after <= now,
    ]
    if collector_locked:
        conditions.append(Job.job_type != JobType.COLLECTION.value)

    stmt = select(Job).where(and_(*conditions)).order_by(Job.run_after, Job.id).limit(1)

    if not is_sqlite:
        # Atomic lock skipping on MySQL 8.0+
        stmt = stmt.with_for_update(skip_locked=True)

    job = db.scalars(stmt).first()
    if job:
        if is_sqlite:
            # Atomic compare-and-swap on SQLite so two workers cannot claim the same job
            upd = (
                update(Job)
                .where(and_(Job.id == job.id, Job.status == JobStatus.QUEUED.value))
                .values(
                    status=JobStatus.RUNNING.value,
                    locked_by=worker_id,
                    heartbeat_at=now,
                    started_at=job.started_at or now,
                    attempts=Job.attempts + 1,
                )
            )
            res = db.execute(upd)
            if res.rowcount != 1:
                return None
            db.refresh(job)
        else:
            job.status = JobStatus.RUNNING.value
            job.locked_by = worker_id
            job.heartbeat_at = now
            if not job.started_at:
                job.started_at = now
            job.attempts += 1
            db.flush()
        logger.info(
            "Worker '%s' claimed job id=%s type=%s (attempt %s/%s)",
            worker_id,
            job.id,
            job.job_type,
            job.attempts,
            job.max_attempts,
        )

    return job
