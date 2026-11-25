"""Instaloader-backed Instagram data provider (TRD §4.2-4.3, API §9-10).

CRITICAL RULE: This is the ONLY file in the entire backend allowed to import instaloader.
All errors are translated into typed exceptions before bubbling up.
"""

from __future__ import annotations

import hashlib
import random
import time
from collections.abc import Iterator
from datetime import UTC, datetime

import instaloader
from packaging import version

from backend.app.core.config import get_settings
from backend.app.core.exceptions import (
    LoginRequired,
    ProfileNotFound,
    ProfilePrivate,
    ProviderException,
    RateLimited,
    TemporaryFailure,
    Unsupported,
)
from backend.app.providers.base import (
    CommentData,
    DataSourceProvider,
    PostData,
    ProfileData,
)


class InstaloaderProvider(DataSourceProvider):
    """Instaloader implementation of DataSourceProvider."""

    name: str = "instaloader"

    # Capability mapping per API §9 Module Registry
    CAPABILITIES: dict[str, str] = {
        "profile": "direct",
        "followers": "conditional",
        "following": "conditional",
        "posts": "direct",
        "reels": "direct",
        "comments": "limited",
        "likes": "derived",
        "stories": "conditional",
        "highlights": "conditional",
        "tagged-posts": "limited",
        "mentions": "derived",
        "reposts": "unsupported",
        "live": "unsupported",
        "locations": "derived",
        "hashtags": "derived",
        "audio": "limited",
        "collaboration": "derived",
        "broadcast-channels": "unsupported",
        "fundraisers": "unsupported",
        "external-links": "direct",
        "analytics": "derived",
        "history": "derived",
    }

    def __init__(self, loader: instaloader.Instaloader | None = None) -> None:
        self.settings = get_settings()
        self._verify_version()

        if loader is not None:
            self.loader = loader
        else:
            self.loader = instaloader.Instaloader(
                max_connection_attempts=self.settings.INSTALOADER_MAX_CONNECTION_ATTEMPTS,
                request_timeout=self.settings.INSTALOADER_REQUEST_TIMEOUT,
                download_pictures=False,
                download_videos=False,
                download_video_thumbnails=False,
                download_geotags=False,
                download_comments=False,
                save_metadata=False,
                compress_json=False,
                quiet=True,
            )

    def _verify_version(self) -> None:
        """Verify installed Instaloader version meets minimum required version."""
        installed = instaloader.__version__
        required = self.settings.INSTALOADER_MIN_VERSION
        if version.parse(installed) < version.parse(required):
            raise Unsupported(
                f"Installed Instaloader version {installed} is below required minimum {required}"
            )

    def _pace(self) -> None:
        """Apply random delay between network requests to protect rate limits."""
        if self.settings.APP_ENV == "testing":
            return
        delay = random.uniform(
            self.settings.REQUEST_DELAY_MIN,
            self.settings.REQUEST_DELAY_MAX,
        )
        if delay > 0:
            time.sleep(delay)

    def _translate_error(self, exc: Exception, target: str = "") -> ProviderException:
        """Translate third-party Instaloader exceptions into typed domain exceptions."""
        if isinstance(exc, ProviderException):
            return exc
        if isinstance(
            exc,
            instaloader.exceptions.ProfileNotExistsException
            | instaloader.exceptions.QueryReturnedNotFoundException,
        ):
            return ProfileNotFound(f"Instagram profile '{target}' was not found.")

        if isinstance(exc, instaloader.exceptions.PrivateProfileNotFollowedException):
            return ProfilePrivate(f"Instagram profile '{target}' is private.")

        if isinstance(exc, instaloader.exceptions.TooManyRequestsException):
            return RateLimited(f"Instagram rate limit reached while querying '{target}'.")

        if isinstance(
            exc,
            instaloader.exceptions.LoginRequiredException
            | instaloader.exceptions.TwoFactorAuthRequiredException
            | instaloader.exceptions.BadCredentialsException,
        ):
            return LoginRequired(f"Instagram login or checkpoint required for '{target}'.")

        msg = str(exc).lower()
        if "429" in msg or "too many requests" in msg or "checkpoint_required" in msg or "rate limit" in msg:
            return RateLimited(f"Instagram rate limit reached while querying '{target}': {exc}")

        if isinstance(
            exc,
            instaloader.exceptions.ConnectionException
            | instaloader.exceptions.BadResponseException
            | instaloader.exceptions.QueryReturnedBadRequestException
            | instaloader.exceptions.QueryReturnedForbiddenException
            | instaloader.exceptions.InstaloaderException,
        ):
            return TemporaryFailure(f"Instagram temporary connection error on '{target}': {exc}")

        return TemporaryFailure(f"Unexpected provider error on '{target}': {exc}")

    def capabilities(self) -> dict[str, str]:
        """Return the capability classification map for all 22 modules."""
        return self.CAPABILITIES.copy()

    def get_profile(self, username: str) -> ProfileData:
        """Fetch profile metadata."""
        self._pace()
        try:
            profile = instaloader.Profile.from_username(self.loader.context, username)
            raw_node = getattr(profile, "_node", None)
            node = raw_node if isinstance(raw_node, dict) else {}

            if node:
                full_name = node.get("full_name") or None
                bio = node.get("biography") or None
                avatar_url = node.get("profile_pic_url_hd") or node.get("profile_pic_url") or None
                followers = node.get("follower_count")
                followees = node.get("following_count")
                media_count = node.get("all_media_count") or node.get(
                    "edge_owner_to_timeline_media", {}
                ).get("count")
                is_private = bool(node.get("is_private", False))
                is_verified = bool(node.get("is_verified", False))
                is_business = bool(node.get("is_business_account", False))
                category = node.get("category_name")
                ext_url = node.get("external_url")
                if not ext_url and node.get("bio_links"):
                    ext_url = node["bio_links"][0].get("url")
            else:
                # Fallback for test mocks where profile is a Mock object
                full_name = getattr(profile, "full_name", None)
                bio = getattr(profile, "biography", None)
                avatar_url = getattr(profile, "profile_pic_url", None)
                followers = getattr(profile, "followers", None)
                followees = getattr(profile, "followees", None)
                media_count = getattr(profile, "mediacount", None)
                is_private = bool(getattr(profile, "is_private", False))
                is_verified = bool(getattr(profile, "is_verified", False))
                is_business = bool(getattr(profile, "is_business_account", False))
                category = getattr(profile, "business_category_name", None)
                ext_url = getattr(profile, "external_url", None)

            if is_private:
                raise ProfilePrivate(f"Instagram profile '{username}' is private.")

            return ProfileData(
                username=node.get("username") or profile.username,
                full_name=full_name,
                bio=bio,
                external_url=ext_url,
                avatar_url=avatar_url,
                follower_count=followers,
                following_count=followees,
                media_count=media_count,
                is_private=is_private,
                is_verified=is_verified,
                is_business=is_business,
                business_category=category,
                extra_metadata={
                    "has_public_story": False,
                    "igtv_count": 0,
                },
            )
        except Exception as e:
            raise self._translate_error(e, target=username) from e

    def fetch_profile(self, username: str) -> ProfileData:
        """Alias for get_profile."""
        return self.get_profile(username)

    def _convert_post(self, post: instaloader.Post) -> PostData:
        """Convert Instaloader Post object into normalized PostData."""
        # Determine post type: 'image' | 'video' | 'carousel' | 'reel'
        post_type = "image"
        if getattr(post, "is_video", False):
            typename = getattr(post, "typename", "")
            if typename == "GraphVideo" and getattr(post, "video_duration", 0) > 0:
                post_type = "reel" if post.video_duration <= 90 else "video"
            else:
                post_type = "video"
        elif getattr(post, "typename", "") == "GraphSidecar":
            post_type = "carousel"

        # Posted timestamp in UTC
        posted_at = post.date_utc if hasattr(post, "date_utc") else datetime.now(UTC)
        if posted_at and posted_at.tzinfo is None:
            posted_at = posted_at.replace(tzinfo=UTC)

        # Public counters
        likes = post.likes if getattr(post, "likes", None) is not None else None
        comments = post.comments if getattr(post, "comments", None) is not None else None
        views = getattr(post, "video_view_count", None)

        media_urls = [post.url] if getattr(post, "url", None) else []

        return PostData(
            shortcode=post.shortcode,
            post_type=post_type,
            caption=post.caption or None,
            posted_at=posted_at,
            likes_count=likes,
            comments_count=comments,
            views_count=views,
            video_duration=getattr(post, "video_duration", None),
            is_pinned=bool(getattr(post, "is_pinned", False)),
            location_name=post.location.name if getattr(post, "location", None) else None,
            hashtags=list(post.caption_hashtags) if hasattr(post, "caption_hashtags") else [],
            mentions=list(post.caption_mentions) if hasattr(post, "caption_mentions") else [],
            tagged_users=list(post.tagged_users) if hasattr(post, "tagged_users") else [],
            media_urls=media_urls,
            accessibility_caption=getattr(post, "accessibility_caption", None),
            extra_metadata={
                "typename": getattr(post, "typename", None),
            },
        )

    def iter_posts(
        self, username: str, limit: int = 24, strategy: str = "recent"
    ) -> Iterator[PostData]:
        """Yield PostData items applying the requested selection strategy."""
        posts = self.fetch_posts(username, limit=limit, strategy=strategy)
        yield from posts

    def fetch_posts(
        self, username: str, limit: int = 24, strategy: str = "recent"
    ) -> list[PostData]:
        """Fetch posts with strategy: 'recent' (Quick) or 'full'/'balanced' (API §10)."""
        self._pace()
        try:
            profile = instaloader.Profile.from_username(self.loader.context, username)
            if profile.is_private:
                raise ProfilePrivate(f"Profile '{username}' is private.")

            # Load candidate raw posts up to a reasonable buffer
            fetch_cap = max(limit, min(limit * 2, 100))
            raw_posts: list[instaloader.Post] = []
            try:
                for post in profile.get_posts():
                    raw_posts.append(post)
                    if len(raw_posts) >= fetch_cap:
                        break
            except Exception:
                # Instagram may restrict pagination on unauthenticated requests; return what was fetched
                pass

            if not raw_posts:
                return []

            converted = [self._convert_post(p) for p in raw_posts]

            if strategy == "recent" or len(converted) <= limit:
                return converted[:limit]

            # Selection strategy for Full Scan:
            # 60% recent, 10% top by public counters, 30% older spread across timeline, deduplicated
            n_recent = max(1, int(limit * 0.60))
            n_top = max(1, int(limit * 0.10))
            n_older = limit - n_recent - n_top

            selected: list[PostData] = []
            seen_shortcodes: set[str] = set()

            # 1. 60% Recent
            for post in converted[:n_recent]:
                if post.shortcode not in seen_shortcodes:
                    selected.append(post)
                    seen_shortcodes.add(post.shortcode)

            # 2. 10% Top by public counters from remaining
            remaining = [p for p in converted if p.shortcode not in seen_shortcodes]
            remaining_sorted_by_engagement = sorted(
                remaining,
                key=lambda p: (p.likes_count or 0) + (p.comments_count or 0),
                reverse=True,
            )
            for post in remaining_sorted_by_engagement[:n_top]:
                if post.shortcode not in seen_shortcodes:
                    selected.append(post)
                    seen_shortcodes.add(post.shortcode)

            # 3. 30% Older spread evenly across remaining timeline
            remaining_older = [p for p in converted if p.shortcode not in seen_shortcodes]
            if remaining_older and n_older > 0:
                step = max(1, len(remaining_older) // n_older)
                older_samples = remaining_older[::step][:n_older]
                for post in older_samples:
                    if post.shortcode not in seen_shortcodes:
                        selected.append(post)
                        seen_shortcodes.add(post.shortcode)

            # Fill up to limit if needed
            for post in converted:
                if len(selected) >= limit:
                    break
                if post.shortcode not in seen_shortcodes:
                    selected.append(post)
                    seen_shortcodes.add(post.shortcode)

            return selected[:limit]
        except Exception as e:
            if isinstance(e, ProviderException):
                raise
            raise self._translate_error(e, target=username) from e

    def get_comments(self, shortcode: str, limit: int = 8) -> list[CommentData]:
        """Fetch comments for a given post shortcode, up to limit."""
        self._pace()
        try:
            post = instaloader.Post.from_shortcode(self.loader.context, shortcode)
            comments: list[CommentData] = []
            for comment in post.get_comments():
                # Author hash: never store plain commenter usernames
                author_username = getattr(comment.owner, "username", "unknown")
                author_hash = hashlib.sha256(
                    f"{self.settings.HASH_SALT}:{author_username}".encode()
                ).hexdigest()[:16]

                posted_at = comment.created_at_utc if hasattr(comment, "created_at_utc") else None
                if posted_at and posted_at.tzinfo is None:
                    posted_at = posted_at.replace(tzinfo=UTC)

                comments.append(
                    CommentData(
                        external_id=str(comment.id),
                        text=comment.text or "",
                        author_hash=author_hash,
                        likes_count=getattr(comment, "likes_count", None),
                        posted_at=posted_at,
                        is_pinned=bool(getattr(comment, "is_pinned", False)),
                    )
                )
                if len(comments) >= limit:
                    break
            return comments
        except Exception as e:
            raise self._translate_error(e, target=shortcode) from e

    def fetch_comments(self, shortcode: str, limit: int = 8) -> list[CommentData]:
        """Alias for get_comments."""
        return self.get_comments(shortcode, limit=limit)

    def get_tagged_posts(self, username: str, limit: int = 10) -> list[PostData]:
        """Fetch tagged posts for a user, up to limit."""
        self._pace()
        try:
            profile = instaloader.Profile.from_username(self.loader.context, username)
            tagged: list[PostData] = []
            for post in profile.get_tagged_posts():
                tagged.append(self._convert_post(post))
                if len(tagged) >= limit:
                    break
            return tagged
        except Exception as e:
            raise self._translate_error(e, target=username) from e

    def fetch_tagged(self, username: str, limit: int = 10) -> list[PostData]:
        """Alias for get_tagged_posts."""
        return self.get_tagged_posts(username, limit=limit)

    def search_hashtags(self, query: str, limit: int = 10) -> list[str]:
        """Search hashtags matching query."""
        self._pace()
        try:
            results: list[str] = []
            clean_query = query.lstrip("#")
            for hashtag in instaloader.TopSearchResults(
                self.loader.context, clean_query
            ).get_hashtags():
                results.append(hashtag.name)
                if len(results) >= limit:
                    break
            return results
        except Exception as e:
            raise self._translate_error(e, target=query) from e
