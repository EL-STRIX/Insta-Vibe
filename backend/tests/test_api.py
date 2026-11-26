"""Comprehensive test suite for InstaVibe API v2.0 / v2.1 endpoints (Phase 6 Gate)."""

import socket
import uuid
from datetime import UTC, datetime, timedelta
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.constants import (
    AnalysisStageKind,
    JobStatus,
    ModuleClass,
    ModuleStatus,
    ReportState,
)
from backend.app.db.models.ai import AIReport, AnalysisStage
from backend.app.db.models.content import Post
from backend.app.db.models.module_result import ModuleResult
from backend.app.db.models.operational import ScanCounter, SystemState
from backend.app.db.models.profile import Collection, Profile
from backend.app.db.models.statistics import Statistic
from backend.app.db.models.vibe import Vibe

DEVICE_A = "11111111-1111-4111-8111-111111111111"
DEVICE_B = "22222222-2222-4222-8222-222222222222"


# =============================================================================
# 1. Device ID Header Validation (API §2, §8)
# =============================================================================
def test_device_id_validation(api_client: TestClient):
    """Missing or malformed X-Device-Id returns 400 DEVICE_ID_REQUIRED."""
    # Missing header
    res = api_client.post("/api/v1/vibes", json={"profile": "cozy_corner"})
    assert res.status_code == 400
    body = res.json()
    assert body["success"] is False
    assert body["error"]["code"] == "DEVICE_ID_REQUIRED"

    # Malformed UUID
    res = api_client.post(
        "/api/v1/vibes",
        headers={"X-Device-Id": "not-a-valid-uuid"},
        json={"profile": "cozy_corner"},
    )
    assert res.status_code == 400
    assert res.json()["error"]["code"] == "DEVICE_ID_REQUIRED"


# =============================================================================
# 2. Profile Validation (API §4.1, §8)
# =============================================================================
def test_invalid_profile_validation(api_client: TestClient):
    """Invalid Instagram handles or URLs return 422 INVALID_PROFILE."""
    headers = {"X-Device-Id": DEVICE_A}

    # Invalid handle with invalid chars
    res = api_client.post("/api/v1/vibes", headers=headers, json={"profile": "user!name*"})
    assert res.status_code == 422
    assert res.json()["error"]["code"] == "INVALID_PROFILE"

    # Handle ending with '.'
    res = api_client.post("/api/v1/vibes", headers=headers, json={"profile": "username."})
    assert res.status_code == 422
    assert res.json()["error"]["code"] == "INVALID_PROFILE"

    # Direct link to explore or stories (not a profile)
    res = api_client.post(
        "/api/v1/vibes",
        headers=headers,
        json={"profile": "https://www.instagram.com/explore/"},
    )
    assert res.status_code == 422
    assert res.json()["error"]["code"] == "INVALID_PROFILE"


# =============================================================================
# 3. Create Vibe & Main Polling Endpoint (API §4.1, §4.2)
# =============================================================================
def test_create_and_get_vibe(api_client: TestClient, db_session: Session):
    """A new vibe scan returns 202 Accepted and can be polled via GET /vibes/{id}."""
    headers = {"X-Device-Id": DEVICE_A}
    res = api_client.post(
        "/api/v1/vibes",
        headers=headers,
        json={
            "profile": "https://instagram.com/cozy_corner?hl=en",
            "tone": "medium",
            "depth": "quick",
        },
    )
    assert res.status_code == 202
    data = res.json()["data"]
    assert data["status"] == "queued"
    assert data["cached"] is False
    assert data["existing"] is False
    assert data["poll_after_ms"] == 1500
    vibe_id = data["vibe_id"]

    # Poll GET /vibes/{id}
    poll_res = api_client.get(f"/api/v1/vibes/{vibe_id}", headers=headers)
    assert poll_res.status_code == 200
    poll_data = poll_res.json()["data"]
    assert poll_data["vibe_id"] == vibe_id
    assert poll_data["status"] == "queued"
    assert poll_data["poll_after_ms"] == 1500
    assert poll_data["tone_requested"] == "medium"
    assert poll_data["depth"] == "quick"
    assert poll_data["collection"]["provider"] == "instaloader"
    assert poll_data["review_state"] == "none"
    assert len(poll_data["stages"]) == 7
    assert "completed" in poll_data["coverage_summary"]


