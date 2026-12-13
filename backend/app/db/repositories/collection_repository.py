"""Repository for Profile and Collection queries (Database §10)."""

from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import and_, desc, select
from sqlalchemy.orm import Session

from backend.app.core.constants import JobStatus, ModuleStatus
from backend.app.db.models.content import Comment, ExternalLink, Hashtag, Post, TaggedPost
from backend.app.db.models.module_result import ModuleResult
from backend.app.db.models.profile import Collection, Profile, ProfileSnapshot
from backend.app.pipeline.registry import create_initial_module_results
from backend.app.providers.base import CommentData, PostData


class ProfileRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_by_username(self, username: str) -> Profile | None:
        stmt = select(Profile).where(Profile.username == username.lower().strip())
        return self.db.scalars(stmt).first()

    def create_or_get(self, username: str, profile_url: str | None = None) -> Profile:
        normalized = username.lower().strip()
        profile = self.get_by_username(normalized)
        if not profile:
            profile = Profile(
                username=normalized,
                profile_url=profile_url or f"https://instagram.com/{normalized}/",
            )
            self.db.add(profile)
            self.db.flush()
        return profile

    def delete_by_username(self, username: str) -> int:
        """Delete profile by username. Cascades to all collections, snapshots, posts, vibes, etc."""
        profile = self.get_by_username(username)
        if not profile:
            return 0
        self.db.delete(profile)
        self.db.flush()
        return 1


class CollectionRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_by_id(self, collection_id: int) -> Collection | None:
        stmt = select(Collection).where(Collection.id == collection_id)
        return self.db.scalars(stmt).first()

    def find_recent_completed(
        self, profile_id: int, mode: str, max_age_hours: int = 24
    ) -> Collection | None:
        """Lookup latest completed collection under max_age_hours (Database §10)."""
        cutoff = datetime.now(UTC) - timedelta(hours=max_age_hours)
        stmt = (
            select(Collection)
            .where(
                and_(
                    Collection.profile_id == profile_id,
                    Collection.mode == mode,
                    Collection.status.in_([JobStatus.COMPLETED, JobStatus.PARTIAL]),
                    Collection.created_at >= cutoff,
                )
            )
            .order_by(desc(Collection.created_at))
            .limit(1)
        )
        return self.db.scalars(stmt).first()

    def create_collection(
        self,
        profile_id: int,
        mode: str,
        provider: str = "instaloader",
        configuration: dict[str, Any] | None = None,
        retention_days: int = 1,
    ) -> Collection:
        now = datetime.now(UTC)
        expires_at = now + timedelta(days=retention_days)

        collection = Collection(
            profile_id=profile_id,
            mode=mode,
            provider=provider,
            status=JobStatus.QUEUED.value,
            configuration=configuration or {},
            created_at=now,
            expires_at=expires_at,
        )
        self.db.add(collection)
        self.db.flush()

        # Initialize all 22 module rows per collection (API §9, Database §4.4)
        module_rows = create_initial_module_results(collection.id)
        self.db.add_all(module_rows)
        self.db.flush()

        return collection

    def upsert_snapshot(self, collection_id: int, snapshot_data: dict[str, Any]) -> ProfileSnapshot:
        stmt = select(ProfileSnapshot).where(ProfileSnapshot.collection_id == collection_id)
        snapshot = self.db.scalars(stmt).first()
        if not snapshot:
            snapshot = ProfileSnapshot(collection_id=collection_id, **snapshot_data)
            self.db.add(snapshot)
        else:
            for k, v in snapshot_data.items():
                setattr(snapshot, k, v)
        self.db.flush()
        return snapshot

    def get_module_results(self, collection_id: int) -> list[ModuleResult]:
        stmt = (
            select(ModuleResult)
            .where(ModuleResult.collection_id == collection_id)
            .order_by(ModuleResult.module_number)
        )
        return list(self.db.scalars(stmt).all())

    def update_module_status(
        self,
        collection_id: int,
        module_key: str,
        status: str,
        records_collected: int | None = None,
        payload: dict[str, Any] | None = None,
        data: dict[str, Any] | None = None,
        sampling: dict[str, Any] | None = None,
        error_message: str | None = None,
        message: str | None = None,
        error_code: str | None = None,
    ) -> ModuleResult | None:
        """Update a module result row for the collection (Database §4.4)."""
        stmt = select(ModuleResult).where(
            and_(
                ModuleResult.collection_id == collection_id,
                ModuleResult.module_key == module_key,
            )
        )
        row = self.db.scalars(stmt).first()
        if not row:
            from backend.app.pipeline.registry import REGISTRY_BY_KEY

            defn = REGISTRY_BY_KEY.get(module_key)
            row = ModuleResult(
                collection_id=collection_id,
                module_key=module_key,
                module_number=defn.number if defn else 0,
                module_class=defn.module_class.value if defn else "direct",
                status=status,
                records_collected=records_collected or 0,
            )
            self.db.add(row)

        row.status = status
        if records_collected is not None:
            row.records_collected = records_collected

        data_to_set = data if data is not None else payload
        if data_to_set is not None:
            row.data = data_to_set

        if sampling is not None:
            row.sampling = sampling

        msg_to_set = message if message is not None else error_message
        if msg_to_set is not None:
            row.message = None if msg_to_set == "" else msg_to_set

        if error_code is not None:
            row.error_code = error_code

        if status in (
            ModuleStatus.COMPLETED.value,
            ModuleStatus.PARTIAL.value,
            ModuleStatus.FAILED.value,
            ModuleStatus.SKIPPED.value,
            ModuleStatus.RESTRICTED.value,
            ModuleStatus.UNSUPPORTED.value,
        ):
            row.completed_at = datetime.now(UTC)

        self.db.flush()
        return row

    def upsert_hashtag(self, collection_id: int, tag: str, usage_count: int = 1) -> Hashtag:
        """Upsert a hashtag row with its usage frequency."""
        cleaned_tag = tag.lstrip("#").lower().strip()
        stmt = select(Hashtag).where(
            and_(
                Hashtag.collection_id == collection_id,
                Hashtag.hashtag == cleaned_tag,
            )
        )
        row = self.db.scalars(stmt).first()
        if not row:
            row = Hashtag(
                collection_id=collection_id,
                hashtag=cleaned_tag,
                usage_count=usage_count,
            )
            self.db.add(row)
        else:
            row.usage_count = usage_count

        self.db.flush()
        return row

    def save_hashtags_from_posts(self, collection_id: int, posts: list[Post]) -> list[Hashtag]:
        """Extract all hashtags across collected posts and upsert them with usage counts."""
        from collections import Counter

        all_tags: list[str] = []
        for p in posts:
            if p.hashtags:
                for t in p.hashtags:
                    clean = t.lstrip("#").strip()
                    if clean:
                        all_tags.append(clean.lower())

        counts = Counter(all_tags)
        results: list[Hashtag] = []
        for tag, count in counts.items():
            results.append(self.upsert_hashtag(collection_id, tag, count))
        return results

    def upsert_external_link(
        self, collection_id: int, url: str, link_type: str = "bio"
    ) -> ExternalLink:
        """Upsert an external link (bio link, linktree, etc.)."""
        stmt = select(ExternalLink).where(
            and_(
                ExternalLink.collection_id == collection_id,
                ExternalLink.url == url,
            )
        )
        row = self.db.scalars(stmt).first()
        if not row:
            row = ExternalLink(
                collection_id=collection_id,
                url=url,
                link_type=link_type,
            )
            self.db.add(row)
            self.db.flush()
        return row

    def upsert_posts_batch(self, collection_id: int, posts: list[PostData]) -> list[Post]:
        """Idempotently upsert a batch of posts in one query and one flush."""
        if not posts:
            return []

        shortcodes = [p.shortcode for p in posts]
        existing_rows = list(
            self.db.scalars(
                select(Post).where(
                    and_(
                        Post.collection_id == collection_id,
                        Post.shortcode.in_(shortcodes),
                    )
                )
            ).all()
        )
        by_shortcode: dict[str, Post] = {row.shortcode: row for row in existing_rows}

        result: list[Post] = []
        new_posts: list[Post] = []
        for p in posts:
            meta = {
                "media_urls": p.media_urls,
                "video_duration": p.video_duration,
                "is_pinned": p.is_pinned,
                "tagged_users": p.tagged_users,
                "accessibility_caption": p.accessibility_caption,
                **p.extra_metadata,
            }
            thumb = p.media_urls[0] if p.media_urls else None
            post = by_shortcode.get(p.shortcode)
            if post is None:
                post = Post(
                    collection_id=collection_id,
                    shortcode=p.shortcode,
                    post_type=p.post_type,
                    caption=p.caption,
                    posted_at=p.posted_at,
                    likes_count=p.likes_count,
                    comments_count=p.comments_count,
                    views_count=p.views_count,
                    location_name=p.location_name,
                    hashtags=p.hashtags,
                    mentions=p.mentions,
                    thumbnail_source_url=thumb,
                    media_metadata=meta,
                )
                by_shortcode[p.shortcode] = post
                new_posts.append(post)
            else:
                post.post_type = p.post_type
                post.caption = p.caption
                post.posted_at = p.posted_at
                post.likes_count = p.likes_count
                post.comments_count = p.comments_count
                post.views_count = p.views_count
                post.location_name = p.location_name
                post.hashtags = p.hashtags
                post.mentions = p.mentions
                post.thumbnail_source_url = thumb
                post.media_metadata = meta
            result.append(post)

        if new_posts:
            self.db.add_all(new_posts)
        self.db.flush()
        return result

    def upsert_post(self, collection_id: int, p: PostData) -> Post:
        """Idempotently upsert a post by (collection_id, shortcode)."""
        return self.upsert_posts_batch(collection_id, [p])[0]

    def upsert_comment(self, collection_id: int, post_id: int, c: CommentData) -> Comment:
        """Idempotently upsert a comment by (collection_id, post_id, external_id)."""
        stmt = select(Comment).where(
            and_(
                Comment.collection_id == collection_id,
                Comment.post_id == post_id,
                Comment.external_id == c.external_id,
            )
        )
        comment = self.db.scalars(stmt).first()
        if not comment:
            comment = Comment(
                collection_id=collection_id,
                post_id=post_id,
                external_id=c.external_id,
                text=c.text,
                author_hash=c.author_hash,
                likes_count=c.likes_count,
                commented_at=c.posted_at,
            )
            self.db.add(comment)
        else:
            comment.text = c.text
            comment.author_hash = c.author_hash
            comment.likes_count = c.likes_count
            comment.commented_at = c.posted_at

        self.db.flush()
        return comment

    def upsert_tagged_post(self, collection_id: int, p: PostData) -> TaggedPost:
        """Idempotently upsert a tagged post by (collection_id, shortcode)."""
        stmt = select(TaggedPost).where(
            and_(
                TaggedPost.collection_id == collection_id,
                TaggedPost.shortcode == p.shortcode,
            )
        )
        meta = {
            "media_urls": p.media_urls,
            "author_username": p.tagged_users[0] if p.tagged_users else None,
        }
        tagged = self.db.scalars(stmt).first()
        if not tagged:
            tagged = TaggedPost(
                collection_id=collection_id,
                shortcode=p.shortcode,
                caption=p.caption,
                posted_at=p.posted_at,
                metadata_json=meta,
            )
            self.db.add(tagged)
        else:
            tagged.caption = p.caption
            tagged.posted_at = p.posted_at
            tagged.metadata_json = meta

        self.db.flush()
        return tagged
