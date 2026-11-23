"""Pytest configuration and global fixtures for InstaVibe test suite."""

import os
from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient

# Ensure test environment variables are loaded
os.environ["APP_ENV"] = "testing"
os.environ["DEMO_MODE"] = "true"
os.environ["DATA_PROVIDER"] = "demo"
os.environ["HASH_SALT"] = "test_salt_secret"

from backend.app.core.config import get_settings
from backend.app.main import create_app


@pytest.fixture(autouse=True)
def reset_settings_cache():
    """Clear settings lru_cache between test runs."""
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def client() -> Generator[TestClient, None, None]:
    app = create_app()
    with TestClient(app) as test_client:
        yield test_client
