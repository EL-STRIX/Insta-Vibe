"""Pytest configuration and global fixtures for InstaVibe test suite."""

import os
from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient

# Ensure test environment variables are loaded
os.environ["APP_ENV"] = "testing"
os.environ["DATA_PROVIDER"] = "instaloader"
os.environ["HASH_SALT"] = "test_salt_secret"

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.core.config import get_settings
from backend.app.core.limiter import limiter
from backend.app.db.models import Base
from backend.app.db.session import configure_sqlite_engine
from backend.app.main import create_app


@pytest.fixture(autouse=True)
def mock_default_provider(monkeypatch):
    """Ensure tests run against in-memory mock provider rather than live Instagram network."""
    from backend.tests.mock_provider import TestMockProvider

    monkeypatch.setattr(
        "backend.app.pipeline.collector.get_provider", lambda **kw: TestMockProvider()
    )
    monkeypatch.setattr(
        "backend.app.providers.factory.get_provider", lambda **kw: TestMockProvider()
    )


@pytest.fixture(autouse=True)
def reset_settings_cache():
    """Clear settings lru_cache and rate limiter storage between test runs."""
    get_settings.cache_clear()
    try:
        limiter.reset()
    except Exception:
        pass
    yield
    get_settings.cache_clear()
    try:
        limiter.reset()
    except Exception:
        pass


@pytest.fixture
def client() -> Generator[TestClient, None, None]:
    app = create_app()
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def api_client(db_session: Session) -> Generator[TestClient, None, None]:
    """Test client connected to the test db_session."""
    from backend.app.db.session import get_db

    app = create_app()
    app.dependency_overrides[get_db] = lambda: db_session
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def db_session() -> Generator[Session, None, None]:
    """Create a fresh in-memory SQLite database session with foreign keys enabled."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    configure_sqlite_engine(engine)
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    session = session_factory()
    try:
        yield session
    finally:
        session.close()