# =============================================================================
# 4. In-flight Duplicate Handling (API §4.1)
# =============================================================================
def test_in_flight_duplicate(api_client: TestClient):
    """Submitting duplicate scan while one is queued/running returns 200 with existing: true."""
    headers = {"X-Device-Id": DEVICE_A}

    # First request
    res1 = api_client.post("/api/v1/vibes", headers=headers, json={"profile": "cozy_corner"})
    assert res1.status_code == 202
    vibe_id_1 = res1.json()["data"]["vibe_id"]

    # Second in-flight request
    res2 = api_client.post("/api/v1/vibes", headers=headers, json={"profile": "cozy_corner"})
    assert res2.status_code == 200
    data2 = res2.json()["data"]
    assert data2["existing"] is True
    assert data2["vibe_id"] == vibe_id_1


# =============================================================================
# 5. Cache Hit Behavior (API §4.1)
# =============================================================================
def test_cache_hit_behavior(api_client: TestClient, db_session: Session):
    """When a recent completed collection exists, new scan returns 200 cached: true."""
    headers = {"X-Device-Id": DEVICE_A}

    # Set up completed profile and collection
    profile = Profile(username="cached_user")
    db_session.add(profile)
    db_session.flush()

    coll = Collection(
        profile_id=profile.id,
        mode="standard",
        provider="instaloader",
        status=JobStatus.COMPLETED.value,
        completed_at=datetime.now(UTC),
        expires_at=datetime.now(UTC) + timedelta(days=30),
    )
    db_session.add(coll)
    db_session.flush()

    # Pre-existing ready report for medium tone
    report = AIReport(
        collection_id=coll.id,
        version=1,
        tone="medium",
        state=ReportState.READY.value,
        report_data={"tldr": "Cached report works."},
    )
    db_session.add(report)
    db_session.commit()

    # Request scan for cached_user
    res = api_client.post(
        "/api/v1/vibes",
        headers=headers,
        json={"profile": "cached_user", "tone": "medium", "depth": "quick"},
    )
    assert res.status_code == 200
    data = res.json()["data"]
    assert data["cached"] is True
    assert data["existing"] is False
    assert data["status"] == "completed"


# =============================================================================
# 6. Cooldown Active Response (API §4.1, §8)
# =============================================================================
def test_cooldown_active(api_client: TestClient, db_session: Session):
    """When collector is cooling down and no cache exists, return 503 COOLDOWN_ACTIVE."""
    # Set collector_cooldown in system_state
    cooldown_until = datetime(2030, 1, 1, 12, 0, 0, tzinfo=UTC).isoformat()
    state = SystemState(
        key="collector_cooldown",
        value={"cooldown_until": cooldown_until, "reason": "rate_limited"},
    )
    db_session.add(state)
    db_session.commit()

    headers = {"X-Device-Id": DEVICE_A}
    res = api_client.post("/api/v1/vibes", headers=headers, json={"profile": "brand_new_user"})
    assert res.status_code == 503
    body = res.json()
    assert body["success"] is False
    assert body["error"]["code"] == "COOLDOWN_ACTIVE"
    assert body["error"]["details"]["cooldown_until"] == cooldown_until
    assert "alternatives" in body["error"]["details"]


