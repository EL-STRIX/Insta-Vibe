"""Provider factory providing InstaloaderProvider (TRD §4.2)."""

from __future__ import annotations

from backend.app.providers.base import DataSourceProvider
from backend.app.providers.instaloader_provider import InstaloaderProvider


def get_provider(
    username: str | None = None,
    provider_name: str | None = None,
) -> DataSourceProvider:
    """Return the DataSourceProvider instance (InstaloaderProvider)."""
    return InstaloaderProvider()
