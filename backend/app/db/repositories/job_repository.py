"""Repository for Job claiming and lifecycle (Database §8.2, §10)."""

from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import and_, select, update
from sqlalchemy.orm import Session

from backend.app.core.constants import JobStatus
from backend.app.db.models.job import Job


class JobRepository:
    def __init__(self, db: Session):
        self.db = db

    def create_job(
        self,
        job_type: str,
        vibe_id: int | None = None,
        collection_id: int | None = None,
        payload: dict[str, Any] | None = None,
        max_attempts: int = 2,
        run_after: datetime | None = None,
    ) -> Job:
        now = datetime.now(UTC)
        job = Job(
            job_type=job_type,
            vibe_id=vibe_id,
            collection_id=collection_id,
            payload=payload,
            status=JobStatus.QUEUED.value,
            max_attempts=max_attempts,
            run_after=run_after or now,
            created_at=now,
        )
        self.db.add(job)
        self.db.flush()
        return job

    def claim_next_job(self, worker_id: str) -> Job | None:
        """Claim the next available queued job using SKIP LOCKED on MySQL or safe select on SQLite."""
        now = datetime.now(UTC)
        bind = self.db.get_bind()
        is_sqlite = bind.dialect.name == "sqlite"

        stmt = (
            select(Job)
            .where(
                and_(
                    Job.status == JobStatus.QUEUED.value,
                    Job.run_after <= now,
                )
            )
            .order_by(Job.run_after, Job.id)
            .limit(1)
        )

        if not is_sqlite:
            stmt = stmt.with_for_update(skip_locked=True)

        job = self.db.scalars(stmt).first()
        if job:
            job.status = JobStatus.RUNNING.value
            job.locked_by = worker_id
            job.heartbeat_at = now
            job.started_at = now
            job.attempts += 1
            self.db.flush()

        return job

    def update_heartbeat(self, job_id: int) -> None:
        now = datetime.now(UTC)
        stmt = update(Job).where(Job.id == job_id).values(heartbeat_at=now)
        self.db.execute(stmt)
        self.db.flush()

    def recover_stale_jobs(self, stale_seconds: int = 90) -> int:
        """Requeue running jobs whose heartbeat is older than stale_seconds."""
        now = datetime.now(UTC)
        stale_threshold = now - timedelta(seconds=stale_seconds)

        stmt = select(Job).where(
            and_(
                Job.status == JobStatus.RUNNING.value,
                Job.heartbeat_at < stale_threshold,
            )
        )
        stale_jobs = list(self.db.scalars(stmt).all())
        recovered_count = 0

        for job in stale_jobs:
            if job.attempts < job.max_attempts:
                job.status = JobStatus.QUEUED.value
                job.locked_by = None
                job.heartbeat_at = None
                # Add exponential retry delay
                job.run_after = now + timedelta(seconds=10 * job.attempts)
            else:
                job.status = JobStatus.FAILED.value
                job.error_code = "JOB_TIMED_OUT"
                job.error_message = (
                    f"Job exceeded max attempts ({job.max_attempts}) after heartbeat timeout."
                )
            recovered_count += 1

        if recovered_count > 0:
            self.db.flush()

        return recovered_count