# =============================================================================
# 7. Daily Scan Caps (API §4.1, §8, TRD §9)
# =============================================================================
def test_daily_scan_limit_reached(api_client: TestClient, db_session: Session):
    """Exceeding DAILY_SCANS_PER_DEVICE returns 429 DAILY_LIMIT_REACHED with scope: scan."""
    today = datetime.now(UTC).date()
    # Insert 5 scans for DEVICE_A today
    counter = ScanCounter(
        counter="scan",
        scope="device",
        scope_key=DEVICE_A,
        day=today,
        count=5,
    )
    db_session.add(counter)
    db_session.commit()

    headers = {"X-Device-Id": DEVICE_A}
    res = api_client.post("/api/v1/vibes", headers=headers, json={"profile": "capped_user"})
    assert res.status_code == 429
    body = res.json()
    assert body["success"] is False
    assert body["error"]["code"] == "DAILY_LIMIT_REACHED"
    assert body["error"]["details"]["scope"] == "scan"
    assert "resets_at" in body["error"]["details"]


# =============================================================================
# 8. Ownership Isolation (API §2, §8)
# =============================================================================
def test_ownership_isolation(api_client: TestClient):
    """Device B querying Device A's vibe returns 404 NOT_FOUND (never 403)."""
    # Device A creates vibe
    resA = api_client.post(
        "/api/v1/vibes",
        headers={"X-Device-Id": DEVICE_A},
        json={"profile": "cozy_corner"},
    )
    vibe_id = resA.json()["data"]["vibe_id"]

    # Device B tries to access it
    resB = api_client.get(f"/api/v1/vibes/{vibe_id}", headers={"X-Device-Id": DEVICE_B})
    assert resB.status_code == 404
    assert resB.json()["error"]["code"] == "NOT_FOUND"

    # Device B tries to request report on Device A's vibe
    resB_report = api_client.get(
        f"/api/v1/vibes/{vibe_id}/reports", headers={"X-Device-Id": DEVICE_B}
    )
    assert resB_report.status_code == 404
    assert resB_report.json()["error"]["code"] == "NOT_FOUND"


# =============================================================================
# 9. List History for Device (API §4.3)
# =============================================================================
def test_list_device_vibes(api_client: TestClient):
    """GET /vibes returns paginated vibes strictly belonging to the device."""
    headers = {"X-Device-Id": DEVICE_A}
    api_client.post("/api/v1/vibes", headers=headers, json={"profile": "cozy_corner"})
    api_client.post("/api/v1/vibes", headers=headers, json={"profile": "luna_frames"})

    res = api_client.get("/api/v1/vibes?page=1&page_size=20", headers=headers)
    assert res.status_code == 200
    data = res.json()["data"]
    assert data["total"] >= 2
    assert len(data["items"]) >= 2
    item = data["items"][0]
    assert "vibe_id" in item
    assert "username" in item
    assert "tone_applied" in item


