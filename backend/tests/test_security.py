"""Tests for Phase 8: Safety, Privacy, Media Proxy, Limiter, Opt-out, and Purge (Security.md, TRD §9, §11, Database §9, §11)."""

import hashlib
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from backend.app.core.config import get_settings
from backend.app.core.constants import CounterKind, CounterScope, JobStatus, JobType
from backend.app.core.security import hash_author, hash_ip
from backend.app.db.models.content import Comment
from backend.app.db.models.job import Job
from backend.app.db.models.operational import MediaAsset, ScanCounter
from backend.app.db.models.profile import Collection, Profile
from backend.app.db.models.vibe import Vibe
from backend.app.db.repositories.counter_repository import CounterRepository
from backend.app.worker.purge import PurgeService
from backend.app.worker.worker import WorkerLoop


# =============================================================================
# 1. Salted Hashing & Privacy Guarantees
# =============================================================================
def test_salted_hashing_utilities():
    """Verify that hash_ip and hash_author use HASH_SALT and never leak raw identifiers."""
    raw_ip = "192.168.1.100"
    raw_author = "some_author_12345"
    salt = "test_salt_secret"

    h_ip = hash_ip(raw_ip, salt=salt)
    h_author = hash_author(raw_author, salt=salt)

    assert h_ip != raw_ip
    assert len(h_ip) == 64
    assert h_author != raw_author
    assert len(h_author) == 64

    # Changing salt changes hash
    assert hash_ip(raw_ip, salt="other_salt") != h_ip


def test_database_no_commenter_or_follower_usernames(db_session: Session):
    """Database acceptance rule: no columns exist storing usernames for commenters/followers."""
    comment_cols = [c.name for c in Comment.__table__.columns]
    assert "username" not in comment_cols
    assert "author_username" not in comment_cols
    assert "author_hash" in comment_cols  # Only salted hash allowed


# =============================================================================
# 2. Rate Limiting (SlowAPI) & Daily Scan/Review Caps
# =============================================================================
def test_rate_limiting_slowapi(api_client: TestClient):
    """SlowAPI limiter returns 429 RATE_LIMITED with Retry-After header."""
    device_id = "00000000-0000-4000-8000-000000000001"
    headers = {"X-Device-Id": device_id}

    limit_hit = False
    for _ in range(70):
        resp = api_client.get(
            "/api/v1/media/proxy?u=https://scontent.cdninstagram.com/test.jpg", headers=headers
        )
        if resp.status_code == 429:
            data = resp.json()
            assert data["success"] is False
            assert data["error"]["code"] == "RATE_LIMITED"
            assert "Retry-After" in resp.headers
            assert int(resp.headers["Retry-After"]) >= 1
            limit_hit = True
            break

    assert limit_hit is True, "Expected 429 RATE_LIMITED after exceeding limiter quota"


def test_daily_scan_caps(api_client: TestClient, db_session: Session):
    """Daily scan cap returns 429 DAILY_LIMIT_REACHED with resets_at when cap is exceeded."""
    device_id = "00000000-0000-4000-8000-000000000002"
    headers = {"X-Device-Id": device_id}
    settings = get_settings()

    counter_repo = CounterRepository(db_session, settings)
    for _ in range(settings.DAILY_SCANS_PER_DEVICE):
        counter_repo.record_scan_consumed(device_id, ip_hash="test_ip_hash")
    db_session.commit()

    resp = api_client.post(
        "/api/v1/vibes",
        headers=headers,
        json={"profile": "new_unscanned_user", "depth": "quick", "tone": "wholesome"},
    )
    assert resp.status_code == 429
    body = resp.json()
    assert body["success"] is False
    assert body["error"]["code"] == "DAILY_LIMIT_REACHED"
    assert "resets_at" in body["error"]["details"]
    assert body["error"]["details"]["scope"] == "scan"


# =============================================================================
# 3. Media Proxy Security: Allow-lists, SSRF, Limits, Placeholders
# =============================================================================
def test_media_proxy_rejects_non_instagram_host(api_client: TestClient):
    """Media proxy rejects non-Instagram CDN domains with 422 MEDIA_FORBIDDEN_HOST."""
    headers = {"X-Device-Id": "00000000-0000-4000-8000-000000000003"}
    resp = api_client.get("/api/v1/media/proxy?u=https://evil.com/malicious.jpg", headers=headers)
    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "MEDIA_FORBIDDEN_HOST"


def test_media_proxy_blocks_private_ip_ssrf(api_client: TestClient):
    """Media proxy blocks loopback/private IP addresses (SSRF prevention)."""
    headers = {"X-Device-Id": "00000000-0000-4000-8000-000000000003"}
    # 127.0.0.1
    resp = api_client.get("/api/v1/media/proxy?u=http://127.0.0.1/admin.png", headers=headers)
    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "MEDIA_FORBIDDEN_HOST"

    # 169.254.169.254 (metadata service)
    resp2 = api_client.get(
        "/api/v1/media/proxy?u=http://169.254.169.254/latest/meta-data", headers=headers
    )
    assert resp2.status_code == 422
    assert resp2.json()["error"]["code"] == "MEDIA_FORBIDDEN_HOST"


