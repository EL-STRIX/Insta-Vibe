"""Tests for Feature 1: Head-to-Head Vibe Battle & Compatibility Match."""

from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from backend.app.core.constants import JobStatus, ReportState
from backend.app.db.models.ai import AIReport, VibeReport
from backend.app.db.models.vibe import Vibe
from backend.app.stats.battle import compute_vibe_battle

DEVICE_A = "11111111-1111-4111-8111-111111111111"


def test_compute_vibe_battle_identical_and_contrasting():
    """compute_vibe_battle returns bounded, distinct compatibility and axis winners."""
    base_radar = {
        "main_char": 80,
        "aesthetic": 75,
        "consistency": 70,
        "chaos": 30,
        "hype": 65,
        "mystery": 40,
    }
    res_same = compute_vibe_battle(
        {
            "handle": "alpha_user",
            "vibe_score": 78,
            "archetype_title": "Aesthetic Curator",
            "radar": base_radar,
        },
        {
            "handle": "beta_user",
            "vibe_score": 76,
            "archetype_title": "Aesthetic Curator",
            "radar": base_radar,
        },
    )
    assert res_same["compatibility_score"] >= 85
    assert res_same["compatibility_tier"] == "Soulmate Algorithm"
    assert len(res_same["axis_battles"]) == 6
    assert len(res_same["duo_roast"]) == 3
    assert len(res_same["duo_verdict"]) > 10

    res_diff = compute_vibe_battle(
        {
            "handle": "chaos_kid",
            "vibe_score": 88,
            "archetype_title": "Unhinged Poster",
            "radar": {
                "main_char": 95,
                "aesthetic": 20,
                "consistency": 15,
                "chaos": 95,
                "hype": 90,
                "mystery": 10,
            },
        },
        {
            "handle": "quiet_poet",
            "vibe_score": 42,
            "archetype_title": "The Photo Dump Poet",
            "radar": {
                "main_char": 25,
                "aesthetic": 88,
                "consistency": 85,
                "chaos": 10,
                "hype": 15,
                "mystery": 92,
            },
        },
    )
    assert 5 <= res_diff["compatibility_score"] <= 99
    assert res_diff["compatibility_score"] < res_same["compatibility_score"]
    assert res_diff["overall_winner"] == "a"
    assert res_diff["winner_handle"] == "@chaos_kid"


def test_compute_vibe_battle_zero_radar_safe():
    """Zeroed or missing radar axes never divide by zero."""
    res = compute_vibe_battle(
        {"handle": "empty_a", "vibe_score": 0, "radar": {}},
        {"handle": "empty_b", "vibe_score": 0, "radar": {"main_char": 0}},
    )
    assert 5 <= res["compatibility_score"] <= 99
    assert len(res["axis_battles"]) == 6


def test_battle_api_rejects_same_handle(api_client: TestClient):
    """POST /api/v1/battle rejects two identical handles."""
    res = api_client.post(
        "/api/v1/battle",
        headers={"X-Device-Id": DEVICE_A},
        json={
            "profile_a": "@same_user",
            "profile_b": "same_user",
            "depth": "quick",
            "tone": "medium",
        },
    )
    assert res.status_code == 400
    body = res.json()
    assert body["success"] is False


def test_battle_api_lifecycle_developing_and_completed(api_client: TestClient, db_session: Session):
    """POST /api/v1/battle -> GET /api/v1/battle/{a}/{b} returns developing then completed."""
    res = api_client.post(
        "/api/v1/battle",
        headers={"X-Device-Id": DEVICE_A},
        json={
            "profile_a": "first_creator",
            "profile_b": "second_creator",
            "depth": "quick",
            "tone": "medium",
        },
    )
    assert res.status_code == 202
    data = res.json()["data"]
    vibe_a_id = data["vibe_a_id"]
    vibe_b_id = data["vibe_b_id"]

    # Initially developing
    poll_res = api_client.get(
        f"/api/v1/battle/{vibe_a_id}/{vibe_b_id}",
        headers={"X-Device-Id": DEVICE_A},
    )
    assert poll_res.status_code == 200
    assert poll_res.json()["data"]["status"] == "developing"

    # Mark both vibes completed with reports in DB
    for idx, (vid, score, chaos) in enumerate([(vibe_a_id, 82, 74), (vibe_b_id, 64, 28)]):
        vibe = db_session.query(Vibe).filter(Vibe.public_id == vid).one()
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
                "vibe_score": score,
                "archetype": {"key": f"arch_{idx}", "title": f"Archetype {idx}"},
                "radar": {
                    "main_char": score,
                    "aesthetic": 70,
                    "consistency": 60,
                    "chaos": chaos,
                    "hype": 55,
                    "mystery": 40,
                },
            },
        )
        db_session.add(report)
        db_session.flush()
        db_session.add(VibeReport(vibe_id=vibe.id, report_id=report.id))
    db_session.commit()

    done_res = api_client.get(
        f"/api/v1/battle/{vibe_a_id}/{vibe_b_id}",
        headers={"X-Device-Id": DEVICE_A},
    )
    assert done_res.status_code == 200
    payload = done_res.json()["data"]
    assert payload["status"] == "completed"
    assert payload["battle"]["winner_handle"] == "@first_creator"
    assert 5 <= payload["battle"]["compatibility_score"] <= 99
    assert len(payload["battle"]["duo_roast"]) == 3


def test_battle_api_failed_side(api_client: TestClient, db_session: Session):
    """GET /api/v1/battle/{a}/{b} surfaces failure when either profile fails."""
    res = api_client.post(
        "/api/v1/battle",
        headers={"X-Device-Id": DEVICE_A},
        json={
            "profile_a": "good_user",
            "profile_b": "missing_user",
            "depth": "quick",
            "tone": "medium",
        },
    )
    assert res.status_code == 202
    data = res.json()["data"]

    vibe_b = db_session.query(Vibe).filter(Vibe.public_id == data["vibe_b_id"]).one()
    vibe_b.status = JobStatus.FAILED.value
    vibe_b.error_code = "PROFILE_NOT_FOUND"
    vibe_b.error_message = "Account not found"
    db_session.commit()

    fail_res = api_client.get(
        f"/api/v1/battle/{data['vibe_a_id']}/{data['vibe_b_id']}",
        headers={"X-Device-Id": DEVICE_A},
    )
    assert fail_res.status_code == 200
    payload = fail_res.json()["data"]
    assert payload["status"] == "failed"
    assert payload["failed_side"] == "b"
    assert payload["failed_handle"] == "missing_user"
