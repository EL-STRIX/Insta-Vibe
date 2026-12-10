"""Tests for Feature 6: Live Cooldown Status in /api/v1/meta."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from backend.app.core.config import get_settings
from backend.app.db.repositories.counter_repository import CounterRepository


def test_meta_returns_cooldown_until_when_active(api_client: TestClient, db_session: Session):
    """GET /api/v1/meta exposes cooldown_until when Instagram cooldown is set."""
    res_clear = api_client.get("/api/v1/meta")
    assert res_clear.status_code == 200
    assert res_clear.json()["data"]["cooldown_until"] is None

    repo = CounterRepository(db_session, get_settings())
    future_iso = (datetime.now(UTC) + timedelta(minutes=15)).isoformat()
    repo.set_system_state("collector_cooldown", {"cooldown_until": future_iso})
    db_session.commit()

    res_active = api_client.get("/api/v1/meta")
    assert res_active.status_code == 200
    cooldown_until = res_active.json()["data"]["cooldown_until"]
    assert isinstance(cooldown_until, str) and len(cooldown_until) > 10