# =============================================================================
# 10. Profile Review Lifecycle (API §4.6)
# =============================================================================
def test_review_endpoints_lifecycle(api_client: TestClient, db_session: Session):
    """Test Profile Review 409 before ready, 202 pending, idempotent duplicate, and 200 cached."""
    headers = {"X-Device-Id": DEVICE_A}

    # 1. New vibe not ready yet -> 409 VIBE_NOT_READY
    create_res = api_client.post("/api/v1/vibes", headers=headers, json={"profile": "pixel_craft"})
    vibe_id = create_res.json()["data"]["vibe_id"]

    rev_not_ready = api_client.post(f"/api/v1/vibes/{vibe_id}/review", headers=headers)
    assert rev_not_ready.status_code == 409
    assert rev_not_ready.json()["error"]["code"] == "VIBE_NOT_READY"

    # 2. Mark vibe as completed with a collection
    vibe = db_session.scalars(select(Vibe).where(Vibe.public_id == vibe_id)).first()
    coll = Collection(
        profile_id=vibe.profile_id,
        mode="standard",
        provider="instaloader",
        status=JobStatus.COMPLETED.value,
        expires_at=datetime.now(UTC) + timedelta(days=30),
    )
    db_session.add(coll)
    db_session.flush()

    vibe.collection_id = coll.id
    vibe.status = JobStatus.COMPLETED.value
    db_session.commit()

    # 3. First review request -> 202 Accepted, review_state: pending
    rev_start = api_client.post(f"/api/v1/vibes/{vibe_id}/review", headers=headers)
    assert rev_start.status_code == 202
    assert rev_start.json()["data"]["review_state"] == "pending"

    # 4. Duplicate request while pending -> 202 Accepted (idempotent)
    rev_dup = api_client.post(f"/api/v1/vibes/{vibe_id}/review", headers=headers)
    assert rev_dup.status_code == 202
    assert rev_dup.json()["data"]["review_state"] == "pending"

    # 5. GET review while pending
    get_pending = api_client.get(f"/api/v1/vibes/{vibe_id}/review", headers=headers)
    assert get_pending.status_code == 200
    assert get_pending.json()["data"]["review_state"] == "pending"
    assert get_pending.json()["data"]["review"] is None

    # 6. Review finished and saved to analysis_stages
    stage = AnalysisStage(
        collection_id=coll.id,
        kind=AnalysisStageKind.REVIEW.value,
        batch_no=0,
        schema_version=2,
        prompt_version=2,
        input_hash="hash_123",
        output={"rating": {"overall": 80, "label": "Solid"}, "summary": "Great aesthetic."},
        fallback=False,
    )
    db_session.add(stage)
    db_session.commit()

    # 7. POST review after completion -> 200 OK (cached)
    rev_cached = api_client.post(f"/api/v1/vibes/{vibe_id}/review", headers=headers)
    assert rev_cached.status_code == 200
    assert rev_cached.json()["data"]["review_state"] == "ready"
    assert rev_cached.json()["data"]["review"]["rating"]["overall"] == 80

    # 8. GET review returns the full review object
    get_ready = api_client.get(f"/api/v1/vibes/{vibe_id}/review", headers=headers)
    assert get_ready.status_code == 200
    assert get_ready.json()["data"]["review_state"] == "ready"
    assert get_ready.json()["data"]["review"]["summary"] == "Great aesthetic."


def test_review_daily_cap(api_client: TestClient, db_session: Session):
    """Exceeding DAILY_REVIEWS_PER_DEVICE returns 429 DAILY_LIMIT_REACHED with scope: review."""
    headers = {"X-Device-Id": DEVICE_A}
    today = datetime.now(UTC).date()

    # Create completed vibe
    profile = Profile(username="reviewed_user")
    db_session.add(profile)
    db_session.flush()

    coll = Collection(
        profile_id=profile.id,
        mode="standard",
        provider="instaloader",
        status=JobStatus.COMPLETED.value,
        expires_at=datetime.now(UTC) + timedelta(days=30),
    )
    db_session.add(coll)
    db_session.flush()

    vibe = Vibe(
        public_id=str(uuid.uuid4()),
        device_id=DEVICE_A,
        profile_id=profile.id,
        collection_id=coll.id,
        depth="quick",
        tone_requested="medium",
        tone_applied="medium",
        status=JobStatus.COMPLETED.value,
    )
    db_session.add(vibe)

    # Insert 10 reviews for DEVICE_A today
    counter = ScanCounter(
        counter="review",
        scope="device",
        scope_key=DEVICE_A,
        day=today,
        count=10,
    )
    db_session.add(counter)
    db_session.commit()

    res = api_client.post(f"/api/v1/vibes/{vibe.public_id}/review", headers=headers)
    assert res.status_code == 429
    assert res.json()["error"]["code"] == "DAILY_LIMIT_REACHED"
    assert res.json()["error"]["details"]["scope"] == "review"


