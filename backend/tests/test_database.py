"""Tests for Phase 2 Database: schema, constraints, migrations, cascades, emoji round-trip, repositories."""

from datetime import UTC, datetime
from decimal import Decimal

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from backend.app.core.constants import (
    AnalysisStageKind,
    Depth,
    JobStatus,
    JobType,
    Mode,
    ModuleStatus,
    Tone,
)
from backend.app.db.models import (
    AIReport,
    AnalysisStage,
    Base,
    Collection,
    Comment,
    ExternalLink,
    Hashtag,
    Job,
    MediaAsset,
    ModuleResult,
    Post,
    Profile,
    ProfileSnapshot,
    Statistic,
    TaggedPost,
    Vibe,
    VibeReport,
)
from backend.app.db.repositories import (
    CollectionRepository,
    CounterRepository,
    ProfileRepository,
    ReportRepository,
    StageRepository,
    VibeRepository,
)
from backend.app.db.session import configure_sqlite_engine


@pytest.fixture
def db_session() -> Session:
    """Create a fresh in-memory SQLite database session with foreign keys enabled."""
    engine = create_engine("sqlite:///:memory:")
    configure_sqlite_engine(engine)
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    session = session_factory()
    try:
        yield session
    finally:
        session.close()


def test_alembic_upgrade_and_downgrade(tmp_path):
    """Fresh database builds from migrations only; downgrade to base and upgrade works (Database §13 Gate)."""
    db_file = tmp_path / "test_migration.db"
    db_url = f"sqlite:///{db_file}"

    alembic_cfg = Config("alembic.ini")
    alembic_cfg.set_main_option("sqlalchemy.url", db_url)

    # 1. Upgrade to head
    command.upgrade(alembic_cfg, "head")

    # 2. Downgrade to base
    command.downgrade(alembic_cfg, "base")

    # 3. Upgrade to head again
    command.upgrade(alembic_cfg, "head")


def test_emoji_and_mixed_script_captions(db_session: Session):
    """Emoji and mixed-script captions round-trip unchanged (Database §13 Gate)."""
    prof_repo = ProfileRepository(db_session)
    col_repo = CollectionRepository(db_session)

    profile = prof_repo.create_or_get("luna_frames")
    collection = col_repo.create_collection(profile.id, mode=Mode.STANDARD.value)

    emoji_caption = "Golden hour vibes ✨📸🤍🔥 #sunset"
    mixed_caption = "Kolkata diaries | কলকাতা ডায়েরিজ | खूबसूरत शाम ✨"

    post1 = Post(
        collection_id=collection.id,
        shortcode="POST_EMOJI",
        post_type="image",
        caption=emoji_caption,
        posted_at=datetime.now(UTC),
        likes_count=100,
    )
    post2 = Post(
        collection_id=collection.id,
        shortcode="POST_MIXED",
        post_type="carousel",
        caption=mixed_caption,
        posted_at=datetime.now(UTC),
        likes_count=200,
    )
    db_session.add_all([post1, post2])
    db_session.commit()

    loaded1 = db_session.scalars(select(Post).where(Post.shortcode == "POST_EMOJI")).one()
    loaded2 = db_session.scalars(select(Post).where(Post.shortcode == "POST_MIXED")).one()

    assert loaded1.caption == emoji_caption
    assert loaded2.caption == mixed_caption


def test_initial_22_module_results(db_session: Session):
    """A new collection gets exactly 22 module rows with correct statuses (Database §13 Gate)."""
    prof_repo = ProfileRepository(db_session)
    col_repo = CollectionRepository(db_session)

    profile = prof_repo.create_or_get("test_collector")
    collection = col_repo.create_collection(profile.id, mode=Mode.STANDARD.value)

    modules = col_repo.get_module_results(collection.id)
    assert len(modules) == 22

    by_key = {m.module_key: m for m in modules}
    assert by_key["profile"].status == ModuleStatus.PENDING.value
    assert by_key["posts"].status == ModuleStatus.PENDING.value
    assert by_key["followers"].status == ModuleStatus.SKIPPED.value
    assert by_key["following"].status == ModuleStatus.SKIPPED.value
    assert by_key["reposts"].status == ModuleStatus.UNSUPPORTED.value
    assert by_key["live"].status == ModuleStatus.UNSUPPORTED.value
    assert by_key["broadcast-channels"].status == ModuleStatus.UNSUPPORTED.value
    assert by_key["fundraisers"].status == ModuleStatus.UNSUPPORTED.value


