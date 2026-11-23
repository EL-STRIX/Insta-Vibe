"""Demo data provider reading JSON fixtures for offline development and testing (TRD §4.2, Testing §3)."""

from __future__ import annotations

import json
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from backend.app.core.exceptions import (
    ProfileNotFound,
    ProfilePrivate,
)
from backend.app.providers.base import (
    CommentData,
    DataSourceProvider,
    PostData,
    ProfileData,
)


class DemoProvider(DataSourceProvider):
    """Fixture-based implementation of DataSourceProvider."""

    name: str = "demo"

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

    def __init__(self, fixtures_dir: Path | str | None = None) -> None:
        if fixtures_dir:
            self.fixtures_dir = Path(fixtures_dir)
        else:
            # Look up standard fixture directories
            base_backend = Path(__file__).resolve().parent.parent.parent
            candidate_1 = base_backend / "fixtures" / "demo_profiles"
            candidate_2 = Path(__file__).resolve().parent / "fixtures"
            self.fixtures_dir = candidate_1 if candidate_1.exists() else candidate_2

        self._cache: dict[str, dict[str, Any]] = {}

    def _normalize_username(self, username: str) -> str:
        return username.lstrip("@").strip().lower()

    def _load_fixture(self, username: str) -> dict[str, Any]:
        normalized = self._normalize_username(username)
        if normalized in self._cache:
            return self._cache[normalized]

        file_path = self.fixtures_dir / f"{normalized}.json"
        if not file_path.exists():
            raise ProfileNotFound(f"Demo profile '{username}' was not found in fixtures.")

        with open(file_path, encoding="utf-8") as f:
            data = json.load(f)

        self._cache[normalized] = data
        return data

    def capabilities(self) -> dict[str, str]:
        """Return the capability classification map for all 22 modules."""
        return self.CAPABILITIES.copy()

    def list_available_profiles(self) -> list[str]:
        """Return list of usernames available in fixtures."""
        if not self.fixtures_dir.exists():
            return []
        return sorted([p.stem for p in self.fixtures_dir.glob("*.json")])

    def get_profile(self, username: str) -> ProfileData:
        """Fetch profile metadata from fixture. Raises ProfilePrivate if private."""
        data = self._load_fixture(username)
        raw_p = data.get("profile", {})

        is_private = bool(raw_p.get("is_private", False))
        if is_private:
            raise ProfilePrivate(f"Demo profile '{username}' is private.")

        return ProfileData(
            username=raw_p.get("username", username),
            full_name=raw_p.get("full_name"),
            bio=raw_p.get("bio"),
            external_url=raw_p.get("external_url"),
            avatar_url=raw_p.get("avatar_url"),
            follower_count=raw_p.get("follower_count"),
            following_count=raw_p.get("following_count"),
            media_count=raw_p.get("media_count"),
            is_private=False,
            is_verified=bool(raw_p.get("is_verified", False)),
            is_business=bool(raw_p.get("is_business", False)),
            business_category=raw_p.get("business_category"),
            extra_metadata=raw_p.get("extra_metadata", {}),
        )

    def fetch_profile(self, username: str) -> ProfileData:
        return self.get_profile(username)

    def _parse_post(self, raw_post: dict[str, Any]) -> PostData:
        posted_at = None
        if raw_post.get("posted_at"):
            try:
                posted_at = datetime.fromisoformat(raw_post["posted_at"].replace("Z", "+00:00"))
            except ValueError:
                posted_at = datetime.now(UTC)

        return PostData(
            shortcode=raw_post.get("shortcode", ""),
            post_type=raw_post.get("post_type", "image"),
            caption=raw_post.get("caption"),
            posted_at=posted_at,
            likes_count=raw_post.get("likes_count"),
            comments_count=raw_post.get("comments_count"),
            views_count=raw_post.get("views_count"),
            video_duration=raw_post.get("video_duration"),
            is_pinned=bool(raw_post.get("is_pinned", False)),
            location_name=raw_post.get("location_name"),
            hashtags=raw_post.get("hashtags", []),
            mentions=raw_post.get("mentions", []),
            tagged_users=raw_post.get("tagged_users", []),
            media_urls=raw_post.get("media_urls", []),
            accessibility_caption=raw_post.get("accessibility_caption"),
            extra_metadata=raw_post.get("extra_metadata", {}),
        )

    def iter_posts(
        self, username: str, limit: int = 24, strategy: str = "recent"
    ) -> Iterator[PostData]:
        posts = self.fetch_posts(username, limit=limit, strategy=strategy)
        yield from posts

    def fetch_posts(
        self, username: str, limit: int = 24, strategy: str = "recent"
    ) -> list[PostData]:
        data = self._load_fixture(username)
        raw_p = data.get("profile", {})
        if raw_p.get("is_private", False):
            raise ProfilePrivate(f"Demo profile '{username}' is private.")

        raw_posts = data.get("posts", [])
        converted = [self._parse_post(p) for p in raw_posts]

        if strategy == "recent" or len(converted) <= limit:
            return converted[:limit]

        # Balanced selection strategy
        n_recent = max(1, int(limit * 0.60))
        n_top = max(1, int(limit * 0.10))
        n_older = limit - n_recent - n_top

        selected: list[PostData] = []
        seen: set[str] = set()

        for post in converted[:n_recent]:
            if post.shortcode not in seen:
                selected.append(post)
                seen.add(post.shortcode)

        remaining = [p for p in converted if p.shortcode not in seen]
        sorted_top = sorted(
            remaining,
            key=lambda p: (p.likes_count or 0) + (p.comments_count or 0),
            reverse=True,
        )
        for post in sorted_top[:n_top]:
            if post.shortcode not in seen:
                selected.append(post)
                seen.add(post.shortcode)

        remaining_older = [p for p in converted if p.shortcode not in seen]
        if remaining_older and n_older > 0:
            step = max(1, len(remaining_older) // n_older)
            for post in remaining_older[::step][:n_older]:
                if post.shortcode not in seen:
                    selected.append(post)
                    seen.add(post.shortcode)

        for post in converted:
            if len(selected) >= limit:
                break
            if post.shortcode not in seen:
                selected.append(post)
                seen.add(post.shortcode)

        return selected[:limit]

    def get_comments(self, shortcode: str, limit: int = 8) -> list[CommentData]:
        # Search all loaded fixtures or cached fixtures for the comment shortcode
        for fixture in self._cache.values():
            if "comments" in fixture and shortcode in fixture["comments"]:
                raw_comments = fixture["comments"][shortcode]
                results = []
                for rc in raw_comments[:limit]:
                    posted_at = None
                    if rc.get("posted_at"):
                        try:
                            posted_at = datetime.fromisoformat(
                                rc["posted_at"].replace("Z", "+00:00")
                            )
                        except ValueError:
                            posted_at = datetime.now(UTC)
                    results.append(
                        CommentData(
                            external_id=rc.get("external_id", ""),
                            text=rc.get("text", ""),
                            author_hash=rc.get("author_hash", "hash_anon"),
                            likes_count=rc.get("likes_count"),
                            posted_at=posted_at,
                            is_pinned=bool(rc.get("is_pinned", False)),
                        )
                    )
                return results

        # Fallback default mock comments if not explicitly in fixture map
        return [
            CommentData(
                external_id=f"c_{shortcode}_{i}",
                text=f"Love this capture! ✨ #{i}",
                author_hash=f"hash_{i}",
                likes_count=5,
                posted_at=datetime.now(UTC),
            )
            for i in range(1, min(limit + 1, 4))
        ]

    def fetch_comments(self, shortcode: str, limit: int = 8) -> list[CommentData]:
        return self.get_comments(shortcode, limit=limit)

    def get_tagged_posts(self, username: str, limit: int = 10) -> list[PostData]:
        data = self._load_fixture(username)
        raw_tagged = data.get("tagged_posts", [])
        return [self._parse_post(p) for p in raw_tagged[:limit]]

    def fetch_tagged(self, username: str, limit: int = 10) -> list[PostData]:
        return self.get_tagged_posts(username, limit=limit)

    def search_hashtags(self, query: str, limit: int = 10) -> list[str]:
        clean = query.lstrip("#").lower()
        matches = set()
        for fixture in self._cache.values():
            for post in fixture.get("posts", []):
                for tag in post.get("hashtags", []):
                    if clean in tag.lower():
                        matches.add(tag)
        if not matches:
            matches = {clean, f"{clean}photography", f"{clean}vibes"}
        return list(matches)[:limit]

    # =========================================================================
    # v2.1 Demo AI Outputs (TRD §7, AI Analysis §6, Development Phases §5)
    # =========================================================================

    def get_demo_analysis(self, username: str) -> dict[str, Any]:
        """Return pre-computed Analyst pass JSON from fixture."""
        data = self._load_fixture(username)
        return data.get(
            "analysis",
            {
                "profile_type": {
                    "label": "personal creator",
                    "niche": "general",
                    "confidence": "medium",
                },
                "themes": ["lifestyle", "daily moments"],
                "brand_cohesion": "medium",
                "strengths": ["authentic voice"],
                "weaknesses": ["inconsistent posting"],
                "baseline_adjustments": {},
            },
        )

    def get_demo_report(self, username: str, tone: str = "medium") -> dict[str, Any]:
        """Return pre-computed Writer pass Report JSON for given tone from fixture."""
        data = self._load_fixture(username)
        reports = data.get("reports", {})
        if tone in reports:
            return reports[tone]
        if "medium" in reports:
            return reports["medium"]
        if reports:
            return next(iter(reports.values()))

        # Fallback minimal report structure
        return {
            "archetype": {
                "key": "creative_spirit",
                "name": "The Creative Spirit",
                "tagline": "Bringing unique perspective to every frame ✨",
                "alt_taglines": ["Living creatively", "Always capturing", "Everyday magic"],
            },
            "profile_type": {
                "label": "personal creator",
                "niche": "creative storytelling",
                "confidence": "high",
            },
            "tldr": "Authentic visual creator sharing genuine moments with care.",
            "full_summary": f"Profile analysis for @{username} showing consistent creative exploration.",
            "profile_story": [
                {
                    "topic": "identity",
                    "headline": "Visual Voice",
                    "text": "Distinct storytelling through photos and reels.",
                    "chips": ["Creator"],
                    "evidence": ["metric:follower_count"],
                }
            ],
            "roast_lines": [
                {
                    "text": "Your aesthetic is consistent enough to be cataloged in a museum.",
                    "evidence": ["metric:media_count"],
                }
            ],
            "red_flags": [],
            "green_flags": [],
            "plot_twist": {
                "twist": "Takes 50 photos just to post the very first one.",
                "evidence": ["metric:media_count"],
            },
            "key_findings": [],
            "engagement_notes": [],
            "quests": [
                {
                    "title": "Post an unedited photo",
                    "why": "Show the raw reality",
                    "xp": 50,
                }
            ],
            "limitations": [],
            "topics_covered": ["identity"],
            "meta": {
                "provider": "demo",
                "model": "demo-fixtures",
                "prompt_version": 2,
                "schema_version": 2,
                "fallback": False,
                "analysis_from_python": False,
            },
        }

    def get_demo_review(self, username: str) -> dict[str, Any]:
        """Return pre-computed Profile Review JSON from fixture."""
        data = self._load_fixture(username)
        return data.get(
            "review",
            {
                "overall_score": 85,
                "rating_label": "Great",
                "archetype": "The Creative Spirit",
                "profile_type": "personal creator",
                "summary": "Solid visual identity and active audience engagement.",
                "quick_wins": ["Update bio headline", "Pin top 3 carousels"],
                "thirty_day_plan": [
                    {
                        "week": 1,
                        "focus": "Bio",
                        "actions": ["Refresh bio copy"],
                    }
                ],
                "content_ideas": [
                    {
                        "idea": "Behind the scenes process",
                        "format": "Reel",
                        "why": "High save rate",
                    }
                ],
            },
        )


def get_demo_profiles(fixtures_dir: Path | str | None = None) -> list[str]:
    """Helper to list all demo profile usernames."""
    provider = DemoProvider(fixtures_dir)
    return provider.list_available_profiles()
