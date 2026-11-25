"""Mock test provider for offline unit and integration tests."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta

from backend.app.core.exceptions import ProfileNotFound, ProfilePrivate
from backend.app.providers.base import (
    CommentData,
    DataSourceProvider,
    PostData,
    ProfileData,
)


class TestMockProvider:
    """Zero-network, in-memory provider for unit tests."""

    name: str = "instaloader"

    def list_available_profiles(self) -> list[str]:
        return [
            "business_account",
            "cozy_corner",
            "cringe_king",
            "emoji_heavy",
            "empty_bio",
            "hidden_likes",
            "injection_user",
            "large_account",
            "luna_frames",
            "meme_page",
            "minor_account",
            "multilingual",
            "no_captions",
            "pixel_craft",
            "tiny_sample",
        ]

    def capabilities(self) -> dict[str, str]:
        return {
            "profile": "direct",
            "posts": "direct",
            "comments": "direct",
            "tagged_posts": "direct",
            "reposts": "unsupported",
        }

    def get_profile(self, username: str) -> ProfileData:
        clean = username.lstrip("@").lower().strip()
        if clean in ("nonexistent", "not_found_user", "unknown_user_404"):
            raise ProfileNotFound(f"Profile {username} not found")
        if clean in ("private_user", "private_account"):
            raise ProfilePrivate(f"Profile {username} is private")

        return ProfileData(
            username=clean,
            full_name=f"{clean.replace('_', ' ').title()}",
            bio=f"Bio for {clean} - Coffee, design, and code.",
            external_url="https://example.com",
            avatar_url="https://example.com/avatar.jpg",
            follower_count=12500,
            following_count=450,
            media_count=85,
            is_private=False,
            is_verified=False,
            is_business=False,
        )

    def iter_posts(
        self, username: str, limit: int = 24, strategy: str = "recent"
    ) -> Iterator[PostData]:
        clean = username.lstrip("@").lower().strip()
        base_time = datetime(2026, 11, 20, 12, 0, 0, tzinfo=UTC)
        for i in range(1, limit + 1):
            yield PostData(
                shortcode=f"{clean.upper()[:4]}_P{i:02d}",
                post_type="video" if i % 4 == 0 else ("carousel" if i % 3 == 0 else "image"),
                caption=f"Enjoying the day #{clean} aesthetic photo {i} #vibes #minimal",
                posted_at=base_time - timedelta(days=i),
                likes_count=100 + i * 15,
                comments_count=5 + i * 2,
                views_count=500 + i * 50 if i % 4 == 0 else None,
                video_duration=25.0 if i % 4 == 0 else None,
                hashtags=[clean, "vibes", "minimal", "photo"],
                mentions=["friend"],
                media_urls=[f"https://example.com/{clean}/{i}.jpg"],
            )

    def fetch_posts(
        self, username: str, limit: int = 24, strategy: str = "recent"
    ) -> list[PostData]:
        return list(self.iter_posts(username, limit=limit, strategy=strategy))

    def get_comments(self, shortcode: str, limit: int = 8) -> list[CommentData]:
        base_time = datetime(2026, 11, 20, 12, 0, 0, tzinfo=UTC)
        return [
            CommentData(
                external_id=f"cmt_{shortcode}_{i}",
                text=f"Love this shot! Super clean aesthetic {i}",
                author_hash=f"hash_user_{i}",
                likes_count=i,
                posted_at=base_time - timedelta(hours=i),
            )
            for i in range(1, min(limit + 1, 5))
        ]

    def fetch_comments(self, shortcode: str, limit: int = 8) -> list[CommentData]:
        return self.get_comments(shortcode, limit=limit)

    def get_tagged_posts(self, username: str, limit: int = 10) -> list[PostData]:
        return self.fetch_posts(username, limit=min(limit, 5))

    def fetch_tagged(self, username: str, limit: int = 10) -> list[PostData]:
        return self.get_tagged_posts(username, limit=limit)

    def fetch_profile(self, username: str) -> ProfileData:
        return self.get_profile(username)

    def search_hashtags(self, query: str, limit: int = 10) -> list[str]:
        return [f"#{query}", f"#{query}life", f"#{query}daily"]
