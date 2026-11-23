"""Tests for Phase 3: Provider Layer and Demo Mode (TRD §4.2-4.3, Testing §3, Phase 3 Gate)."""

from __future__ import annotations

import re
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import MagicMock, patch

import instaloader.exceptions as ie
import pytest

from backend.app.core.config import Settings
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
    DemoProvider,
    InstaloaderProvider,
    PostData,
    ProfileData,
    get_provider,
)


# =========================================================================
# 1. Contract Tests for DemoProvider
# =========================================================================
def test_demo_provider_contract():
    """DemoProvider satisfies the DataSourceProvider protocol and contract."""
    provider = DemoProvider()
    assert isinstance(provider, DataSourceProvider)
    assert provider.name == "demo"

    # 1. Capabilities
    caps = provider.capabilities()
    assert len(caps) == 22
    assert caps["profile"] == "direct"
    assert caps["reposts"] == "unsupported"

    # 2. Profile metadata
    profile = provider.get_profile("luna_frames")
    assert isinstance(profile, ProfileData)
    assert profile.username == "luna_frames"
    assert profile.full_name == "Luna Chen"
    assert profile.follower_count == 14200
    assert not profile.is_private

    # 3. Posts (recent & balanced strategy)
    posts = provider.fetch_posts("luna_frames", limit=24, strategy="recent")
    assert len(posts) == 24
    for post in posts:
        assert isinstance(post, PostData)
        assert post.shortcode.startswith("LUNA_P")
        assert post.post_type in ("image", "video", "carousel", "reel")
        assert post.posted_at is not None

    # Test iter_posts
    iterated = list(provider.iter_posts("luna_frames", limit=5))
    assert len(iterated) == 5

    # 4. Comments
    comments = provider.get_comments("LUNA_P01", limit=8)
    assert len(comments) >= 1
    assert isinstance(comments[0], CommentData)
    assert "c_luna_" in comments[0].external_id

    # 5. Tagged posts
    tagged = provider.get_tagged_posts("luna_frames", limit=4)
    assert len(tagged) <= 4

    # 6. Search hashtags
    tags = provider.search_hashtags("tokyo", limit=5)
    assert len(tags) >= 1


# =========================================================================
# 2. Contract Tests for InstaloaderProvider (Mocked, zero network)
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

    mock_prof.get_posts.return_value = iter(mock_posts)
    mock_prof.get_tagged_posts.return_value = iter(mock_posts[:5])

    with patch("instaloader.Profile.from_username", return_value=mock_prof):
        # 1. Get profile
        profile = provider.get_profile("mock_creator")
        assert profile.username == "mock_creator"
        assert profile.follower_count == 5000
        assert profile.is_verified

        # 2. Fetch posts with balanced strategy (Full scan)
        posts = provider.fetch_posts("mock_creator", limit=20, strategy="balanced")
        assert len(posts) == 20
        assert len({p.shortcode for p in posts}) == 20  # Deduplicated

        # 3. Tagged posts
        tagged = provider.get_tagged_posts("mock_creator", limit=5)
        assert len(tagged) == 5

    # Mock comments
    mock_post_obj = MagicMock()
    mock_comment = MagicMock()
    mock_comment.id = 998877
    mock_comment.text = "Awesome content!"
    mock_comment.owner.username = "commenter_1"
    mock_comment.created_at_utc = datetime(2026, 11, 20, 13, 0, 0, tzinfo=UTC)
    mock_comment.likes_count = 3
    mock_comment.is_pinned = False
    mock_post_obj.get_comments.return_value = iter([mock_comment])

    with patch("instaloader.Post.from_shortcode", return_value=mock_post_obj):
        comments = provider.get_comments("MOCK_P01", limit=5)
        assert len(comments) == 1
        assert comments[0].external_id == "998877"
        assert comments[0].text == "Awesome content!"
        # Author hash verified, no raw username stored
        assert comments[0].author_hash != "commenter_1"