def test_null_counts_stay_null(db_session: Session):
    """Missing or hidden counts are stored as NULL and never converted to 0 (Database §13 Gate)."""
    prof_repo = ProfileRepository(db_session)
    col_repo = CollectionRepository(db_session)

    profile = prof_repo.create_or_get("hidden_likes_user")
    collection = col_repo.create_collection(profile.id, mode=Mode.STANDARD.value)

    col_repo.upsert_snapshot(
        collection.id,
        {
            "full_name": "Hidden Likes",
            "follower_count": None,
            "following_count": None,
            "media_count": None,
        },
    )

    post = Post(
        collection_id=collection.id,
        shortcode="HIDDEN_LIKES",
        post_type="image",
        caption="Hidden likes test",
        likes_count=None,
        comments_count=None,
        views_count=None,
    )
    db_session.add(post)
    db_session.commit()

    loaded_snap = db_session.scalars(
        select(ProfileSnapshot).where(ProfileSnapshot.collection_id == collection.id)
    ).one()
    loaded_post = db_session.scalars(select(Post).where(Post.shortcode == "HIDDEN_LIKES")).one()

    assert loaded_snap.follower_count is None
    assert loaded_snap.following_count is None
    assert loaded_post.likes_count is None
    assert loaded_post.comments_count is None
    assert loaded_post.views_count is None


def test_profile_cascade_delete(db_session: Session):
    """Deleting a profile cascades to every dependent row with no orphans (Database §13 Gate)."""
    prof_repo = ProfileRepository(db_session)
    col_repo = CollectionRepository(db_session)
    vibe_repo = VibeRepository(db_session)
    rep_repo = ReportRepository(db_session)
    stage_repo = StageRepository(db_session)

    profile = prof_repo.create_or_get("cascade_user")
    collection = col_repo.create_collection(profile.id, mode=Mode.STANDARD.value)

    col_repo.upsert_snapshot(collection.id, {"full_name": "Cascade User"})

    post = Post(
        collection_id=collection.id,
        shortcode="CASC_POST",
        post_type="image",
        caption="Test post",
        likes_count=10,
    )
    db_session.add(post)
    db_session.flush()

    comment = Comment(
        collection_id=collection.id,
        post_id=post.id,
        external_id="COMM_1",
        text="Nice photo",
        author_hash="abc123hash",
    )
    tagged = TaggedPost(collection_id=collection.id, shortcode="TAGGED_1", caption="Tagged")
    hashtag = Hashtag(collection_id=collection.id, hashtag="#vibes", usage_count=1)
    link = ExternalLink(collection_id=collection.id, url="https://example.com")
    stat = Statistic(
        collection_id=collection.id,
        metric_key="posts_per_week",
        value=Decimal("3.5"),
        sample_size=10,
        is_estimate=False,
    )
    report = rep_repo.create_report(
        collection_id=collection.id,
        tone=Tone.MEDIUM.value,
        facts={"posts": 10},
        report_data={"tldr": "Vibes"},
    )
    vibe = vibe_repo.create_vibe(
        public_id="vibe-uuid-1234",
        device_id="dev-uuid-5678",
        profile_id=profile.id,
        depth=Depth.QUICK.value,
        tone_requested=Tone.MEDIUM.value,
        tone_applied=Tone.MEDIUM.value,
        collection_id=collection.id,
    )
    rep_repo.link_vibe(vibe.id, report.id)

    stage_repo.save_stage(
        collection_id=collection.id,
        kind=AnalysisStageKind.ANALYSIS.value,
        input_hash="hash_input_123",
        output={"profile_type": "creator"},
        batch_no=0,
    )
    job = Job(
        job_type=JobType.COLLECTION.value,
        vibe_id=vibe.id,
        collection_id=collection.id,
        status=JobStatus.QUEUED.value,
    )
    media = MediaAsset(
        url_hash="mediahash123",
        profile_id=profile.id,
        file_path="cache/img.jpg",
        content_type="image/jpeg",
        bytes=1024,
    )
    db_session.add_all([comment, tagged, hashtag, link, stat, job, media])
    db_session.commit()

    # Verify rows exist
    assert db_session.scalars(select(Collection)).first() is not None
    assert db_session.scalars(select(Post)).first() is not None
    assert db_session.scalars(select(Comment)).first() is not None
    assert db_session.scalars(select(Vibe)).first() is not None

    # Delete profile through repository
    deleted_count = prof_repo.delete_by_username("cascade_user")
    db_session.commit()
    assert deleted_count == 1

    # Assert all child rows were deleted by cascade
    assert len(db_session.scalars(select(Profile)).all()) == 0
    assert len(db_session.scalars(select(Collection)).all()) == 0
    assert len(db_session.scalars(select(ProfileSnapshot)).all()) == 0
    assert len(db_session.scalars(select(ModuleResult)).all()) == 0
    assert len(db_session.scalars(select(Post)).all()) == 0
    assert len(db_session.scalars(select(Comment)).all()) == 0
    assert len(db_session.scalars(select(TaggedPost)).all()) == 0
    assert len(db_session.scalars(select(Hashtag)).all()) == 0
    assert len(db_session.scalars(select(ExternalLink)).all()) == 0
    assert len(db_session.scalars(select(Statistic)).all()) == 0
    assert len(db_session.scalars(select(AIReport)).all()) == 0
    assert len(db_session.scalars(select(VibeReport)).all()) == 0
    assert len(db_session.scalars(select(AnalysisStage)).all()) == 0
    assert len(db_session.scalars(select(Vibe)).all()) == 0
    assert len(db_session.scalars(select(Job)).all()) == 0
    assert len(db_session.scalars(select(MediaAsset)).all()) == 0


