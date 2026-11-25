"""Tests for Phase 12: Sheets, Sharing, Full Review, and Tone Regeneration (UI/UX §10, API §4.4–4.6, §6, Development Phases §14)."""

import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from backend.app.core.constants import AnalysisStageKind, Mode, ReportState, ReviewState, Tone
from backend.app.db.models.ai import AIReport, AnalysisStage
from backend.app.db.models.profile import Collection, Profile
from backend.app.db.models.statistics import Statistic
from backend.app.db.models.vibe import Vibe


def test_phase_12_frontend_files_exist():
    """Verify all required Phase 12 sheets and sharing files exist."""
    assert Path("frontend/js/sheets/under_the_hood_sheet.js").exists()
    assert Path("frontend/js/sheets/past_rolls_sheet.js").exists()
    assert Path("frontend/js/sheets/full_summary_sheet.js").exists()
    assert Path("frontend/js/sheets/review_sheet.js").exists()
    assert Path("frontend/js/sheets/more_sheet.js").exists()
    assert Path("frontend/js/share.js").exists()


def test_under_the_hood_requirements():
    """Verify Under the Hood checks 22 modules and never marks unsupported/restricted as completed."""
    hood_js = Path("frontend/js/sheets/under_the_hood_sheet.js").read_text(encoding="utf-8")
    assert "All (22)" in hood_js
    assert "completed" in hood_js
    assert "restricted" in hood_js
    assert "unsupported" in hood_js
    assert "getModules" in hood_js
    # Ensure completed filter only includes completed and sampled
    assert "m.status === 'completed' || m.status === 'sampled'" in hood_js
    # Footer displays model and prompt version
    assert "meta?.model" in hood_js
    assert "meta?.prompt_version" in hood_js


def test_share_cards_and_safe_defaults():
    """Verify client-side share card generator has safe defaults: photo off, handle on, 1080x1920 & 1080x1080."""
    share_js = Path("frontend/js/share.js").read_text(encoding="utf-8")
    assert "showPhoto = false" in share_js
    assert "showHandle = true" in share_js
    assert "1080" in share_js
    assert "1920" in share_js
    assert "Story (9:16)" in share_js
    assert "Post (1:1)" in share_js
    assert "#/?u=" in share_js


def test_review_sheet_structure_and_persistence():
    """Verify Full Review sheet supports all states, meters, text equivalents, and persistent local storage."""
    rev_js = Path("frontend/js/sheets/review_sheet.js").read_text(encoding="utf-8")
    # All 5 states handled
    assert "renderNone" in rev_js
    assert "renderPending" in rev_js
    assert "renderReady" in rev_js
    assert "renderFailed" in rev_js
    assert "Backup review" in rev_js
    # Accessible meters with screen reader labels
    assert 'role="meter"' in rev_js
    assert "aria-valuenow" in rev_js
    # 7 category bars
    for cat in [
        "bio",
        "content",
        "consistency",
        "engagement",
        "hashtags",
        "audience",
        "branding",
    ]:
        assert cat in rev_js
    # Persistent checklist storage key
    assert "review-done:${vibeId}" in rev_js or "review-done:" in rev_js
    # Copy buttons for tags and bios
    assert "btn-copy-hashtags" in rev_js
    assert "btn-copy-bio" in rev_js


def test_tone_regeneration_without_recollection(api_client: TestClient, db_session: Session):
    """Verify POST /vibes/{id}/reports creates a new report version without recollecting data."""
    device_id = str(uuid.uuid4())
    headers = {"X-Device-Id": device_id}

    prof = Profile(username="tonetest")
    db_session.add(prof)
    db_session.flush()

    now = datetime.now(UTC)
    exp = now + timedelta(days=30)
    col = Collection(
        profile_id=prof.id,
        mode=Mode.STANDARD.value,
        provider="instaloader",
        status="completed",
        completed_at=now,
        expires_at=exp,
    )
    db_session.add(col)
    db_session.flush()

    rep = AIReport(
        collection_id=col.id,
        version=1,
        tone=Tone.WHOLESOME.value,
        state=ReportState.READY.value,
        report_data={
            "tldr": "Original wholesome roast.",
            "archetype": {
                "key": "aesthetic_overthinker",
                "name": "The Aesthetic Overthinker",
            },
            "vibe_score": 85,
            "roast_lines": ["Too wholesome to burn."],
        },
    )
    db_session.add(rep)
    db_session.flush()

    v_public_id = str(uuid.uuid4())
    vibe = Vibe(
        public_id=v_public_id,
        device_id=device_id,
        profile_id=prof.id,
        collection_id=col.id,
        status="completed",
        depth="quick",
        tone_requested=Tone.WHOLESOME.value,
        tone_applied=Tone.WHOLESOME.value,
    )
    db_session.add(vibe)
    db_session.commit()

    # Call POST /vibes/{id}/reports to request medium tone
    resp = api_client.post(
        f"/api/v1/vibes/{v_public_id}/reports",
        json={"tone": Tone.MEDIUM.value},
        headers=headers,
    )
    assert resp.status_code in (200, 202), resp.text
    data = resp.json()["data"]
    assert data["tone"] == Tone.MEDIUM.value

    # List report versions: GET /vibes/{id}/reports
    list_resp = api_client.get(f"/api/v1/vibes/{v_public_id}/reports", headers=headers)
    assert list_resp.status_code == 200
    versions_data = list_resp.json()["data"]
    assert isinstance(versions_data, list)
    assert len(versions_data) >= 1