# =============================================================================
# 11. Glow-Up Comparison (API §4.5b)
# =============================================================================
def test_glowup_comparison(api_client: TestClient, db_session: Session):
    """Compare two scans for same profile; verify 422 GLOWUP_MISMATCH for different profiles."""
    headers = {"X-Device-Id": DEVICE_A}

    p1 = Profile(username="glowup_user")
    p2 = Profile(username="other_user")
    db_session.add_all([p1, p2])
    db_session.flush()

    now = datetime.now(UTC)
    exp = now + timedelta(days=30)
    c1 = Collection(
        profile_id=p1.id,
        mode="standard",
        provider="instaloader",
        completed_at=now,
        expires_at=exp,
        status="completed",
    )
    c2 = Collection(
        profile_id=p1.id,
        mode="standard",
        provider="instaloader",
        completed_at=now,
        expires_at=exp,
        status="completed",
    )
    c3 = Collection(
        profile_id=p2.id,
        mode="standard",
        provider="instaloader",
        completed_at=now,
        expires_at=exp,
        status="completed",
    )
    db_session.add_all([c1, c2, c3])
    db_session.flush()

    # Add statistics to c1 and c2
    s1 = Statistic(collection_id=c1.id, metric_key="vibe_score", value=80, is_estimate=False)
    s2 = Statistic(collection_id=c2.id, metric_key="vibe_score", value=70, is_estimate=False)
    db_session.add_all([s1, s2])

    v1 = Vibe(
        public_id=str(uuid.uuid4()),
        device_id=DEVICE_A,
        profile_id=p1.id,
        collection_id=c1.id,
        depth="quick",
        tone_requested="medium",
        tone_applied="medium",
        status="completed",
    )
    v2 = Vibe(
        public_id=str(uuid.uuid4()),
        device_id=DEVICE_A,
        profile_id=p1.id,
        collection_id=c2.id,
        depth="quick",
        tone_requested="medium",
        tone_applied="medium",
        status="completed",
    )
    v3 = Vibe(
        public_id=str(uuid.uuid4()),
        device_id=DEVICE_A,
        profile_id=p2.id,
        collection_id=c3.id,
        depth="quick",
        tone_requested="medium",
        tone_applied="medium",
        status="completed",
    )
    db_session.add_all([v1, v2, v3])
    db_session.commit()

    # Valid glow-up
    res = api_client.get(f"/api/v1/vibes/{v1.public_id}/glowup/{v2.public_id}", headers=headers)
    assert res.status_code == 200
    data = res.json()["data"]
    assert data["comparable"] is True
    assert data["vibe_score_delta"] == 10

    # Glow-up mismatch on different profiles
    mismatch_res = api_client.get(
        f"/api/v1/vibes/{v1.public_id}/glowup/{v3.public_id}", headers=headers
    )
    assert mismatch_res.status_code == 422
    assert mismatch_res.json()["error"]["code"] == "GLOWUP_MISMATCH"