def test_media_proxy_blocks_non_http_schemes(api_client: TestClient):
    """Media proxy rejects file://, ftp:// or javascript: schemes."""
    headers = {"X-Device-Id": "00000000-0000-4000-8000-000000000003"}
    resp = api_client.get("/api/v1/media/proxy?u=file:///etc/passwd", headers=headers)
    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "MEDIA_FORBIDDEN_HOST"


def test_media_proxy_allowed_host_placeholder_in_testing(api_client: TestClient):
    """Allowed Instagram CDN domain returns 200 with fallback SVG in test environment."""
    headers = {"X-Device-Id": "00000000-0000-4000-8000-000000000003"}
    resp = api_client.get(
        "/api/v1/media/proxy?u=https://scontent.cdninstagram.com/v/t51.2885-15/pic.jpg",
        headers=headers,
    )
    assert resp.status_code == 200
    assert "image/svg+xml" in resp.headers["content-type"]
    assert b"<svg" in resp.content


def test_media_proxy_disk_cache_and_oversized_handling(
    api_client: TestClient, db_session: Session, tmp_path: Path, monkeypatch
):
    """Media proxy writes to disk cache and handles oversized files."""
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("DEMO_MODE", "false")
    monkeypatch.setenv("GROQ_API_KEY", "mock_groq_key")
    get_settings.cache_clear()

    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.headers = {"Content-Type": "image/jpeg"}
    mock_resp.iter_bytes.return_value = [b"x" * (2 * 1024 * 1024), b"x" * (2 * 1024 * 1024)]

    with patch("backend.app.api.routes.media.httpx.Client") as mock_client_cls:
        mock_client = MagicMock()
        mock_client.stream.return_value.__enter__.return_value = mock_resp
        mock_client_cls.return_value.__enter__.return_value = mock_client

        headers = {"X-Device-Id": "00000000-0000-4000-8000-000000000003"}
        resp = api_client.get(
            "/api/v1/media/proxy?u=https://scontent.cdninstagram.com/test_mock_fetch/too_big.jpg",
            headers=headers,
        )
        assert resp.status_code == 422
        assert resp.json()["error"]["code"] == "MEDIA_TOO_LARGE"

    # Successful stream commits MediaAsset row and writes disk cache
    ok_resp = MagicMock()
    ok_resp.status_code = 200
    ok_resp.headers = {"Content-Type": "image/png", "Content-Length": "11"}
    ok_resp.iter_bytes.return_value = [b"hello_image"]

    with patch("backend.app.api.routes.media.httpx.Client") as mock_client_cls:
        mock_client = MagicMock()
        mock_client.stream.return_value.__enter__.return_value = ok_resp
        mock_client_cls.return_value.__enter__.return_value = mock_client

        headers = {"X-Device-Id": "00000000-0000-4000-8000-000000000003"}
        resp_ok = api_client.get(
            "/api/v1/media/proxy?u=https://scontent.cdninstagram.com/test_mock_fetch/ok.png",
            headers=headers,
        )
        assert resp_ok.status_code == 200
        assert resp_ok.content == b"hello_image"
        assert resp_ok.headers.get("X-Proxy-Cache") == "MISS"

        # Second request hits disk cache and reads committed MediaAsset content_type
        resp_hit = api_client.get(
            "/api/v1/media/proxy?u=https://scontent.cdninstagram.com/test_mock_fetch/ok.png",
            headers=headers,
        )
        assert resp_hit.status_code == 200
        assert resp_hit.headers.get("X-Proxy-Cache") == "HIT"
        assert resp_hit.headers.get("content-type") == "image/png"


# =============================================================================
# 4. Transactional Opt-Out (`DELETE /profiles/{username}/data`)
# =============================================================================
def test_opt_out_deletes_files_and_cascades_database(
    api_client: TestClient, db_session: Session, tmp_path: Path
):
    """Opt-out deletes cached media on disk, cascades all database rows, and leaves username unblacklisted."""
    device_id = "00000000-0000-4000-8000-000000000004"
    headers = {"X-Device-Id": device_id}
    username = "privacy_user_test"

    profile = Profile(username=username, profile_url=f"https://instagram.com/{username}")
    db_session.add(profile)
    db_session.flush()

    cache_file = tmp_path / "cached_avatar.bin"
    cache_file.write_bytes(b"avatar_image_bytes")

    media_asset = MediaAsset(
        url_hash=hashlib.sha256(b"https://instagram.com/avatar.jpg").hexdigest(),
        profile_id=profile.id,
        file_path=str(cache_file),
        content_type="image/jpeg",
        bytes=len(b"avatar_image_bytes"),
    )
    db_session.add(media_asset)

    coll = Collection(
        profile_id=profile.id,
        mode="standard",
        status="completed",
        expires_at=datetime.now(UTC) + timedelta(days=30),
    )
    db_session.add(coll)
    db_session.flush()

    vibe = Vibe(
        public_id="00000000-0000-4000-8000-000000000010",
        profile_id=profile.id,
        collection_id=coll.id,
        device_id=device_id,
        depth="quick",
        tone_requested="wholesome",
        tone_applied="wholesome",
        status="completed",
    )
    db_session.add(vibe)
    db_session.commit()

    assert cache_file.exists()

    del_resp = api_client.delete(f"/api/v1/profiles/{username}/data", headers=headers)
    assert del_resp.status_code == 200
    del_body = del_resp.json()
    assert del_body["success"] is True
    assert del_body["data"]["deleted"] is True
    assert del_body["data"]["collections_deleted"] == 1
    assert del_body["data"]["vibes_deleted"] == 1

    assert not cache_file.exists()

    assert db_session.scalars(select(Profile).where(Profile.username == username)).first() is None
    assert db_session.scalars(select(Collection).where(Collection.id == coll.id)).first() is None
    assert db_session.scalars(select(Vibe).where(Vibe.public_id == vibe.public_id)).first() is None

    # Opted-out profile is NOT blacklisted: can be scanned again normally
    scan_resp = api_client.post(
        "/api/v1/vibes",
        headers=headers,
        json={"profile": username, "depth": "quick", "tone": "wholesome"},
    )
    assert scan_resp.status_code == 202
    assert scan_resp.json()["success"] is True