# =========================================================================
# 3. Failure Mode Mapping Tests
# =========================================================================
def test_instaloader_failure_modes_mapping():
    """Every Instaloader failure mode maps to the exact typed domain exception (TRD §4.2 Gate)."""
    mock_loader = MagicMock()
    provider = InstaloaderProvider(loader=mock_loader)

    # 1. ProfileNotExistsException -> ProfileNotFound
    with patch(
        "instaloader.Profile.from_username",
        side_effect=ie.ProfileNotExistsException("Not found"),
    ):
        with pytest.raises(ProfileNotFound):
            provider.get_profile("nonexistent")

    # 2. QueryReturnedNotFoundException -> ProfileNotFound
    with patch(
        "instaloader.Profile.from_username",
        side_effect=ie.QueryReturnedNotFoundException("Not found 404"),
    ):
        with pytest.raises(ProfileNotFound):
            provider.get_profile("not_found_query")

    # 3. PrivateProfileNotFollowedException -> ProfilePrivate
    with patch(
        "instaloader.Profile.from_username",
        side_effect=ie.PrivateProfileNotFollowedException("Private profile"),
    ):
        with pytest.raises(ProfilePrivate):
            provider.get_profile("secret_user")

    # 4. TooManyRequestsException -> RateLimited
    with patch(
        "instaloader.Profile.from_username",
        side_effect=ie.TooManyRequestsException("429 Too Many Requests"),
    ):
        with pytest.raises(RateLimited):
            provider.get_profile("busy_user")

    # 5. LoginRequiredException -> LoginRequired
    with patch(
        "instaloader.Profile.from_username",
        side_effect=ie.LoginRequiredException("Login checkpoint"),
    ):
        with pytest.raises(LoginRequired):
            provider.get_profile("login_locked")

    # 6. TwoFactorAuthRequiredException -> LoginRequired
    with patch(
        "instaloader.Profile.from_username",
        side_effect=ie.TwoFactorAuthRequiredException("2FA required"),
    ):
        with pytest.raises(LoginRequired):
            provider.get_profile("twofa_locked")

    # 7. BadCredentialsException -> LoginRequired
    with patch(
        "instaloader.Profile.from_username",
        side_effect=ie.BadCredentialsException("Invalid credentials"),
    ):
        with pytest.raises(LoginRequired):
            provider.get_profile("bad_cred")

    # 8. ConnectionException -> TemporaryFailure
    with patch(
        "instaloader.Profile.from_username",
        side_effect=ie.ConnectionException("Connection timeout"),
    ):
        with pytest.raises(TemporaryFailure):
            provider.get_profile("timeout_user")

    # 9. BadResponseException -> TemporaryFailure
    with patch(
        "instaloader.Profile.from_username",
        side_effect=ie.BadResponseException("Bad 502 response"),
    ):
        with pytest.raises(TemporaryFailure):
            provider.get_profile("502_user")

    # 10. QueryReturnedBadRequestException -> TemporaryFailure
    with patch(
        "instaloader.Profile.from_username",
        side_effect=ie.QueryReturnedBadRequestException("400 Bad Request"),
    ):
        with pytest.raises(TemporaryFailure):
            provider.get_profile("400_user")


# =========================================================================
# 4. Instaloader Isolation Test
# =========================================================================
def test_instaloader_isolation():
    """An import check proves Instaloader appears only in InstaloaderProvider (Phase 3 Gate)."""
    backend_dir = Path(__file__).resolve().parent.parent
    allowed_file = backend_dir / "app" / "providers" / "instaloader_provider.py"

    import_pattern = re.compile(r"^\s*(import\s+instaloader|from\s+instaloader\b)")

    violating_files = []
    for py_file in backend_dir.rglob("*.py"):
        # Ignore tests directory itself
        if "tests" in py_file.parts:
            continue
        if py_file.resolve() == allowed_file.resolve():
            continue

        with open(py_file, encoding="utf-8") as f:
            for line_no, line in enumerate(f, start=1):
                if import_pattern.match(line):
                    violating_files.append(f"{py_file}:{line_no}: {line.strip()}")

    assert not violating_files, (
        f"Instaloader imported outside InstaloaderProvider: {violating_files}"
    )