def test_unique_constraints_and_batch_no_zero(db_session: Session):
    """Duplicate analysis/review rows rejected by unique key because batch_no is 0 (Database §13 Gate)."""
    prof_repo = ProfileRepository(db_session)
    col_repo = CollectionRepository(db_session)
    stage_repo = StageRepository(db_session)

    profile = prof_repo.create_or_get("constraint_user")
    collection = col_repo.create_collection(profile.id, mode=Mode.STANDARD.value)

    # First save of analysis stage
    stage_repo.save_stage(
        collection_id=collection.id,
        kind=AnalysisStageKind.ANALYSIS.value,
        input_hash="same_hash",
        output={"status": "ok"},
        batch_no=0,
    )
    db_session.commit()

    # Attempt raw insert of duplicate row with same (collection_id, kind, batch_no=0, input_hash)
    dup_stage = AnalysisStage(
        collection_id=collection.id,
        kind=AnalysisStageKind.ANALYSIS.value,
        batch_no=0,
        input_hash="same_hash",
        output={"status": "duplicate"},
    )
    db_session.add(dup_stage)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_check_constraints_enforced(db_session: Session):
    """CHECK constraints enforce valid statuses, job_types, review_states, and counters (Database §13 Gate)."""
    prof_repo = ProfileRepository(db_session)
    col_repo = CollectionRepository(db_session)

    profile = prof_repo.create_or_get("check_user")
    collection = col_repo.create_collection(profile.id, mode=Mode.STANDARD.value)

    # Invalid job type should fail
    bad_job = Job(
        job_type="invalid_type",
        collection_id=collection.id,
        status=JobStatus.QUEUED.value,
    )
    db_session.add(bad_job)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    # Invalid review_state should fail
    bad_vibe = Vibe(
        public_id="vibe-bad-state",
        device_id="device-bad",
        profile_id=profile.id,
        depth=Depth.QUICK.value,
        tone_requested=Tone.MEDIUM.value,
        tone_applied=Tone.MEDIUM.value,
        review_state="invalid_state",
    )
    db_session.add(bad_vibe)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_scan_counter_repository(db_session: Session):
    """CounterRepository increments scan and review counts independently per scope and day."""
    counter_repo = CounterRepository(db_session)

    c1 = counter_repo.increment(counter="scan", scope="device", scope_key="dev123")
    c2 = counter_repo.increment(counter="scan", scope="device", scope_key="dev123")
    assert c1 == 1
    assert c2 == 2

    # Review counter is independent
    r1 = counter_repo.increment(counter="review", scope="device", scope_key="dev123")
    assert r1 == 1

    # Read back counts
    assert counter_repo.get_count(counter="scan", scope="device", scope_key="dev123") == 2
    assert counter_repo.get_count(counter="review", scope="device", scope_key="dev123") == 1
    assert counter_repo.get_count(counter="scan", scope="device", scope_key="other_dev") == 0


def test_cache_lookup_and_inflight_queries(db_session: Session):
    """Repositories serve cache lookup, in-flight duplicates, and history lists."""
    prof_repo = ProfileRepository(db_session)
    col_repo = CollectionRepository(db_session)
    vibe_repo = VibeRepository(db_session)

    profile = prof_repo.create_or_get("cache_query_user")
    col1 = col_repo.create_collection(profile.id, mode=Mode.STANDARD.value)
    col1.status = JobStatus.COMPLETED.value
    db_session.commit()

    # Cache lookup should find col1
    found_col = col_repo.find_recent_completed(
        profile.id, mode=Mode.STANDARD.value, max_age_hours=24
    )
    assert found_col is not None
    assert found_col.id == col1.id

    # In-flight duplicate lookup
    vibe_repo.create_vibe(
        public_id="vibe-inflight-1",
        device_id="dev-inflight",
        profile_id=profile.id,
        depth=Depth.QUICK.value,
        tone_requested=Tone.MEDIUM.value,
        tone_applied=Tone.MEDIUM.value,
        collection_id=col1.id,
        status=JobStatus.RUNNING.value,
    )
    db_session.commit()

    inflight = vibe_repo.find_inflight("dev-inflight", profile.id, Depth.QUICK.value)
    assert inflight is not None
    assert inflight.public_id == "vibe-inflight-1"

    # List by device
    items, total = vibe_repo.list_by_device("dev-inflight", page=1, page_size=10)
    assert total == 1
    assert len(items) == 1
