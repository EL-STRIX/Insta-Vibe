"""Tests for Feature 5: Dynamic OpenGraph Rich Link Previews (/share/{vibe_id})."""

from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from backend.app.core.constants import JobStatus, ReportState
from backend.app.db.models.ai import AIReport, VibeReport
from backend.app.db.models.vibe import Vibe

DEVICE_A = "11111111-1111-4111-8111-111111111111"


def test_share_og_unknown_vibe_returns_default_tags(api_client: TestClient):
    """GET /share/{unknown} returns 200 HTML with safe default OpenGraph meta tags."""
    res = api_client.get("/share/does-not-exist-123")
    assert res.status_code == 200
    assert "text/html" in res.headers.get("content-type", "")
    assert 'property="og:title" content="InstaVibe — Your grid, developed"' in res.text
    assert 'property="og:site_name" content="InstaVibe"' in res.text


def test_share_og_completed_vibe_escapes_html_and_injects_metadata(
    api_client: TestClient, db_session: Session
):
    """GET /share/{vibe_id} injects handle, archetype, score, and escapes quotes/tags."""
    create_res = api_client.post(
        "/api/v1/vibes",
        headers={"X-Device-Id": DEVICE_A},
        json={"profile": "og_preview_user", "depth": "quick", "tone": "medium"},
    )
    assert create_res.status_code == 202
    vibe_id = create_res.json()["data"]["vibe_id"]

    vibe = db_session.query(Vibe).filter(Vibe.public_id == vibe_id).one()
    vibe.status = JobStatus.COMPLETED.value
    vibe.report_state = ReportState.READY.value
    report = AIReport(
        collection_id=vibe.collection_id,
        tone="medium",
        version=1,
        prompt_version=2,
        model_name="test-model",
        state=ReportState.READY.value,
        report_data={
            "vibe_score": 84,
            "archetype": {"name": 'The "Cinema" Poet'},
            "tldr": "Pure aesthetic energy <script>alert(1)</script> on the grid.",
        },
    )
    db_session.add(report)
    db_session.flush()
    db_session.add(VibeReport(vibe_id=vibe.id, report_id=report.id))
    db_session.commit()

    res = api_client.get(f"/share/{vibe_id}")
    assert res.status_code == 200
    html_body = res.text
    assert "@og_preview_user" in html_body
    assert "84/100" in html_body
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html_body
    assert "<script>alert(1)</script>" not in html_body