# =========================================================================
# 5. App Startup Without Credentials in DEMO_MODE
# =========================================================================
def test_demo_mode_startup_without_credentials():
    """With DEMO_MODE=true the app starts without any Instagram or Groq credentials (Phase 3 Gate)."""
    # Create isolated settings with no credentials and DEMO_MODE=true
    test_settings = Settings(
        APP_ENV="testing",
        DEMO_MODE=True,
        GROQ_API_KEY="",
        DATABASE_URL="sqlite:///:memory:",
    )
    assert test_settings.DEMO_MODE is True
    assert not test_settings.GROQ_API_KEY

    provider = get_provider(demo_mode=test_settings.DEMO_MODE)
    assert isinstance(provider, DemoProvider)


# =========================================================================
# 6. Complete Report & Complete Review from Demo Fixtures
# =========================================================================
@pytest.mark.parametrize(
    "username",
    ["luna_frames", "pixel_craft", "cozy_corner", "cringe_king"],
)
def test_demo_mode_returns_complete_report_and_review(username: str):
    """Demo mode returns a complete report and a complete review from fixtures (v2.1 Gate)."""
    provider = DemoProvider()

    # 1. Profile metadata
    profile = provider.get_profile(username)
    assert profile.username == username
    assert profile.follower_count is not None

    # 2. 24 posts
    posts = provider.fetch_posts(username, limit=24)
    assert len(posts) == 24

    # 3. Analyst pass output
    analysis = provider.get_demo_analysis(username)
    assert "profile_type" in analysis
    assert "strengths" in analysis
    assert "themes" in analysis

    # 4. Writer reports for each tone
    for tone in ("wholesome", "medium", "unhinged"):
        report = provider.get_demo_report(username, tone=tone)
        assert "archetype" in report
        assert "key" in report["archetype"]
        assert "tagline" in report["archetype"]
        assert len(report["archetype"]["alt_taglines"]) >= 3
        assert "profile_type" in report
        assert "tldr" in report
        assert "full_summary" in report
        assert len(report["profile_story"]) >= 3
        assert len(report["roast_lines"]) >= 3
        assert "plot_twist" in report
        assert len(report["quests"]) >= 3
        assert "meta" in report
        assert report["meta"]["schema_version"] == 2

    # 5. Profile Review output
    review = provider.get_demo_review(username)
    assert "overall_score" in review
    assert "rating_label" in review
    assert "archetype" in review
    assert "summary" in review
    assert len(review["quick_wins"]) >= 3
    assert len(review["thirty_day_plan"]) >= 4
    assert len(review["content_ideas"]) >= 5


# =========================================================================
# 7. Test Variants (Testing §3, Golden Set)
# =========================================================================
def test_demo_test_variants():
    """Demo fixtures properly handle private profiles, tiny sample, hidden likes, and missing."""
    provider = DemoProvider()

    # Private profile refuses with ProfilePrivate
    with pytest.raises(ProfilePrivate):
        provider.get_profile("private_user")

    with pytest.raises(ProfilePrivate):
        provider.fetch_posts("private_user", limit=10)

    # Unknown profile raises ProfileNotFound
    with pytest.raises(ProfileNotFound):
        provider.get_profile("completely_unknown_user_99999")

    # Tiny sample has 3 posts
    tiny_posts = provider.fetch_posts("tiny_sample", limit=24)
    assert len(tiny_posts) == 3

    # Hidden likes posts have None counts
    hidden_posts = provider.fetch_posts("hidden_likes", limit=10)
    assert all(p.likes_count is None for p in hidden_posts)

    # Multilingual posts have mixed scripts
    multi_posts = provider.fetch_posts("multilingual", limit=10)
    assert any("কলকাতা" in (p.caption or "") for p in multi_posts)


# =========================================================================
# 8. Provider Factory Tests
# =========================================================================
def test_provider_factory():
    """Factory correctly selects provider by DEMO_MODE, username, or config."""
    # DEMO_MODE=True -> DemoProvider
    p1 = get_provider(demo_mode=True)
    assert isinstance(p1, DemoProvider)

    # Known demo profile -> DemoProvider
    p2 = get_provider(username="@luna_frames", demo_mode=False)
    assert isinstance(p2, DemoProvider)

    # Instaloader provider requested
    p3 = get_provider(username="real_unknown_user", demo_mode=False, provider_name="instaloader")
    assert isinstance(p3, InstaloaderProvider)
