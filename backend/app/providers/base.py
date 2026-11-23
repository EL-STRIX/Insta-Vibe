"""Base data structures, protocol, and exception re-exports for data source providers (TRD §4.2)."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Protocol, runtime_checkable

# Re-export provider typed exceptions from core.exceptions
from backend.app.core.exceptions import (
    LoginRequired,
    ProfileNotFound,
    ProfilePrivate,
    ProviderException,
    RateLimited,
    TemporaryFailure,
    Unsupported,
)

__all__ = [
    "CommentData",
    "DataSourceProvider",
    "LoginRequired",
    "PostData",
    "ProfileData",
    "ProfileNotFound",
    "ProfilePrivate",
    "ProviderException",
    "RateLimited",
    "TaggedPostData",
    "TemporaryFailure",
    "Unsupported",
]


@dataclass
class ProfileData:
    """Normalized profile representation from a data provider."""

    username: str
    full_name: str | None = None
    bio: str | None = None
    external_url: str | None = None
    avatar_url: str | None = None
    follower_count: int | None = None
    following_count: int | None = None
    media_count: int | None = None
    is_private: bool = False
    is_verified: bool = False
    is_business: bool = False
    business_category: str | None = None
    extra_metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class PostData:
    """Normalized post representation from a data provider."""

    shortcode: str
    post_type: str = "image"  # 'image' | 'video' | 'carousel' | 'reel'
    caption: str | None = None
    posted_at: datetime | None = None
    likes_count: int | None = None
    comments_count: int | None = None
    views_count: int | None = None
    video_duration: float | None = None
    is_pinned: bool = False
    location_name: str | None = None
    hashtags: list[str] = field(default_factory=list)
    mentions: list[str] = field(default_factory=list)
    tagged_users: list[str] = field(default_factory=list)
    media_urls: list[str] = field(default_factory=list)
    accessibility_caption: str | None = None
    extra_metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class CommentData:
    """Normalized comment representation from a data provider."""

    external_id: str
    text: str
    author_hash: str
    likes_count: int | None = None
    posted_at: datetime | None = None
    is_pinned: bool = False


@dataclass
class TaggedPostData:
    """Normalized tagged post representation from a data provider."""

    shortcode: str
    caption: str | None = None
    media_urls: list[str] = field(default_factory=list)
    author_username: str | None = None
    posted_at: datetime | None = None


@runtime_checkable
class DataSourceProvider(Protocol):
    """Protocol that all Instagram data providers must implement (TRD §4.2)."""

    name: str

    def capabilities(self) -> dict[str, str]:
        """Return mapping of module_key -> direct|conditional|derived|limited|unsupported."""
        ...

    def get_profile(self, username: str) -> ProfileData:
        """Fetch profile metadata. Raises ProfileNotFound, ProfilePrivate, etc."""
        ...

    def iter_posts(
        self, username: str, limit: int = 24, strategy: str = "recent"
    ) -> Iterator[PostData]:
        """Iterate posts for a profile up to limit using given selection strategy."""
        ...

    def get_comments(self, shortcode: str, limit: int = 8) -> list[CommentData]:
        """Fetch comments for a specific post up to limit."""
        ...

    def get_tagged_posts(self, username: str, limit: int = 10) -> list[PostData]:
        """Fetch tagged posts for a profile up to limit."""
        ...

    def fetch_profile(self, username: str) -> ProfileData:
        """Convenience alias for get_profile."""
        ...

    def fetch_posts(
        self, username: str, limit: int = 24, strategy: str = "recent"
    ) -> list[PostData]:
        """Convenience method returning list of posts."""
        ...

    def fetch_comments(self, shortcode: str, limit: int = 8) -> list[CommentData]:
        """Convenience alias for get_comments."""
        ...

    def fetch_tagged(self, username: str, limit: int = 10) -> list[PostData]:
        """Convenience alias for get_tagged_posts."""
        ...

    def search_hashtags(self, query: str, limit: int = 10) -> list[str]:
        """Search hashtags matching query."""
        ...
