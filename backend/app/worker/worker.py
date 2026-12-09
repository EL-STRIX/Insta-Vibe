"""Background worker process executing jobs and pipelines (TRD §3, §5, Architecture §5)."""

from __future__ import annotations

import logging
import os
import signal
import sys
import threading
import time
import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.orm import Session, sessionmaker

from backend.app.core.config import get_settings
from backend.app.core.constants import JobStatus, JobType
from backend.app.db.models.job import Job
from backend.app.db.session import configure_sqlite_engine, create_db_engine
from backend.app.worker.claim import claim_next_job
from backend.app.worker.recovery import recover_stale_jobs, update_job_heartbeat

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] [worker] %(message)s",
)
logger = logging.getLogger("instavibe.worker")


class WorkerLoop:
    """Production worker daemon claiming and executing background jobs."""

    def __init__(self, db_session_factory: sessionmaker[Session] | None = None) -> None:
        self.running = True
        self.settings = get_settings()
        self.worker_id = f"worker-{os.getpid()}-{uuid.uuid4().hex[:8]}"

        if db_session_factory:
            self.session_factory = db_session_factory
        else:
            engine = create_db_engine(self.settings.database_url)
            configure_sqlite_engine(engine)
            self.session_factory = sessionmaker(
                bind=engine,
                autoflush=False,
                autocommit=False,
                expire_on_commit=False,
            )

        self._active_job_id: int | None = None
        self._heartbeat_thread: threading.Thread | None = None
        self._last_purge_at: float = 0.0
        self._purge_interval_seconds: float = 900.0  # Run retention purge every 15 minutes

    def stop(self, *args: Any) -> None:
        """Signal handler for graceful shutdown."""
        logger.info("Worker '%s' received shutdown signal. Stopping...", self.worker_id)
        self.running = False

    def _start_heartbeat(self, job_id: int) -> None:
        """Start background thread sending heartbeats for active job."""
        self._active_job_id = job_id

        def heartbeat_worker():
            interval = max(1.0, float(self.settings.JOB_HEARTBEAT_SECONDS))
            while self.running and self._active_job_id == job_id:
                time.sleep(interval)
                if self._active_job_id == job_id:
                    try:
                        with self.session_factory() as session:
                            update_job_heartbeat(session, job_id)
                            session.commit()
                    except Exception as e:
                        logger.warning("Failed to update heartbeat for job %s: %s", job_id, e)

        self._heartbeat_thread = threading.Thread(target=heartbeat_worker, daemon=True)
        self._heartbeat_thread.start()

    def _stop_heartbeat(self) -> None:
        """Stop background heartbeat thread."""
        self._active_job_id = None
        if self._heartbeat_thread:
            self._heartbeat_thread.join(timeout=1.0)
            self._heartbeat_thread = None

    def run_one_cycle(self) -> bool:
        """Execute one job-claim cycle. Returns True if a job was processed, False if idle."""
        with self.session_factory() as session:
            # 1. Recover stale jobs
            recover_stale_jobs(session, stale_seconds=self.settings.JOB_STALE_SECONDS)
            session.commit()

            # 2. Claim next available job (enforcing single-collector lock)
            job = claim_next_job(session, self.worker_id)
            if not job:
                session.commit()
                return False

            job_id = job.id
            job_type = job.job_type
            session.commit()

        # 3. Execute job outside the claim transaction with heartbeats
        logger.info("Starting execution of job id=%s (type=%s)", job_id, job_type)
        self._start_heartbeat(job_id)

        try:
            with self.session_factory() as session:
                active_job = session.get(Job, job_id)
                if not active_job:
                    return True

                if job_type == JobType.COLLECTION.value:
                    from backend.app.pipeline.collector import CollectionPipeline

                    pipeline = CollectionPipeline(session)
                    pipeline.run(active_job)
                elif job_type == JobType.AI_ANALYSIS.value:
                    from sqlalchemy import select

                    from backend.app.ai.service import AIService
                    from backend.app.db.models.vibe import Vibe

                    ai_service = AIService(session)
                    vibe_target_id = active_job.vibe_id
                    if not vibe_target_id and active_job.collection_id:
                        v = session.scalars(
                            select(Vibe).where(Vibe.collection_id == active_job.collection_id)
                        ).first()
                        if v:
                            vibe_target_id = v.id

                    if vibe_target_id:
                        ai_service.generate_vibe_report(vibe_target_id)
                    active_job.status = JobStatus.COMPLETED.value
                    active_job.stage = "analysis_complete"
                    active_job.completed_at = datetime.now(UTC)
                    session.commit()
                elif job_type == JobType.AI_REVIEW.value:
                    from backend.app.ai.service import AIService

                    ai_service = AIService(session)
                    if active_job.vibe_id:
                        ai_service.generate_profile_review(active_job.vibe_id)
                    active_job.status = JobStatus.COMPLETED.value
                    active_job.stage = "review_complete"
                    active_job.completed_at = datetime.now(UTC)
                    session.commit()
                elif job_type == JobType.PURGE.value:
                    from backend.app.worker.purge import PurgeService

                    purge_service = PurgeService(session, self.settings)
                    purge_stats = purge_service.run_purge()
                    active_job.status = JobStatus.COMPLETED.value
                    active_job.completed_at = datetime.now(UTC)
                    active_job.error_message = str(purge_stats)
                    session.commit()

        except Exception as e:
            logger.exception("Job id=%s failed with unexpected exception: %s", job_id, e)
            with self.session_factory() as session:
                failed_job = session.get(Job, job_id)
                if failed_job:
                    failed_job.status = JobStatus.FAILED.value
                    failed_job.error_code = "UNEXPECTED_ERROR"
                    failed_job.error_message = str(e)
                    failed_job.completed_at = datetime.now(UTC)
                    session.commit()
        finally:
            self._stop_heartbeat()

        return True

    def run(self) -> None:
        """Main worker loop."""
        logger.info(
            "InstaVibe worker starting: id=%s (env=%s)",
            self.worker_id,
            self.settings.APP_ENV,
        )
        signal.signal(signal.SIGINT, self.stop)
        signal.signal(signal.SIGTERM, self.stop)

        try:
            while self.running:
                now_mono = time.monotonic()
                if self._last_purge_at == 0.0 or (now_mono - self._last_purge_at) >= self._purge_interval_seconds:
                    try:
                        from backend.app.worker.purge import PurgeService

                        with self.session_factory() as session:
                            PurgeService(session, self.settings).run_purge()
                    except Exception as e:
                        logger.warning("Scheduled retention purge failed: %s", e)
                    self._last_purge_at = now_mono

                processed = self.run_one_cycle()
                if not processed:
                    time.sleep(1.0)
        except Exception:
            logger.exception("Worker main loop crashed.")
            sys.exit(1)
        finally:
            logger.info("Worker '%s' stopped cleanly.", self.worker_id)


if __name__ == "__main__":
    worker = WorkerLoop()
    worker.run()