# =============================================================================
# 5. Purge Job: Expired Collections, Orphaned Media, Old Counters
# =============================================================================
def test_purge_service_removes_expired_data_and_old_counters(db_session: Session, tmp_path: Path):
    """PurgeService cleans expired collections, unreferenced media files, and counters older than 7 days."""
    now = datetime.now(UTC)
    settings = get_settings()

    profile = Profile(username="purge_test_user")
    db_session.add(profile)
    db_session.flush()

    expired_coll = Collection(
        profile_id=profile.id,
        mode="standard",
        status="completed",
        expires_at=now - timedelta(days=1),
    )
    db_session.add(expired_coll)

    mfile = tmp_path / "purge_media.bin"
    mfile.write_bytes(b"expired_media")
    asset = MediaAsset(
        url_hash="hash_purge_test",
        profile_id=profile.id,
        file_path=str(mfile),
        content_type="image/jpeg",
        bytes=13,
        last_accessed_at=now - timedelta(days=40),
    )
    db_session.add(asset)

    old_counter = ScanCounter(
        counter=CounterKind.SCAN.value,
        scope=CounterScope.DEVICE.value,
        scope_key="dev_123",
        day=(now - timedelta(days=10)).date(),
        count=5,
    )
    recent_counter = ScanCounter(
        counter=CounterKind.SCAN.value,
        scope=CounterScope.DEVICE.value,
        scope_key="dev_123",
        day=now.date(),
        count=2,
    )
    db_session.add_all([old_counter, recent_counter])
    db_session.commit()

    old_counter_day = old_counter.day
    recent_counter_day = recent_counter.day

    purge_service = PurgeService(db_session, settings)
    stats = purge_service.run_purge()

    assert stats["expired_collections_purged"] >= 1
    assert stats["expired_profiles_purged"] >= 1
    assert stats["media_files_deleted"] >= 1
    assert stats["old_counters_purged"] >= 1

    assert db_session.scalars(select(Profile).where(Profile.id == profile.id)).first() is None
    assert (
        db_session.scalars(select(Collection).where(Collection.id == expired_coll.id)).first()
        is None
    )
    assert not mfile.exists()
    assert (
        db_session.scalars(select(ScanCounter).where(ScanCounter.day == old_counter_day)).first()
        is None
    )
    assert (
        db_session.scalars(select(ScanCounter).where(ScanCounter.day == recent_counter_day)).first()
        is not None
    )


def test_worker_executes_purge_job(db_session: Session):
    """Worker engine processes JobType.PURGE and marks it COMPLETED."""
    purge_job = Job(
        job_type=JobType.PURGE.value,
        status=JobStatus.QUEUED.value,
        run_after=datetime.now(UTC) - timedelta(seconds=1),
        created_at=datetime.now(UTC),
    )
    db_session.add(purge_job)
    db_session.commit()

    maker = sessionmaker(bind=db_session.get_bind())
    engine = WorkerLoop(db_session_factory=maker)
    processed = engine.run_one_cycle()
    assert processed is True

    db_session.refresh(purge_job)
    assert purge_job.status == JobStatus.COMPLETED.value
    assert "expired_collections_purged" in (purge_job.error_message or "")


# =============================================================================
# 6. Security Headers & CSP
# =============================================================================
def test_security_headers_present(api_client: TestClient):
    """Every HTTP response contains required security headers and CSP."""
    resp = api_client.get("/health")
    assert resp.status_code == 200
    headers = resp.headers

    assert headers.get("X-Content-Type-Options") == "nosniff"
    assert headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"
    assert headers.get("X-Frame-Options") == "DENY"
    csp = headers.get("Content-Security-Policy", "")
    assert "default-src 'self'" in csp
    assert "frame-ancestors 'none'" in csp
    assert "https://fonts.googleapis.com" in csp
