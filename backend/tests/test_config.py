"""Tests for configuration and startup validation (Phase 1 Gate)."""

import pytest
from pydantic import ValidationError

from backend.app.core.config import Settings


def test_valid_settings():
    """Settings load successfully with defaults."""
    settings = Settings(
        APP_ENV="testing",
        DATA_PROVIDER="instaloader",
        GROQ_API_KEY="",
    )
    assert settings.DATA_PROVIDER == "instaloader"
    assert settings.QUICK_MAX_POSTS == 24
    assert settings.FULL_MAX_POSTS == 100
    assert settings.database_url.startswith(("mysql+pymysql://", "sqlite:///"))


def test_invalid_request_delay_bounds():
    """Startup validation rejects REQUEST_DELAY_MAX < REQUEST_DELAY_MIN."""
    with pytest.raises(ValidationError) as exc_info:
        Settings(
            APP_ENV="testing",
            DATA_PROVIDER="instaloader",
            REQUEST_DELAY_MIN=10,
            REQUEST_DELAY_MAX=2,
        )
    assert "REQUEST_DELAY_MAX" in str(exc_info.value)


def test_missing_groq_key_when_production():
    """Startup validation refuses to start when in production and GROQ_API_KEY is missing."""
    with pytest.raises(ValidationError) as exc_info:
        Settings(
            APP_ENV="production",
            DATA_PROVIDER="instaloader",
            GROQ_API_KEY="",
        )
    assert "GROQ_API_KEY is required" in str(exc_info.value)


def test_valid_live_settings_with_groq_key():
    """Settings load successfully in production with valid GROQ_API_KEY."""
    settings = Settings(
        APP_ENV="production",
        DATA_PROVIDER="instaloader",
        GROQ_API_KEY="gsk_valid_mock_key_for_testing",
    )
    assert settings.DATA_PROVIDER == "instaloader"
    assert settings.GROQ_API_KEY == "gsk_valid_mock_key_for_testing"
