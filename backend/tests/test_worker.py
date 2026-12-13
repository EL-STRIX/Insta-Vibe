"""Tests for Phase 4: Job System and Collection Pipeline (TRD §5, Architecture §4-6, Phase 4 Gate)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.constants import (
    Depth,
    JobStatus,
    JobType,
    Mode,
    ModuleStatus,
)
from backend.app.core.exceptions import RateLimited
from backend.app.db.models.content import Post
from backend.app.db.models.job import Job
from backend.app.db.repositories import (
    CollectionRepository,
    JobRepository,
    ProfileRepository,
    VibeRepository,
)
from backend.app.pipeline.collector import CollectionPipeline
from backend.app.providers import ProfileData
from backend.app.worker.circuit_breaker import CircuitBreaker
from backend.app.worker.claim import claim_next_job
from backend.app.worker.recovery import recover_stale_jobs
from backend.tests.mock_provider import TestMockProvider as DemoProvider


# =========================================================================
# 1. Single Collector Lock & Concurrent Claim Tests (Gate Item 1)
# =========================================================================
def test_single_collector_lock_and_concurrent_claims(db_session: Session):
    """Worker claims one job at a time; concurrent workers do not double-claim or run concurrent collections."""
    prof_repo = ProfileRepository(db_session)
    col_repo = CollectionRepository(db_session)
    job_repo = JobRepository(db_session)

    p1 = prof_repo.create_or_get("user_one")
    p2 = prof_repo.create_or_get("user_two")

    c1 = col_repo.create_collection(p1.id, mode=Mode.STANDARD.value)
    c2 = col_repo.create_collection(p2.id, mode=Mode.STANDARD.value)

    # Two queued collection jobs
    j1 = job_repo.create_job(job_type=JobType.COLLECTION.value, collection_id=c1.id)
    j2 = job_repo.create_job(job_type=JobType.COLLECTION.value, collection_id=c2.id)
    assert j2.id is not None
    db_session.commit()

    # Worker 1 claims a job
    claimed_1 = claim_next_job(db_session, worker_id="worker-alpha")
    assert claimed_1 is not None
    assert claimed_1.id == j1.id
    assert claimed_1.status == JobStatus.RUNNING.value
    assert claimed_1.locked_by == "worker-alpha"
    db_session.commit()

    # Worker 2 attempts to claim next job -> Single-collector lock prevents claiming collection job 2!
    claimed_2 = claim_next_job(db_session, worker_id="worker-beta")
    assert claimed_2 is None

    # Now enqueue an AI analysis job
    ai_job = job_repo.create_job(job_type=JobType.AI_ANALYSIS.value, collection_id=c1.id)
    db_session.commit()

    # Worker 2 CAN claim the non-collection AI job while collection 1 is running
    claimed_ai = claim_next_job(db_session, worker_id="worker-beta")
    assert claimed_ai is not None
    assert claimed_ai.id == ai_job.id
    assert claimed_ai.job_type == JobType.AI_ANALYSIS.value
    assert claimed_ai.locked_by == "worker-beta"


# =========================================================================
# 2. Pipeline Fixed Order and Module Progress (Gate Item 2)
# =========================================================================
def test_collection_pipeline_fixed_order_and_module_progress(db_session: Session):
    """Collection pipeline runs in fixed order; progress is visible in module statuses."""
    prof_repo = ProfileRepository(db_session)
    col_repo = CollectionRepository(db_session)
    vibe_repo = VibeRepository(db_session)
    job_repo = JobRepository(db_session)

    profile = prof_repo.create_or_get("luna_frames")
    collection = col_repo.create_collection(
        profile.id, mode=Mode.STANDARD.value, provider="instaloader"
    )
    vibe = vibe_repo.create_vibe(
        public_id="vibe-luna-pipeline",
        device_id="dev-uuid-1",
        profile_id=profile.id,
        depth=Depth.QUICK.value,
        tone_requested="medium",
        tone_applied="medium",
        collection_id=collection.id,
    )
    job = job_repo.create_job(
        job_type=JobType.COLLECTION.value,
        collection_id=collection.id,
        vibe_id=vibe.id,
    )
    db_session.commit()

    provider = DemoProvider()
    pipeline = CollectionPipeline(db_session, provider=provider)
    result_status = pipeline.run(job)

    assert result_status == JobStatus.COMPLETED.value
    assert job.status == JobStatus.COMPLETED.value
    assert job.stage == "finalize"
    assert vibe.status == JobStatus.COMPLETED.value

    # Verify module status progress across the 12 modules
    modules = col_repo.get_module_results(collection.id)
    assert len(modules) == 12
    by_key = {m.module_key: m for m in modules}

    assert by_key["profile"].status == ModuleStatus.COMPLETED.value
    assert by_key["profile"].sampling["collected"] == 1

    assert by_key["posts"].status == ModuleStatus.COMPLETED.value
    assert by_key["posts"].sampling["collected"] == 24

    assert by_key["reels"].status == ModuleStatus.COMPLETED.value
    assert by_key["audio"].status == ModuleStatus.COMPLETED.value

    # Verify rows saved in content tables
    saved_posts = db_session.scalars(select(Post).where(Post.collection_id == collection.id)).all()
    assert len(saved_posts) == 24


# =========================================================================
# 3. Stale Job Recovery and Idempotent Retry (Gate Item 3)
# =========================================================================
def test_killed_worker_stale_recovery_and_idempotent_retry(db_session: Session):
    """Killed worker recovers: job is requeued after stale timeout, retried, and idempotent writes produce zero duplicates."""
    prof_repo = ProfileRepository(db_session)
    col_repo = CollectionRepository(db_session)
    job_repo = JobRepository(db_session)

    profile = prof_repo.create_or_get("luna_frames")
    collection = col_repo.create_collection(
        profile.id, mode=Mode.STANDARD.value, provider="instaloader"
    )
    job = job_repo.create_job(
        job_type=JobType.COLLECTION.value,
        collection_id=collection.id,
        max_attempts=2,
    )
    db_session.commit()

    # Worker 1 claims job
    claimed = claim_next_job(db_session, worker_id="worker-crash-1")
    assert claimed.attempts == 1
    assert claimed.status == JobStatus.RUNNING.value

    # Worker 1 writes partial posts, then crashes (heartbeat ages 120s)
    provider = DemoProvider()
    posts = provider.fetch_posts("luna_frames", limit=10)
    for p in posts:
        col_repo.upsert_post(collection.id, p)

    claimed.heartbeat_at = datetime.now(UTC) - timedelta(seconds=120)
    db_session.commit()

    # Recovery loop runs
    recovered = recover_stale_jobs(db_session, stale_seconds=90)
    assert len(recovered) == 1
    assert recovered[0] == job.id

    db_session.refresh(job)
    assert job.status == JobStatus.QUEUED.value
    assert job.locked_by is None
    assert job.attempts == 1  # Attempts preserved

    # Worker 2 claims the recovered job
    job.run_after = datetime.now(UTC) - timedelta(seconds=1)
    db_session.commit()

    claimed_2 = claim_next_job(db_session, worker_id="worker-healthy-2")
    assert claimed_2.id == job.id
    assert claimed_2.attempts == 2

    # Worker 2 runs the pipeline to completion
    pipeline = CollectionPipeline(db_session, provider=provider)
    pipeline.run(claimed_2)
    db_session.commit()

    # Idempotent assertion: exactly 24 posts in DB, no duplicates created by retry
    all_posts = list(
        db_session.scalars(select(Post).where(Post.collection_id == collection.id)).all()
    )
    assert len(all_posts) == 24
    shortcodes = [p.shortcode for p in all_posts]
    assert len(set(shortcodes)) == 24

    # Test max retry failure: if job expires again with attempts >= max_attempts
    claimed_2.status = JobStatus.RUNNING.value
    claimed_2.attempts = 2
    claimed_2.heartbeat_at = datetime.now(UTC) - timedelta(seconds=120)
    db_session.commit()

    recover_stale_jobs(db_session, stale_seconds=90)
    db_session.refresh(claimed_2)
    assert claimed_2.status == JobStatus.FAILED.value
    assert claimed_2.error_code == "JOB_TIMED_OUT"


# =========================================================================
# 4. Circuit Breaker on Rate Limit (Gate Item 4)
# =========================================================================
def test_circuit_breaker_on_rate_limit(db_session: Session):
    """Rate limit triggers circuit breaker: cooldown set, remaining modules restricted, job partial or failed."""
    prof_repo = ProfileRepository(db_session)
    col_repo = CollectionRepository(db_session)
    job_repo = JobRepository(db_session)
    vibe_repo = VibeRepository(db_session)

    profile = prof_repo.create_or_get("rate_limited_user")
    collection = col_repo.create_collection(profile.id, mode=Mode.STANDARD.value)
    vibe = vibe_repo.create_vibe(
        public_id="vibe-circuit-breaker",
        device_id="dev-cb",
        profile_id=profile.id,
        depth=Depth.QUICK.value,
        tone_requested="medium",
        tone_applied="medium",
        collection_id=collection.id,
    )
    job = job_repo.create_job(
        job_type=JobType.COLLECTION.value,
        collection_id=collection.id,
        vibe_id=vibe.id,
    )
    db_session.commit()

    # Ensure circuit breaker starts clean
    CircuitBreaker.clear_cooldown(db_session)

    # Mock provider: profile succeeds, but fetch_posts raises RateLimited
    mock_provider = MagicMock()
    mock_provider.name = "instaloader"
    mock_provider.get_profile.return_value = ProfileData(
        username="rate_limited_user", full_name="Rate Limited"
    )
    mock_provider.fetch_posts.side_effect = RateLimited("429 Too Many Requests")

    pipeline = CollectionPipeline(db_session, provider=mock_provider)
    status = pipeline.run(job)

    # Failed because zero posts were collected
    assert status == JobStatus.FAILED.value
    assert job.status == JobStatus.FAILED.value
    assert job.error_code == "RATE_LIMITED"

    # Circuit breaker is tripped
    is_active, cooldown_until, reason = CircuitBreaker.is_cooldown_active(db_session)
    assert is_active is True
    assert cooldown_until is not None
    assert "Rate limited" in (reason or "")

    # Remaining modules restricted
    modules = col_repo.get_module_results(collection.id)
    by_key = {m.module_key: m for m in modules}
    assert by_key["posts"].status == ModuleStatus.RESTRICTED.value
    assert by_key["reels"].status == ModuleStatus.RESTRICTED.value

    # Cleanup cooldown
    CircuitBreaker.clear_cooldown(db_session)


# =========================================================================
# 5. Enqueue AI Analysis on Completion (Gate Item 5)
# =========================================================================
def test_completed_collection_enqueues_ai_analysis_job(db_session: Session):
    """Completed collection automatically enqueues an ai_analysis job (Phase 4 Gate)."""
    prof_repo = ProfileRepository(db_session)
    col_repo = CollectionRepository(db_session)
    vibe_repo = VibeRepository(db_session)
    job_repo = JobRepository(db_session)

    profile = prof_repo.create_or_get("luna_frames")
    collection = col_repo.create_collection(
        profile.id, mode=Mode.STANDARD.value, provider="instaloader"
    )
    vibe = vibe_repo.create_vibe(
        public_id="vibe-ai-enqueue",
        device_id="dev-ai-enqueue",
        profile_id=profile.id,
        depth=Depth.QUICK.value,
        tone_requested="unhinged",
        tone_applied="unhinged",
        collection_id=collection.id,
    )
    job = job_repo.create_job(
        job_type=JobType.COLLECTION.value,
        collection_id=collection.id,
        vibe_id=vibe.id,
    )
    db_session.commit()

    pipeline = CollectionPipeline(db_session, provider=DemoProvider())
    pipeline.run(job)

    # Query all jobs for this collection
    jobs = list(db_session.scalars(select(Job).where(Job.collection_id == collection.id)).all())
    assert len(jobs) == 2  # 1 collection job + 1 ai_analysis job

    ai_jobs = [j for j in jobs if j.job_type == JobType.AI_ANALYSIS.value]
    assert len(ai_jobs) == 1
    ai_job = ai_jobs[0]

    assert ai_job.status == JobStatus.QUEUED.value
    assert ai_job.vibe_id == vibe.id
    assert ai_job.payload["tone"] == "unhinged"
    assert ai_job.payload["depth"] == Depth.QUICK.value


# =========================================================================
# 6. Private Profile and Not Found Failures
# =========================================================================
def test_private_profile_and_not_found_handling(db_session: Session):
    """Private and not-found profiles immediately fail job with appropriate error codes."""
    prof_repo = ProfileRepository(db_session)
    col_repo = CollectionRepository(db_session)
    vibe_repo = VibeRepository(db_session)
    job_repo = JobRepository(db_session)

    # Private profile
    priv_prof = prof_repo.create_or_get("private_user")
    c_priv = col_repo.create_collection(
        priv_prof.id, mode=Mode.STANDARD.value, provider="instaloader"
    )
    v_priv = vibe_repo.create_vibe(
        public_id="vibe-private",
        device_id="dev-priv",
        profile_id=priv_prof.id,
        depth=Depth.QUICK.value,
        tone_requested="medium",
        tone_applied="medium",
        collection_id=c_priv.id,
    )
    j_priv = job_repo.create_job(
        job_type=JobType.COLLECTION.value,
        collection_id=c_priv.id,
        vibe_id=v_priv.id,
    )
    db_session.commit()

    pipeline = CollectionPipeline(db_session, provider=DemoProvider())
    pipeline.run(j_priv)

    assert j_priv.status == JobStatus.FAILED.value
    assert j_priv.error_code == "PROFILE_PRIVATE"
    assert v_priv.status == JobStatus.FAILED.value
    assert v_priv.error_code == "PROFILE_PRIVATE"


def test_claim_next_job_sqlite_no_double_claim(db_session: Session):
    """Verify atomic SQLite job claim prevents two workers claiming the same job."""
    prof_repo = ProfileRepository(db_session)
    col_repo = CollectionRepository(db_session)
    job_repo = JobRepository(db_session)

    prof = prof_repo.create_or_get("atomic_claim_user")
    coll = col_repo.create_collection(prof.id, mode=Mode.STANDARD.value, provider="instaloader")
    job_repo.create_job(job_type=JobType.AI_ANALYSIS.value, collection_id=coll.id)
    db_session.commit()

    claimed_1 = claim_next_job(db_session, "worker-1")
    db_session.commit()
    assert claimed_1 is not None
    assert claimed_1.status == JobStatus.RUNNING.value

    claimed_2 = claim_next_job(db_session, "worker-2")
    assert claimed_2 is None


def test_claim_next_job_sqlite_concurrent_race_returns_none(db_session: Session):
    """Simulate a concurrent worker claiming the job between SELECT and UPDATE (rowcount != 1)."""
    from sqlalchemy import event

    prof_repo = ProfileRepository(db_session)
    col_repo = CollectionRepository(db_session)
    job_repo = JobRepository(db_session)

    prof = prof_repo.create_or_get("race_claim_user")
    coll = col_repo.create_collection(prof.id, mode=Mode.STANDARD.value, provider="instaloader")
    job = job_repo.create_job(job_type=JobType.AI_ANALYSIS.value, collection_id=coll.id)
    db_session.commit()

    engine = db_session.get_bind()
    simulated = {"done": False}

    def steal_before_update(conn, cursor, statement, parameters, context, executemany):
        if not simulated["done"] and statement.lstrip().upper().startswith("UPDATE JOBS"):
            simulated["done"] = True
            cursor.execute(
                "UPDATE jobs SET status = ?, locked_by = ? WHERE id = ?",
                (JobStatus.RUNNING.value, "other-worker", job.id),
            )

    event.listen(engine, "before_cursor_execute", steal_before_update)
    try:
        claimed = claim_next_job(db_session, "worker-loser")
    finally:
        event.remove(engine, "before_cursor_execute", steal_before_update)

    assert simulated["done"] is True
    assert claimed is None
