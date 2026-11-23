"""Provider factory selecting between DemoProvider and InstaloaderProvider (TRD §4.2, Testing §3)."""

from __future__ import annotations

from backend.app.core.config import get_settings
from backend.app.providers.base import DataSourceProvider
from backend.app.providers.demo_provider import DemoProvider

DEMO_PROFILES: set[str] = {
    "luna_frames",
    "pixel_craft",
    "cozy_corner",
    "cringe_king",
    "tiny_sample",
    "emoji_heavy",
    "multilingual",
    "hidden_likes",
    "minor_account",
    "injection_user",
    "private_user",
}


def get_provider(
    username: str | None = None,
    demo_mode: bool | None = None,
    provider_name: str | None = None,
) -> DataSourceProvider:
    """Return the appropriate DataSourceProvider instance.

    Selection rules:
    1. If demo_mode is True or settings.DEMO_MODE is True -> DemoProvider.
    2. If username matches one of the known DEMO_PROFILES -> DemoProvider.
    3. If provider_name (or settings.DATA_PROVIDER) is 'instaloader' -> InstaloaderProvider.
    4. Default -> DemoProvider.
    """
    settings = get_settings()

    is_demo = demo_mode if demo_mode is not None else settings.DEMO_MODE
    if is_demo:
        return DemoProvider()

    if username:
        clean_user = username.lstrip("@").strip().lower()
        if clean_user in DEMO_PROFILES:
            return DemoProvider()

    selected_provider = (provider_name or settings.DATA_PROVIDER).strip().lower()
    if selected_provider == "instaloader":
        # Lazy import of InstaloaderProvider so importing factory doesn't immediately load instaloader
        from backend.app.providers.instaloader_provider import InstaloaderProvider

        return InstaloaderProvider()

    return DemoProvider()
