"""Tests for error handling, envelopes, headers, and security boundaries."""

import pytest
from fastapi.testclient import TestClient

from backend.app.core.constants import ErrorCode
from backend.app.core.exceptions import (
    AppException,
    CooldownActiveException,
    DeviceIdRequiredException,
    RateLimitedException,
)
from backend.app.core.security import hash_identifier, validate_device_id
from backend.app.main import create_app


def test_security_headers_and_request_id(client: TestClient):
    """Responses contain required security headers and X-Request-Id."""
    response = client.get("/health")
    assert response.status_code == 200
    assert "X-Request-Id" in response.headers
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"
    assert "Content-Security-Policy" in response.headers


def test_error_envelope_format():
    """Custom AppException formats into standard error envelope without stack traces."""
    app = create_app()

    @app.get("/test-error")
    def trigger_error():
        raise AppException(
            code=ErrorCode.INVALID_PARAMETER,
            message="Test parameter error.",
            status_code=422,
            details={"field": "test_param"},
        )

    client = TestClient(app)
    response = client.get("/test-error")
    assert response.status_code == 422
    data = response.json()
    assert data["success"] is False
    assert data["error"]["code"] == "INVALID_PARAMETER"
    assert data["error"]["message"] == "Test parameter error."
    assert data["error"]["details"] == {"field": "test_param"}
    # Stack trace or file path must never be in error payload
    assert "traceback" not in data
    assert "file" not in str(data)


def test_rate_limited_retry_after_header():
    """RateLimitedException sets HTTP 429 and Retry-After header."""
    app = create_app()

    @app.get("/test-rate-limit")
    def trigger_rate_limit():
        raise RateLimitedException(retry_after=60)

    client = TestClient(app)
    response = client.get("/test-rate-limit")
    assert response.status_code == 429
    assert response.headers.get("Retry-After") == "60"
    data = response.json()
    assert data["error"]["code"] == "RATE_LIMITED"


def test_cooldown_error_envelope():
    """CooldownActiveException returns 503 and cooldown details."""
    app = create_app()

    @app.get("/test-cooldown")
    def trigger_cooldown():
        raise CooldownActiveException(
            cooldown_until="2026-11-24T12:00:00Z",
            alternatives=["cached", "demo"],
        )

    client = TestClient(app)
    response = client.get("/test-cooldown")
    assert response.status_code == 503
    data = response.json()
    assert data["error"]["code"] == "COOLDOWN_ACTIVE"
    assert data["error"]["details"]["cooldown_until"] == "2026-11-24T12:00:00Z"
    assert data["error"]["details"]["alternatives"] == ["cached", "demo"]


def test_unhandled_exception_does_not_leak_details():
    """Unhandled server errors return 500 INTERNAL_ERROR with request_id only."""
    app = create_app()

    @app.get("/test-crash")
    def trigger_crash():
        raise RuntimeError("Secret DB password or internal path at D:/app/secret.py")

    client = TestClient(app, raise_server_exceptions=False)
    response = client.get("/test-crash")
    assert response.status_code == 500
    data = response.json()
    assert data["success"] is False
    assert data["error"]["code"] == "INTERNAL_ERROR"
    assert "Secret DB password" not in str(data)
    assert "D:/app" not in str(data)
    assert "request_id" in data["error"]["details"]


def test_device_id_validation():
    """validate_device_id validates UUID v4 format and rejects invalid or missing IDs."""
    valid_uuid = "a1b2c3d4-e5f6-4a7b-8c9d-0e1f2a3b4c5d"
    assert validate_device_id(valid_uuid) == valid_uuid.lower()

    # Missing
    with pytest.raises(DeviceIdRequiredException) as exc_info:
        validate_device_id(None)
    assert exc_info.value.code == ErrorCode.DEVICE_ID_REQUIRED

    # Invalid UUID (v1 instead of v4 or invalid chars)
    with pytest.raises(DeviceIdRequiredException) as exc_info:
        validate_device_id("invalid-not-a-uuid")
    assert exc_info.value.code == ErrorCode.DEVICE_ID_REQUIRED


def test_hash_identifier():
    """hash_identifier generates deterministic SHA-256 with salt."""
    h1 = hash_identifier("192.168.1.1", salt="my_salt")
    h2 = hash_identifier("192.168.1.1", salt="my_salt")
    h3 = hash_identifier("192.168.1.2", salt="my_salt")
    assert h1 == h2
    assert h1 != h3
    assert len(h1) == 64