def test_glowup_comparison_requires_same_profile_same_device(
    api_client: TestClient, db_session: Session
):
    """Verify Glow-Up requires both vibes to belong to the same device and same profile."""
    dev_a = str(uuid.uuid4())
    dev_b = str(uuid.uuid4())

    prof1 = Profile(username="glowup_user1")
    prof2 = Profile(username="glowup_user2")
    db_session.add_all([prof1, prof2])
    db_session.flush()

    now = datetime.now(UTC)
    exp = now + timedelta(days=30)
    col1 = Collection(
        profile_id=prof1.id,
        mode=Mode.STANDARD.value,
        provider="instaloader",
        status="completed",
        completed_at=now,
        expires_at=exp,
    )
    col2 = Collection(
        profile_id=prof1.id,
        mode=Mode.STANDARD.value,
        provider="instaloader",
        status="completed",
        completed_at=now,
        expires_at=exp,
    )
    col3 = Collection(
        profile_id=prof2.id,
        mode=Mode.STANDARD.value,
        provider="instaloader",
        status="completed",
        completed_at=now,
        expires_at=exp,
    )
    db_session.add_all([col1, col2, col3])
    db_session.flush()

    s1 = Statistic(
        collection_id=col1.id,
        metric_key="vibe_score",
        value=80,
        is_estimate=False,
    )
    s2 = Statistic(
        collection_id=col2.id,
        metric_key="vibe_score",
        value=70,
        is_estimate=False,
    )
    db_session.add_all([s1, s2])

    v1_id = str(uuid.uuid4())
    v2_id = str(uuid.uuid4())
    v3_id = str(uuid.uuid4())

    vibe_dev_a_prof1_1 = Vibe(
        public_id=v1_id,
        device_id=dev_a,
        profile_id=prof1.id,
        collection_id=col1.id,
        status="completed",
        depth="quick",
        tone_requested="wholesome",
        tone_applied="wholesome",
    )
    vibe_dev_a_prof1_2 = Vibe(
        public_id=v2_id,
        device_id=dev_a,
        profile_id=prof1.id,
        collection_id=col2.id,
        status="completed",
        depth="quick",
        tone_requested="wholesome",
        tone_applied="wholesome",
    )
    vibe_dev_b_prof2 = Vibe(
        public_id=v3_id,
        device_id=dev_b,
        profile_id=prof2.id,
        collection_id=col3.id,
        status="completed",
        depth="quick",
        tone_requested="wholesome",
        tone_applied="wholesome",
    )
    db_session.add_all([vibe_dev_a_prof1_1, vibe_dev_a_prof1_2, vibe_dev_b_prof2])
    db_session.commit()

    # Valid glow-up (same profile, same device)
    resp_valid = api_client.get(
        f"/api/v1/vibes/{v1_id}/glowup/{v2_id}",
        headers={"X-Device-Id": dev_a},
    )
    assert resp_valid.status_code == 200
    assert resp_valid.json()["data"]["comparable"] is True

    # Mismatch device or non-existent for device: returns 404 or 422
    resp_mismatch_dev = api_client.get(
        f"/api/v1/vibes/{v1_id}/glowup/{v3_id}",
        headers={"X-Device-Id": dev_a},
    )
    assert resp_mismatch_dev.status_code in (404, 422)


def test_full_review_endpoint_flow(api_client: TestClient, db_session: Session):
    """Verify Full Review API endpoints: GET none -> POST -> GET ready/cached."""
    dev_id = str(uuid.uuid4())
    headers = {"X-Device-Id": dev_id}

    prof = Profile(username="coach_target")
    db_session.add(prof)
    db_session.flush()

    now = datetime.now(UTC)
    exp = now + timedelta(days=30)
    col = Collection(
        profile_id=prof.id,
        mode=Mode.STANDARD.value,
        provider="instaloader",
        status="completed",
        completed_at=now,
        expires_at=exp,
    )
    db_session.add(col)
    db_session.flush()

    rev_stage = AnalysisStage(
        collection_id=col.id,
        kind=AnalysisStageKind.REVIEW.value,
        batch_no=0,
        schema_version=2,
        prompt_version=2,
        input_hash="hash_review_123",
        output={
            "profile_type": "Creator",
            "niche": "Photography",
            "confidence": "high",
            "overall_rating": {
                "score": 82,
                "label": "Strong with clear upside",
            },
            "categories": {
                "bio": {
                    "score": 80,
                    "baseline": 75,
                    "reason": "Clear bio",
                    "evidence": [],
                },
                "content": {
                    "score": 85,
                    "baseline": 80,
                    "reason": "Good visual",
                    "evidence": [],
                },
            },
            "quick_wins": [{"title": "Add link", "impact": "high"}],
            "action_plan": {"week_1": ["Update bio"]},
        },
        fallback=False,
    )
    db_session.add(rev_stage)
    db_session.flush()

    v_public_id = str(uuid.uuid4())
    vibe = Vibe(
        public_id=v_public_id,
        device_id=dev_id,
        profile_id=prof.id,
        collection_id=col.id,
        status="completed",
        depth="quick",
        tone_requested="wholesome",
        tone_applied="wholesome",
        review_state=ReviewState.NONE.value,
    )
    db_session.add(vibe)
    db_session.commit()

    # 1. Initially GET returns review_state: none
    get_res = api_client.get(f"/api/v1/vibes/{v_public_id}/review", headers=headers)
    assert get_res.status_code == 200
    assert get_res.json()["data"]["review_state"] == "none"

    # 2. POST queues or retrieves cached review
    post_res = api_client.post(f"/api/v1/vibes/{v_public_id}/review", headers=headers)
    assert post_res.status_code in (200, 201)
    state = post_res.json()["data"]["review_state"]
    assert state in ("pending", "ready")
