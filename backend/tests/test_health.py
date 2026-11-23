"""Tests for health check endpoints (TRD §4.1, API §7)."""

from fastapi.testclient import TestClient


def test_health_endpoint(client: TestClient):
    """GET /health returns 200 OK with success envelope."""
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert data["message"] == "OK"
    assert data["data"]["status"] == "healthy"
    assert data["data"]["app"] == "InstaVibe"


def test_worker_health_endpoint(client: TestClient):
    """GET /health/worker returns 200 OK with worker status data."""
    response = client.get("/health/worker")
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert data["data"]["worker_status"] == "standby"
    assert "cooldown_active" in data["data"]