# =============================================================================
# 12. Detail Endpoints: Modules, Posts, Statistics (API §6)
# =============================================================================
def test_modules_and_under_the_hood(api_client: TestClient, db_session: Session):
    """Test 22 modules registry list, unknown module 404, posts filtering, and statistics."""
    headers = {"X-Device-Id": DEVICE_A}

    profile = Profile(username="detail_user")
    db_session.add(profile)
    db_session.flush()

    coll = Collection(
        profile_id=profile.id,
        mode="standard",
        provider="instaloader",
        status=JobStatus.COMPLETED.value,
        expires_at=datetime.now(UTC) + timedelta(days=30),
    )
    db_session.add(coll)
    db_session.flush()

    # Add a module result
    mr = ModuleResult(
        collection_id=coll.id,
        module_key="posts",
        module_number=4,
        module_class=ModuleClass.DIRECT.value,
        status=ModuleStatus.COMPLETED.value,
        records_collected=12,
        sampling={"collected": 12, "limit": 24, "method": "recent"},
    )
    # Add a post
    post = Post(
        collection_id=coll.id,
        shortcode="POST123",
        post_type="image",
        caption="Vibe check",
        likes_count=100,
        comments_count=10,
    )
    # Add a stat
    stat = Statistic(
        collection_id=coll.id,
        metric_key="engagement_rate",
        value=3.5,
        sample_size=12,
        period="last 12 posts",
        is_estimate=True,
    )
    vibe = Vibe(
        public_id=str(uuid.uuid4()),
        device_id=DEVICE_A,
        profile_id=profile.id,
        collection_id=coll.id,
        depth="quick",
        tone_requested="medium",
        tone_applied="medium",
        status=JobStatus.COMPLETED.value,
    )
    db_session.add_all([mr, post, stat, vibe])
    db_session.commit()

    # 1. GET /modules (all 18 modules)
    res_mods = api_client.get(f"/api/v1/vibes/{vibe.public_id}/modules", headers=headers)
    assert res_mods.status_code == 200
    mods = res_mods.json()["data"]
    assert len(mods) == 18

    # 2. GET /modules/posts
    res_p = api_client.get(f"/api/v1/vibes/{vibe.public_id}/modules/posts", headers=headers)
    assert res_p.status_code == 200
    assert res_p.json()["data"]["key"] == "posts"
    assert res_p.json()["data"]["status"] == "completed"

    # 3. Unknown module key -> 404 MODULE_UNKNOWN
    res_unk = api_client.get(f"/api/v1/vibes/{vibe.public_id}/modules/fake_module", headers=headers)
    assert res_unk.status_code == 404
    assert res_unk.json()["error"]["code"] == "MODULE_UNKNOWN"

    # 4. GET /posts
    res_posts = api_client.get(f"/api/v1/vibes/{vibe.public_id}/posts?sort=likes", headers=headers)
    assert res_posts.status_code == 200
    assert len(res_posts.json()["data"]["items"]) == 1
    assert res_posts.json()["data"]["items"][0]["shortcode"] == "POST123"

    # 5. GET /statistics
    res_stats = api_client.get(f"/api/v1/vibes/{vibe.public_id}/statistics", headers=headers)
    assert res_stats.status_code == 200
    assert len(res_stats.json()["data"]) == 1
    assert res_stats.json()["data"][0]["key"] == "engagement_rate"


# =============================================================================
# 13. Public /meta Endpoint (API §7)
# =============================================================================
def test_public_meta_endpoint(api_client: TestClient):
    """GET /meta is public (no X-Device-Id required) and returns app metadata."""
    res = api_client.get("/api/v1/meta")
    assert res.status_code == 200
    data = res.json()["data"]
    assert data["app_version"] == "2.1.0"
    assert "daily_scans_per_device" in data["limits"]

    # Root alias also works
    res_root = api_client.get("/meta")
    assert res_root.status_code == 200


# =============================================================================
# 14. Media Proxy & Host Allow-list (API §7, Security §3)
# =============================================================================
def test_media_proxy_allowlist(api_client: TestClient):
    """Media proxy validates hostname against allow-list and rejects unauthorized hosts."""
    # Forbidden host -> 422 MEDIA_FORBIDDEN_HOST
    res_evil = api_client.get("/api/v1/media/proxy?u=https://malicious-site.com/image.jpg")
    assert res_evil.status_code == 422
    assert res_evil.json()["error"]["code"] == "MEDIA_FORBIDDEN_HOST"

    # SSRF protection against localhost
    res_local = api_client.get("/api/v1/media/proxy?u=http://127.0.0.1/private.png")
    assert res_local.status_code == 422
    assert res_local.json()["error"]["code"] == "MEDIA_FORBIDDEN_HOST"

    # Allowed host (returns placeholder in testing environment)
    res_ok = api_client.get("/api/v1/media/proxy?u=https://scontent.cdninstagram.com/avatar.jpg")
    assert res_ok.status_code == 200
    assert "image" in res_ok.headers.get("content-type", "")


