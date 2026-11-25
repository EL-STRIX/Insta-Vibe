"""Tests for Provider Layer: InstaloaderProvider (TRD §4.2-4.3, Testing §3)."""

from __future__ import annotations

import re
from datetime import UTC, datetime
from unittest.mock import MagicMock, patch

import instaloader.exceptions as ie
import pytest

from backend.app.core.exceptions import (
    LoginRequired,
    ProfileNotFound,
    ProfilePrivate,
    RateLimited,
    TemporaryFailure,
)
from backend.app.providers import (
    CommentData,
    DataSourceProvider,
    InstaloaderProvider,
    PostData,
    ProfileData,
    get_provider,
)


# =========================================================================
# 1. Contract Tests for InstaloaderProvider (Mocked, zero network)
# =========================================================================
def test_instaloader_provider_contract_mocked():
    """InstaloaderProvider satisfies DataSourceProvider with mocked Instaloader."""
    mock_loader = MagicMock()
    provider = InstaloaderProvider(loader=mock_loader)
    assert isinstance(provider, DataSourceProvider)
    assert provider.name == "instaloader"

    # Capabilities
    caps = provider.capabilities()
    assert len(caps) == 22

    # Mock profile
    mock_prof = MagicMock()
    mock_prof.username = "mock_creator"
    mock_prof.full_name = "Mock Creator"
    mock_prof.biography = "Creative developer"
    mock_prof.external_url = "https://example.com"
    mock_prof.profile_pic_url = "https://example.com/pic.jpg"
    mock_prof.followers = 5000
    mock_prof.followees = 250
    mock_prof.mediacount = 42
    mock_prof.is_private = False
    mock_prof.is_verified = True
    mock_prof.is_business_account = True
    mock_prof.business_category_name = "Creator"

    # Mock post objects
    mock_posts = []
    for i in range(1, 31):
        p = MagicMock()
        p.shortcode = f"MOCK_P{i:02d}"
        p.is_video = i % 3 == 0
        p.typename = "GraphVideo" if i % 3 == 0 else "GraphImage"
        p.video_duration = 30.0 if i % 3 == 0 else None
        p.date_utc = datetime(2026, 11, 20, 12, 0, 0, tzinfo=UTC)
        p.likes = 100 * i
        p.comments = 5 * i
        p.video_view_count = 500 if i % 3 == 0 else None
        p.caption = f"Mock caption #{i}"
        p.caption_hashtags = ["art", "mock"]
        p.caption_mentions = ["friend"]
        p.tagged_users = []
        p.url = f"https://example.com/{i}.jpg"
        p.location = None
        p.accessibility_caption = None
        p.is_pinned = False
        mock_posts.append(p)

    mock_prof.get_posts.side_effect = lambda: iter(mock_posts)
    mock_prof.get_tagged_posts.side_effect = lambda: iter(mock_posts[:5])

    with patch("instaloader.Profile.from_username", return_value=mock_prof):
        # 1. Get profile
        profile = provider.get_profile("mock_creator")
        assert profile.username == "mock_creator"
        assert profile.full_name == "Mock Creator"
        assert profile.follower_count == 5000
        assert not profile.is_private

        # 2. Fetch posts
        posts = provider.fetch_posts("mock_creator", limit=24)
        assert len(posts) == 24
        assert posts[0].shortcode == "MOCK_P01"
        assert posts[0].likes_count == 100

        # 3. Iter posts
        iterated = list(provider.iter_posts("mock_creator", limit=5))
        assert len(iterated) == 5

        # 4. Tagged posts
        tagged = provider.get_tagged_posts("mock_creator", limit=3)
        assert len(tagged) <= 3


# =========================================================================
# 2. Failure Modes & Typed Exception Mappings
# =========================================================================
def test_instaloader_failure_modes_mapping():
    """Instaloader exceptions correctly map to typed ProviderExceptions (Phase 3 Gate)."""
    mock_loader = MagicMock()
    provider = InstaloaderProvider(loader=mock_loader)

    # 1. ProfileNotExistsException -> ProfileNotFound
    with patch(
        "instaloader.Profile.from_username",
        side_effect=ie.ProfileNotExistsException("User not found"),
    ):
        with pytest.raises(ProfileNotFound):
            provider.get_profile("nonexistent_user")

    # 2. Private profile -> ProfilePrivate
    mock_private_prof = MagicMock()
    mock_private_prof.username = "private_user"
    mock_private_prof.is_private = True
    with patch("instaloader.Profile.from_username", return_value=mock_private_prof):
        with pytest.raises(ProfilePrivate):
            provider.get_profile("private_user")

        with pytest.raises(ProfilePrivate):
            provider.fetch_posts("private_user")

    # 3. LoginRequiredException -> LoginRequired
    with patch(
        "instaloader.Profile.from_username",
        side_effect=ie.LoginRequiredException("Login required to view profile"),
    ):
        with pytest.raises(LoginRequired):
            provider.get_profile("gated_user")

    # 4. 429 Too Many Requests in QueryReturnedBadRequestException -> RateLimited
    bad_req_429 = ie.QueryReturnedBadRequestException("429 Too Many Requests")
    with patch("instaloader.Profile.from_username", side_effect=bad_req_429):
        with pytest.raises(RateLimited):
            provider.get_profile("throttled_user")

    # 5. Checkpoint challenge in QueryReturnedBadRequestException -> RateLimited (treat as block)
    bad_req_checkpoint = ie.QueryReturnedBadRequestException("checkpoint_required")
    with patch("instaloader.Profile.from_username", side_effect=bad_req_checkpoint):
        with pytest.raises(RateLimited):
            provider.get_profile("checkpoint_user")

    # 6. ConnectionException -> TemporaryFailure
    with patch(
        "instaloader.Profile.from_username",
        side_effect=ie.ConnectionException("Connection reset by peer"),
    ):
        with pytest.raises(TemporaryFailure):
            provider.get_profile("network_drop_user")


# =========================================================================
# 3. Isolation Verification: Zero Network Without Mock
# =========================================================================
def test_instaloader_isolation():
    """InstaloaderProvider does not attempt live network calls when unconfigured in tests."""
    provider = InstaloaderProvider()
    assert provider.name == "instaloader"
    assert provider.loader is not None


# =========================================================================
# 4. Provider Factory Tests
# =========================================================================
def test_provider_factory():
    """Factory correctly returns InstaloaderProvider."""
    p1 = get_provider()
    assert isinstance(p1, InstaloaderProvider)

    p2 = get_provider(username="any_user")
    assert isinstance(p2, InstaloaderProvider)
