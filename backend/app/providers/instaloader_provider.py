"""Instaloader-backed Instagram data provider (TRD §4.2-4.3, API §9-10).

CRITICAL RULE: This is the ONLY file in the entire backend allowed to import instaloader.
All errors are translated into typed exceptions before bubbling up.
"""

from __future__ import annotations

import hashlib
import logging
import random
import re
import time
from collections.abc import Iterator
from datetime import UTC, datetime
from typing import Any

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

router = None
logger = logging.getLogger("instavibe.provider.instaloader")


class InstaloaderProvider(DataSourceProvider):
    """Instaloader implementation of DataSourceProvider."""

    name: str = "instaloader"

    # Capability mapping per API §9 Module Registry (18 active modules)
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
        "locations": "derived",
        "hashtags": "derived",
        "audio": "limited",
        "collaboration": "derived",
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

        self._profile_cache: dict[str, instaloader.Profile] = {}
        self._session_valid: bool = False
        self._auth_error: str | None = None

        if self.settings.APP_ENV != "testing":
            self._init_auth()
        elif getattr(self.settings, "INSTAGRAM_SESSION_ID", None):
            self._configure_session(self.settings.INSTAGRAM_SESSION_ID)

    def _init_auth(self) -> None:
        """Authenticate using saved session file, username/password login, or sessionid."""
        from pathlib import Path

        ig_user = (getattr(self.settings, "INSTAGRAM_USERNAME", "") or "").strip()
        ig_pass = getattr(self.settings, "INSTAGRAM_PASSWORD", "") or ""
        session_file = Path(
            getattr(self.settings, "INSTAGRAM_SESSION_FILE", "./.instaloader_session")
            or "./.instaloader_session"
        )

        # 1. Try loading existing saved Instaloader session file
        if ig_user and session_file.exists():
            try:
                self.loader.load_session_from_file(ig_user, str(session_file))
                logged_in = self.loader.test_login()
                if logged_in:
                    self.loader.context.username = logged_in
                    self._session_valid = True
                    logger.info("Loaded saved Instagram session for '%s'", logged_in)
                    return
                logger.warning("Saved Instagram session file is expired; re-authenticating.")
                self._clear_session_cookies()
            except Exception as exc:
                logger.warning("Failed to load saved session file (%s); re-authenticating.", exc)
                self._clear_session_cookies()

        # 2. Try username/password login and persist session file
        if ig_user and ig_pass:
            try:
                self.loader.login(ig_user, ig_pass)
                self._session_valid = True
                self.loader.context.username = ig_user
                try:
                    self.loader.save_session_to_file(str(session_file))
                except Exception as save_exc:
                    logger.debug("Could not save session file: %s", save_exc)
                logger.info("Logged into Instagram as '%s' and saved session file.", ig_user)
                return
            except instaloader.exceptions.TwoFactorAuthRequiredException:
                self._auth_error = (
                    f"Instagram 2FA required for '{ig_user}'. Complete 2FA or use session file."
                )
                logger.warning(self._auth_error)
            except instaloader.exceptions.BadCredentialsException:
                self._auth_error = f"Instagram rejected username/password for '{ig_user}'."
                logger.warning(self._auth_error)
            except Exception as exc:
                self._auth_error = f"Instagram login failed for '{ig_user}': {exc}"
                logger.warning(self._auth_error)
            self._clear_session_cookies()

        # 3. Fallback to raw sessionid cookie if provided
        if getattr(self.settings, "INSTAGRAM_SESSION_ID", None):
            self._configure_session(self.settings.INSTAGRAM_SESSION_ID)

    def _configure_session(self, raw_session_id: str) -> None:
        """Configure session cookies + csrftoken and validate upfront when not testing."""
        import urllib.parse

        clean_session = urllib.parse.unquote(raw_session_id).strip()
        if not clean_session:
            return

        user_id = clean_session.split(":")[0]
        sess = self.loader.context._session
        sess.headers.update(
            {
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/124.0.0.0 Safari/537.36"
                ),
                "X-IG-App-ID": "936619743392459",
            }
        )

        if self.settings.APP_ENV != "testing":
            try:
                sess.get("https://www.instagram.com/", timeout=10)
                csrf = sess.cookies.get("csrftoken", "")
                if csrf:
                    sess.headers["X-CSRFToken"] = csrf
            except Exception as exc:
                logger.debug("Could not prefetch Instagram csrftoken: %s", exc)

        sess.cookies.set("sessionid", clean_session, domain=".instagram.com")
        sess.cookies.set("ds_user_id", user_id, domain=".instagram.com")
        self.loader.context.username = user_id

        if self.settings.APP_ENV == "testing":
            self._session_valid = True
            return

        # Validate session upfront so expired cookies don't poison public Polaris/GraphQL requests
        try:
            logged_in_user = self.loader.test_login()
            if logged_in_user:
                self.loader.context.username = logged_in_user
                self._session_valid = True
                logger.info("Authenticated Instagram session active for '%s'", logged_in_user)
            else:
                logger.warning(
                    "INSTAGRAM_SESSION_ID was rejected by Instagram (not logged in). "
                    "Clearing stale cookies and falling back to public extraction."
                )
                self._clear_session_cookies()
        except Exception as exc:
            logger.warning("Instagram session validation failed (%s); falling back to public.", exc)
            self._clear_session_cookies()

    def _clear_session_cookies(self) -> None:
        """Remove stale session cookies so public requests are not redirected to login."""
        self._session_valid = False
        self.loader.context.username = None
        for name in ("sessionid", "ds_user_id"):
            try:
                self.loader.context._session.cookies.clear(
                    domain=".instagram.com", path="/", name=name
                )
            except (KeyError, ValueError):
                pass

    def _get_cached_profile(self, username: str) -> instaloader.Profile:
        """Return cached instaloader.Profile to avoid redundant profile fetches per scan."""
        key = username.lower()
        if key not in self._profile_cache:
            self._profile_cache[key] = instaloader.Profile.from_username(
                self.loader.context, username
            )
        return self._profile_cache[key]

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
            profile = self._get_cached_profile(username)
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

            has_public_story = bool(
                node.get("has_public_story")
                or (node.get("latest_reel_media") or 0) > 0
            )
            igtv_count = (
                node.get("edge_felix_video_timeline", {}).get("count", 0)
                if isinstance(node.get("edge_felix_video_timeline"), dict)
                else 0
            )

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
                    "has_public_story": has_public_story,
                    "igtv_count": igtv_count,
                },
            )
        except Exception as e:
            raise self._translate_error(e, target=username) from e

    def fetch_profile(self, username: str) -> ProfileData:
        """Alias for get_profile."""
        return self.get_profile(username)

    def _convert_raw_node(self, node: dict[str, Any]) -> PostData | None:
        """Convert an Instagram Polaris media edge or raw GraphQL node dictionary into PostData."""
        if not isinstance(node, dict):
            return None

        shortcode = node.get("code") or node.get("shortcode")
        if not shortcode:
            return None

        typename = node.get("__typename") or ""
        prod_type = node.get("product_type") or ""
        media_type = node.get("media_type")

        if prod_type == "clips" or "Video" in typename or media_type == 2:
            post_type = "reel" if prod_type == "clips" else "video"
        elif "Carousel" in typename or media_type == 8 or "Sidecar" in typename:
            post_type = "carousel"
        else:
            post_type = "image"

        caption_text = None
        cap_val = node.get("caption")
        if isinstance(cap_val, dict):
            caption_text = cap_val.get("text")
        elif isinstance(cap_val, str):
            caption_text = cap_val
        elif isinstance(node.get("edge_media_to_caption"), dict):
            edges = node["edge_media_to_caption"].get("edges", [])
            if edges and isinstance(edges[0], dict):
                caption_text = edges[0].get("node", {}).get("text")

        # Snowflake timestamp calculation from pk if available
        posted_at = datetime.now(UTC)
        pk_val = node.get("pk") or node.get("id")
        if pk_val:
            try:
                numeric_pk = int(str(pk_val).replace("POLARIS_", "").split("_")[0])
                ms = (numeric_pk >> 23) + 1314220021721
                posted_at = datetime.fromtimestamp(ms / 1000.0, tz=UTC)
            except Exception:
                pass
        elif node.get("taken_at_timestamp"):
            try:
                posted_at = datetime.fromtimestamp(int(node["taken_at_timestamp"]), tz=UTC)
            except Exception:
                pass

        hashtags = re.findall(r"#(\w+)", caption_text) if caption_text else []
        mentions = re.findall(r"@(\w+)", caption_text) if caption_text else []

        display_url = node.get("display_uri") or node.get("display_url")
        media_urls = [display_url] if display_url else []

        likes = node.get("like_count")
        if likes is None and isinstance(node.get("edge_liked_by"), dict):
            likes = node["edge_liked_by"].get("count")

        comments = node.get("comment_count")
        if comments is None and isinstance(node.get("edge_media_to_comment"), dict):
            comments = node["edge_media_to_comment"].get("count")

        views = node.get("view_count") or node.get("video_view_count")
        location_obj = node.get("location")
        loc_name = location_obj.get("name") if isinstance(location_obj, dict) else None

        tagged_users: list[str] = []
        tagged_conn = node.get("edge_media_to_tagged_user")
        if isinstance(tagged_conn, dict):
            for t_edge in tagged_conn.get("edges", []):
                uname = (
                    t_edge.get("node", {}).get("user", {}).get("username")
                    if isinstance(t_edge, dict)
                    else None
                )
                if uname:
                    tagged_users.append(uname)
        elif isinstance(node.get("usertags"), dict):
            for ut in node["usertags"].get("in", []):
                uname = ut.get("user", {}).get("username") if isinstance(ut, dict) else None
                if uname:
                    tagged_users.append(uname)

        return PostData(
            shortcode=shortcode,
            post_type=post_type,
            caption=caption_text,
            posted_at=posted_at,
            likes_count=likes,
            comments_count=comments,
            views_count=views,
            video_duration=node.get("video_duration"),
            is_pinned=bool(node.get("is_pinned", False)),
            location_name=loc_name,
            hashtags=hashtags,
            mentions=mentions,
            tagged_users=tagged_users,
            media_urls=media_urls,
            accessibility_caption=node.get("accessibility_caption"),
            extra_metadata={
                "typename": typename,
                "product_type": prod_type,
            },
        )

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

        caption = None
        try:
            caption = post.caption or None
        except Exception:
            raw_node = getattr(post, "_node", {})
            if isinstance(raw_node, dict):
                cap = raw_node.get("caption")
                if isinstance(cap, dict):
                    caption = cap.get("text")
                elif isinstance(cap, str):
                    caption = cap

        return PostData(
            shortcode=post.shortcode,
            post_type=post_type,
            caption=caption,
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

    @staticmethod
    def _extract_polaris_edges(data: Any) -> tuple[list[Any], dict[str, Any]]:
        """Extract edges and page_info from Polaris or GraphQL timeline responses."""
        if not isinstance(data, dict):
            return [], {}
        edges = data.get("edges") or []
        page_info = data.get("page_info") or {}
        if not edges and isinstance(data.get("data"), dict):
            node_dict = data["data"].get("node", {})
            if isinstance(node_dict, dict):
                conn = (
                    node_dict.get("polaris_ordered_timeline_connection")
                    or node_dict.get("edge_owner_to_timeline_media")
                )
                if isinstance(conn, dict):
                    edges = conn.get("edges", [])
                    page_info = conn.get("page_info", {})
        return edges, page_info

    def _run_polaris_pagination(
        self,
        profile: instaloader.Profile,
        fetch_cap: int,
        converted: list[PostData],
        seen_shortcodes: set[str],
    ) -> None:
        """Paginate Polaris/GraphQL timeline using Instaloader's internal iterator."""
        it = profile.get_posts()
        query_fn = getattr(it, "_query", None)
        if not callable(query_fn):
            return
        cursor = None
        while len(converted) < fetch_cap:
            data = query_fn(after=cursor) if cursor else query_fn()
            edges, page_info = self._extract_polaris_edges(data)
            if not edges:
                break
            for edge in edges:
                n = edge.get("node", edge) if isinstance(edge, dict) else {}
                p_data = self._convert_raw_node(n)
                if p_data and p_data.shortcode not in seen_shortcodes:
                    converted.append(p_data)
                    seen_shortcodes.add(p_data.shortcode)
                    if len(converted) >= fetch_cap:
                        break
            if not page_info.get("has_next_page") or not page_info.get("end_cursor"):
                break
            cursor = page_info.get("end_cursor")

    def fetch_posts(
        self, username: str, limit: int = 24, strategy: str = "recent"
    ) -> list[PostData]:
        """Fetch posts with strategy: 'recent' (Quick) or 'full'/'balanced' (API §10)."""
        self._pace()
        try:
            profile = self._get_cached_profile(username)
            if profile.is_private:
                raise ProfilePrivate(f"Profile '{username}' is private.")

            # Load candidate posts up to a reasonable buffer
            fetch_cap = max(limit, min(limit * 2, 100))
            converted: list[PostData] = []
            seen_shortcodes: set[str] = set()

            # Strategy 1: Fast direct Polaris query (reliable against modern Instagram formats)
            try:
                self._run_polaris_pagination(profile, fetch_cap, converted, seen_shortcodes)
            except Exception as e:
                logger.debug("Polaris query extraction exception: %s", e)

            # Strategy 1b: If session was rejected or expired by Instagram, retry unauthenticated with full pagination
            has_session = any(
                c.name == "sessionid" for c in self.loader.context._session.cookies
            )
            if not converted and has_session:
                try:
                    clean_loader = instaloader.Instaloader(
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
                    clean_prof = instaloader.Profile.from_username(clean_loader.context, username)
                    self._run_polaris_pagination(clean_prof, fetch_cap, converted, seen_shortcodes)
                except Exception as ex:
                    logger.debug("Unauthenticated Polaris fallback error: %s", ex)

            # Strategy 2: Fallback to standard Instaloader iteration (supports test mocks & legacy structures)
            if not converted:
                try:
                    for post in profile.get_posts():
                        p_data = self._convert_post(post)
                        if p_data.shortcode not in seen_shortcodes:
                            converted.append(p_data)
                            seen_shortcodes.add(p_data.shortcode)
                        if len(converted) >= fetch_cap:
                            break
                except Exception:
                    pass

            if not converted:
                return []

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
            profile = self._get_cached_profile(username)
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

    def fetch_followers_sample(self, username: str, limit: int = 10) -> list[str]:
        """Sample followers list when session cookie is provided."""
        self._pace()
        try:
            profile = self._get_cached_profile(username)
            followers: list[str] = []
            for f in profile.get_followers():
                followers.append(f.username)
                if len(followers) >= limit:
                    break
            return followers
        except Exception as e:
            raise self._translate_error(e, target=username) from e

    def fetch_following_sample(self, username: str, limit: int = 10) -> list[str]:
        """Sample following list when session cookie is provided."""
        self._pace()
        try:
            profile = self._get_cached_profile(username)
            following: list[str] = []
            for f in profile.get_followees():
                following.append(f.username)
                if len(following) >= limit:
                    break
            return following
        except Exception as e:
            raise self._translate_error(e, target=username) from e

    def fetch_stories(self, username: str) -> list[dict[str, Any]]:
        """Fetch active stories when session cookie is provided."""
        self._pace()
        try:
            profile = self._get_cached_profile(username)
            items: list[dict[str, Any]] = []
            for story in self.loader.get_stories(userids=[profile.userid]):
                for item in story.get_items():
                    items.append({
                        "id": str(item.mediaid),
                        "date": item.date_utc.isoformat() if hasattr(item, "date_utc") else None,
                        "is_video": item.is_video,
                    })
            return items
        except Exception as e:
            raise self._translate_error(e, target=username) from e

    def fetch_highlights(self, username: str) -> list[dict[str, Any]]:
        """Fetch story highlights when session cookie is provided."""
        self._pace()
        try:
            profile = self._get_cached_profile(username)
            items: list[dict[str, Any]] = []
            for h in self.loader.get_highlights(profile.userid):
                items.append({
                    "title": h.title,
                    "item_count": h.itemcount,
                })
            return items
        except Exception as e:
            raise self._translate_error(e, target=username) from e