# =============================================================================
# 15. Opt-Out Deletion (API §7, Database §9)
# =============================================================================
def test_opt_out_profile_deletion(api_client: TestClient, db_session: Session):
    """DELETE /profiles/{username}/data deletes profile and cascades all related rows."""
    headers = {"X-Device-Id": DEVICE_A}
    profile = Profile(username="optout_user")
    db_session.add(profile)
    db_session.flush()

    coll = Collection(
        profile_id=profile.id,
        mode="standard",
        provider="instaloader",
        status=JobStatus.COMPLETED.value,
        expires_at=datetime.now(UTC) + timedelta(days=30),
    )
    db_session.add(coll)
    db_session.flush()

    vibe = Vibe(
        public_id=str(uuid.uuid4()),
        device_id=DEVICE_A,
        profile_id=profile.id,
        collection_id=coll.id,
        depth="quick",
        tone_requested="medium",
        tone_applied="medium",
        status="completed",
    )
    db_session.add(vibe)
    db_session.commit()

    # Call opt-out deletion
    del_res = api_client.delete("/api/v1/profiles/optout_user/data", headers=headers)
    assert del_res.status_code == 200
    assert del_res.json()["data"]["deleted"] is True
    assert del_res.json()["data"]["collections_deleted"] == 1

    # Verify rows no longer exist in DB
    assert (
        db_session.scalars(select(Profile).where(Profile.username == "optout_user")).first() is None
    )
    assert db_session.scalars(select(Collection).where(Collection.id == coll.id)).first() is None
    assert db_session.scalars(select(Vibe).where(Vibe.id == vibe.id)).first() is None


# =============================================================================
# 16. Network Isolation: No Live Instagram or Groq in API (Gate requirement)
# =============================================================================
def test_api_network_isolation(api_client: TestClient):
    """Verify that calling API endpoints never attempts live external network sockets."""

    def blocked_connect(self, *args, **kwargs):
        raise RuntimeError("Network access blocked! API should never contact external network.")

    with patch.object(socket.socket, "connect", side_effect=blocked_connect):
        headers = {"X-Device-Id": DEVICE_A}
        # Post vibe
        res = api_client.post("/api/v1/vibes", headers=headers, json={"profile": "cozy_corner"})
        assert res.status_code == 202

        # Get meta
        meta_res = api_client.get("/api/v1/meta")
        assert meta_res.status_code == 200


# =============================================================================
# 17. End-to-End Demo Scan Polled to Completion (Gate Requirement)
# =============================================================================
def test_demo_scan_polled_to_completion(api_client: TestClient, db_session: Session):
    """A demo scan can be created and polled to completion through the API alone."""
    from backend.app.worker.worker import WorkerLoop

    headers = {"X-Device-Id": DEVICE_A}

    # 1. Start scan via API
    create_res = api_client.post(
        "/api/v1/vibes",
        headers=headers,
        json={"profile": "cozy_corner", "tone": "wholesome", "depth": "quick"},
    )
    assert create_res.status_code == 202
    vibe_id = create_res.json()["data"]["vibe_id"]

    # 2. Worker executes collection pipeline in demo mode
    worker = WorkerLoop(db_session_factory=lambda: db_session)
    did_collect = worker.run_one_cycle()
    assert did_collect is True

    # 3. Worker executes queued AI analysis job (stubbed in Phase 6)
    did_ai = worker.run_one_cycle()
    assert did_ai is True

    # 4. Poll via API
    poll_res = api_client.get(f"/api/v1/vibes/{vibe_id}", headers=headers)
    assert poll_res.status_code == 200
    data = poll_res.json()["data"]

    assert data["status"] == "completed"
    assert data["poll_after_ms"] is None  # Stops polling at completed
    assert data["collection"]["provider"] == "instaloader"
    assert data["collection"]["posts_collected"] > 0
    assert data["coverage_summary"]["completed"] > 0
    assert data["review_state"] == "none"
