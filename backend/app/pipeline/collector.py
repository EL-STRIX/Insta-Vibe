"""Collection pipeline orchestrator (Architecture §4.2, TRD §5.4, API §9-10)."""

from __future__ import annotations

import logging
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.core.config import get_settings
from backend.app.core.constants import (
    Depth,
    ErrorCode,
    JobStatus,
    JobType,
    Mode,
    ModuleStatus,
)
from backend.app.core.exceptions import (
    LoginRequired,
    ProfileNotFound,
    ProfilePrivate,
    RateLimited,
)
from backend.app.db.models.job import Job
from backend.app.db.models.profile import Collection, Profile
from backend.app.db.models.vibe import Vibe
from backend.app.db.repositories.collection_repository import CollectionRepository
from backend.app.db.repositories.job_repository import JobRepository
from backend.app.providers.base import DataSourceProvider
from backend.app.providers.factory import get_provider
from backend.app.worker.circuit_breaker import CircuitBreaker

logger = logging.getLogger("instavibe.pipeline.collector")


class CollectionPipeline:
    """Orchestrates the multi-stage Instagram collection pipeline."""

    def __init__(self, db: Session, provider: DataSourceProvider | None = None) -> None:
        self.db = db
        self.settings = get_settings()
        self.col_repo = CollectionRepository(db)
        self.job_repo = JobRepository(db)
        self.provider = provider

    def run(self, job: Job) -> str:
        """Run the collection pipeline for a given collection Job."""
        now = datetime.now(UTC)
        if not job.collection_id and job.vibe_id:
            vibe_temp = self.db.scalars(select(Vibe).where(Vibe.id == job.vibe_id)).first()
            if vibe_temp and vibe_temp.collection_id:
                job.collection_id = vibe_temp.collection_id

        collection = self.col_repo.get_by_id(job.collection_id)
        if not collection:
            job.status = JobStatus.FAILED.value
            job.error_code = ErrorCode.INTERNAL_ERROR.value
            job.error_message = f"Collection {job.collection_id} not found."
            self.db.commit()
            return JobStatus.FAILED.value

        profile = self.db.scalars(
            select(Profile).where(Profile.id == collection.profile_id)
        ).first()
        if not profile:
            job.status = JobStatus.FAILED.value
            job.error_code = ErrorCode.INTERNAL_ERROR.value
            job.error_message = f"Profile {collection.profile_id} not found."
            self.db.commit()
            return JobStatus.FAILED.value

        vibe = None
        if job.vibe_id:
            vibe = self.db.scalars(select(Vibe).where(Vibe.id == job.vibe_id)).first()

        provider = self.provider or get_provider(
            username=profile.username,
        )

        depth = (
            vibe.depth
            if vibe
            else (job.payload.get("depth", Depth.QUICK.value) if job.payload else Depth.QUICK.value)
        )
        mode = Mode.FULL.value if depth == Depth.FULL.value else Mode.STANDARD.value
        collection.mode = mode

        # Check circuit breaker before hitting live provider
        is_active, cooldown_until, reason = CircuitBreaker.is_cooldown_active(self.db)
        if is_active:
            logger.warning(
                "Collector cooldown active until %s. Aborting live collection.", cooldown_until
            )
            job.status = JobStatus.FAILED.value
            job.error_code = ErrorCode.COOLDOWN_ACTIVE.value
            job.error_message = (
                f"Collector cooldown active until {cooldown_until}. Reason: {reason}"
            )
            if vibe:
                vibe.status = JobStatus.FAILED.value
                vibe.error_code = ErrorCode.COOLDOWN_ACTIVE.value
            self.db.commit()
            return JobStatus.FAILED.value

        had_partial_failure = False

        # =====================================================================
        # Stage 1: resolve_profile
        # =====================================================================
        job.stage = "resolve_profile"
        if vibe:
            vibe.stage = "resolve_profile"
        self.db.commit()

        try:
            profile_data = provider.get_profile(profile.username)
            # Upsert snapshot
            self.col_repo.upsert_snapshot(
                collection.id,
                {
                    "full_name": profile_data.full_name,
                    "biography": profile_data.bio,
                    "external_url": profile_data.external_url,
                    "avatar_source_url": profile_data.avatar_url,
                    "follower_count": profile_data.follower_count,
                    "following_count": profile_data.following_count,
                    "media_count": profile_data.media_count,
                    "is_private": profile_data.is_private,
                    "is_verified": profile_data.is_verified,
                    "business_category": profile_data.business_category,
                    "extra": profile_data.extra_metadata,
                },
            )
            self.col_repo.update_module_status(
                collection.id,
                module_key="profile",
                status=ModuleStatus.COMPLETED.value,
                records_collected=1,
                sampling={
                    "total": 1,
                    "collected": 1,
                    "limit": 1,
                    "method": "direct",
                    "timestamp": now.isoformat(),
                },
            )
            if profile_data.external_url:
                self.col_repo.upsert_external_link(
                    collection.id, profile_data.external_url, link_type="bio"
                )
                self.col_repo.update_module_status(
                    collection.id,
                    module_key="external-links",
                    status=ModuleStatus.COMPLETED.value,
                    records_collected=1,
                    data={"items": [{"url": profile_data.external_url, "link_type": "bio"}]},
                    sampling={
                        "total": 1,
                        "collected": 1,
                        "limit": 1,
                        "method": "bio_link",
                        "timestamp": now.isoformat(),
                    },
                )
            else:
                self.col_repo.update_module_status(
                    collection.id,
                    module_key="external-links",
                    status=ModuleStatus.COMPLETED.value,
                    records_collected=0,
                    data={"items": []},
                    message="No external link in profile bio",
                )

            # Sample followers & following if authenticated session is available
            has_auth = bool(
                getattr(provider, "_session_valid", False)
                or getattr(self.settings, "INSTAGRAM_SESSION_ID", None)
            )
            if has_auth and hasattr(
                provider, "fetch_followers_sample"
            ):
                try:
                    fol_sample = provider.fetch_followers_sample(profile.username, limit=10)
                    self.col_repo.update_module_status(
                        collection.id,
                        module_key="followers",
                        status=ModuleStatus.COMPLETED.value,
                        records_collected=len(fol_sample),
                        data={"items": [{"username": u} for u in fol_sample]},
                        message="" if fol_sample else "No followers returned",
                        sampling={
                            "total": profile_data.follower_count,
                            "collected": len(fol_sample),
                            "method": "authenticated_sample",
                        },
                    )
                except Exception as e:
                    self.col_repo.update_module_status(
                        collection.id,
                        module_key="followers",
                        status=ModuleStatus.RESTRICTED.value,
                        records_collected=0,
                        message=f"Session query restricted by Instagram: {e}",
                    )

            if has_auth and hasattr(
                provider, "fetch_following_sample"
            ):
                try:
                    fng_sample = provider.fetch_following_sample(profile.username, limit=10)
                    self.col_repo.update_module_status(
                        collection.id,
                        module_key="following",
                        status=ModuleStatus.COMPLETED.value,
                        records_collected=len(fng_sample),
                        data={"items": [{"username": u} for u in fng_sample]},
                        message="" if fng_sample else "No following accounts returned",
                        sampling={
                            "total": profile_data.following_count,
                            "collected": len(fng_sample),
                            "method": "authenticated_sample",
                        },
                    )
                except Exception as e:
                    self.col_repo.update_module_status(
                        collection.id,
                        module_key="following",
                        status=ModuleStatus.RESTRICTED.value,
                        records_collected=0,
                        message=f"Session query restricted by Instagram: {e}",
                    )

            self.db.commit()
        except ProfileNotFound as e:
            logger.info("Profile '%s' not found.", profile.username)
            job.status = JobStatus.FAILED.value
            job.error_code = ErrorCode.NOT_FOUND.value
            job.error_message = str(e)
            self.col_repo.update_module_status(
                collection.id,
                module_key="profile",
                status=ModuleStatus.FAILED.value,
                error_message=str(e),
            )
            if vibe:
                vibe.status = JobStatus.FAILED.value
                vibe.error_code = ErrorCode.NOT_FOUND.value
                vibe.error_message = str(e)
            self.db.commit()
            return JobStatus.FAILED.value
        except ProfilePrivate as e:
            logger.info("Profile '%s' is private.", profile.username)
            job.status = JobStatus.FAILED.value
            job.error_code = "PROFILE_PRIVATE"
            job.error_message = str(e)
            self.col_repo.update_module_status(
                collection.id,
                module_key="profile",
                status=ModuleStatus.FAILED.value,
                error_message=str(e),
            )
            if vibe:
                vibe.status = JobStatus.FAILED.value
                vibe.error_code = "PROFILE_PRIVATE"
                vibe.error_message = str(e)
            self.db.commit()
            return JobStatus.FAILED.value
        except (RateLimited, LoginRequired) as e:
            logger.warning("Profile resolution rate-limited/checkpoint: %s", e)
            CircuitBreaker.activate_cooldown(
                self.db,
                self.settings.COOLDOWN_MINUTES,
                reason=f"Rate limited during resolve_profile: {e}",
            )
            job.status = JobStatus.FAILED.value
            job.error_code = ErrorCode.RATE_LIMITED.value
            job.error_message = str(e)
            self.col_repo.update_module_status(
                collection.id,
                module_key="profile",
                status=ModuleStatus.RESTRICTED.value,
                error_message=str(e),
            )
            self._restrict_remaining_modules(collection.id)
            if vibe:
                vibe.status = JobStatus.FAILED.value
                vibe.error_code = ErrorCode.RATE_LIMITED.value
            self.db.commit()
            return JobStatus.FAILED.value

        # =====================================================================
        # Stage 2: collect_posts
        # =====================================================================
        job.stage = "collect_posts"
        if vibe:
            vibe.stage = "collect_posts"
        self.db.commit()

        posts_limit = (
            self.settings.FULL_MAX_POSTS
            if depth == Depth.FULL.value
            else self.settings.QUICK_MAX_POSTS
        )
        strategy = "balanced" if depth == Depth.FULL.value else "recent"

        collected_posts = []
        posts_failed = False
        try:
            raw_posts = provider.fetch_posts(profile.username, limit=posts_limit, strategy=strategy)
            for p in raw_posts:
                saved_post = self.col_repo.upsert_post(collection.id, p)
                collected_posts.append(saved_post)

            # Update snapshot media_count if it was missing from profile header
            if not profile_data.media_count and collected_posts:
                self.col_repo.upsert_snapshot(
                    collection.id,
                    {"media_count": len(collected_posts)},
                )

            reels_count = sum(1 for p in raw_posts if p.post_type == "reel")
            self.col_repo.update_module_status(
                collection.id,
                module_key="posts",
                status=ModuleStatus.COMPLETED.value,
                records_collected=len(raw_posts),
                sampling={
                    "total": profile_data.media_count or len(raw_posts),
                    "collected": len(raw_posts),
                    "limit": posts_limit,
                    "method": strategy,
                    "timestamp": datetime.now(UTC).isoformat(),
                },
            )
            self.col_repo.update_module_status(
                collection.id,
                module_key="reels",
                status=ModuleStatus.COMPLETED.value,
                records_collected=reels_count,
                sampling={
                    "total": reels_count,
                    "collected": reels_count,
                    "limit": posts_limit,
                    "method": "posts_extraction",
                    "timestamp": datetime.now(UTC).isoformat(),
                },
            )
            saved_hashtags = self.col_repo.save_hashtags_from_posts(
                collection.id, collected_posts
            )
            self.col_repo.update_module_status(
                collection.id,
                module_key="hashtags",
                status=ModuleStatus.COMPLETED.value,
                records_collected=len(saved_hashtags),
                data={
                    "items": [
                        {"hashtag": h.hashtag, "usage_count": h.usage_count}
                        for h in saved_hashtags
                    ]
                },
                sampling={
                    "total": len(saved_hashtags),
                    "collected": len(saved_hashtags),
                    "limit": len(saved_hashtags),
                    "method": "caption_extraction",
                    "timestamp": datetime.now(UTC).isoformat(),
                },
            )
            self.db.commit()
        except (RateLimited, LoginRequired) as e:
            logger.warning("Rate limit hit during post collection: %s", e)
            CircuitBreaker.activate_cooldown(
                self.db,
                self.settings.COOLDOWN_MINUTES,
                reason=f"Rate limited during collect_posts: {e}",
            )
            if not collected_posts:
                job.status = JobStatus.FAILED.value
                job.error_code = ErrorCode.RATE_LIMITED.value
                job.error_message = str(e)
                self.col_repo.update_module_status(
                    collection.id,
                    module_key="posts",
                    status=ModuleStatus.RESTRICTED.value,
                    error_message=str(e),
                )
                self._restrict_remaining_modules(collection.id)
                if vibe:
                    vibe.status = JobStatus.FAILED.value
                    vibe.error_code = ErrorCode.RATE_LIMITED.value
                self.db.commit()
                return JobStatus.FAILED.value

            had_partial_failure = True
            posts_failed = True
            self.col_repo.update_module_status(
                collection.id,
                module_key="posts",
                status=ModuleStatus.PARTIAL.value,
                error_message=str(e),
            )
            self._restrict_remaining_modules(collection.id)
        except Exception as e:
            logger.warning("Post collection restricted/failed for '%s': %s", profile.username, e)
            had_partial_failure = True
            posts_failed = True
            self.col_repo.update_module_status(
                collection.id,
                module_key="posts",
                status=ModuleStatus.PARTIAL.value
                if collected_posts
                else ModuleStatus.RESTRICTED.value,
                error_message=str(e),
            )
            self._restrict_remaining_modules(collection.id)
            self.db.commit()

        # =====================================================================
        # Stage 3: collect_comments (optional, bounded)
        # =====================================================================
        job.stage = "collect_comments"
        if vibe:
            vibe.stage = "collect_comments"
        self.db.commit()

        if collected_posts and not posts_failed:
            comment_post_limit = (
                self.settings.QUICK_COMMENT_POSTS if depth == Depth.QUICK.value else 10
            )
            per_post_limit = self.settings.QUICK_COMMENTS_PER_POST
            total_comments = 0

            try:
                for post in collected_posts[:comment_post_limit]:
                    comments = provider.fetch_comments(post.shortcode, limit=per_post_limit)
                    for c in comments:
                        self.col_repo.upsert_comment(collection.id, post.id, c)
                        total_comments += 1

                self.col_repo.update_module_status(
                    collection.id,
                    module_key="comments",
                    status=ModuleStatus.COMPLETED.value,
                    records_collected=total_comments,
                    sampling={
                        "posts_sampled": min(len(collected_posts), comment_post_limit),
                        "collected": total_comments,
                        "limit": per_post_limit,
                        "method": "top_posts",
                        "timestamp": datetime.now(UTC).isoformat(),
                    },
                )
                self.db.commit()
            except Exception as e:
                logger.warning("Optional comments collection failed: %s", e)
                had_partial_failure = True
                self.col_repo.update_module_status(
                    collection.id,
                    module_key="comments",
                    status=ModuleStatus.RESTRICTED.value,
                    error_message=str(e),
                )
                self.db.commit()
        elif not collected_posts:
            self.col_repo.update_module_status(
                collection.id,
                module_key="comments",
                status=ModuleStatus.SKIPPED.value,
                records_collected=0,
                message="No posts available to sample comments",
            )
            self.db.commit()
        else:
            self.col_repo.update_module_status(
                collection.id,
                module_key="comments",
                status=ModuleStatus.SKIPPED.value,
                records_collected=0,
                message="Skipped due to upstream collection constraints",
            )
            self.db.commit()

        # =====================================================================
        # Stage 4: collect_tagged (optional, bounded)
        # =====================================================================
        job.stage = "collect_tagged"
        if vibe:
            vibe.stage = "collect_tagged"
        self.db.commit()

        if not posts_failed:
            try:
                tagged_limit = 10 if depth == Depth.QUICK.value else 20
                tagged_posts = provider.fetch_tagged(profile.username, limit=tagged_limit)
                for tp in tagged_posts:
                    self.col_repo.upsert_tagged_post(collection.id, tp)

                self.col_repo.update_module_status(
                    collection.id,
                    module_key="tagged-posts",
                    status=ModuleStatus.COMPLETED.value,
                    records_collected=len(tagged_posts),
                    sampling={
                        "collected": len(tagged_posts),
                        "limit": tagged_limit,
                        "method": "profile_tagged",
                        "timestamp": datetime.now(UTC).isoformat(),
                    },
                )
                self.db.commit()
            except Exception as e:
                logger.warning("Optional tagged posts collection failed: %s", e)
                self.col_repo.update_module_status(
                    collection.id,
                    module_key="tagged-posts",
                    status=ModuleStatus.SKIPPED.value,
                    records_collected=0,
                    error_message=str(e),
                )
                self.db.commit()
        else:
            self.col_repo.update_module_status(
                collection.id,
                module_key="tagged-posts",
                status=ModuleStatus.SKIPPED.value,
                records_collected=0,
                message="Skipped due to upstream collection constraints",
            )
            self.db.commit()

        # Collect stories and highlights when authenticated session is configured
        has_auth = bool(
            getattr(provider, "_session_valid", False)
            or getattr(self.settings, "INSTAGRAM_SESSION_ID", None)
        )
        if has_auth:
            if hasattr(provider, "fetch_stories"):
                try:
                    stories = provider.fetch_stories(profile.username)
                    self.col_repo.update_module_status(
                        collection.id,
                        module_key="stories",
                        status=ModuleStatus.COMPLETED.value,
                        records_collected=len(stories),
                        data={"items": stories},
                        message=None if stories else "No active stories published in last 24h",
                    )
                except Exception as e:
                    self.col_repo.update_module_status(
                        collection.id,
                        module_key="stories",
                        status=ModuleStatus.RESTRICTED.value,
                        records_collected=0,
                        message=f"Session query restricted by Instagram: {e}",
                    )

            if hasattr(provider, "fetch_highlights"):
                try:
                    highlights = provider.fetch_highlights(profile.username)
                    self.col_repo.update_module_status(
                        collection.id,
                        module_key="highlights",
                        status=ModuleStatus.COMPLETED.value,
                        records_collected=len(highlights),
                        data={"items": highlights},
                        message=None if highlights else "No story highlights found",
                    )
                except Exception as e:
                    self.col_repo.update_module_status(
                        collection.id,
                        module_key="highlights",
                        status=ModuleStatus.RESTRICTED.value,
                        records_collected=0,
                        message=f"Session query restricted by Instagram: {e}",
                    )
            self.db.commit()

        # =====================================================================
        # Stage 5: derived_and_statistics (TRD §5.4, Architecture §7)
        # =====================================================================
        job.stage = "statistics"
        if vibe:
            vibe.stage = "statistics"
        self.db.commit()

        # Compute facts, radar, and statistics (works with or without posts)
        from backend.app.db.models.content import Comment
        from backend.app.db.models.profile import ProfileSnapshot
        from backend.app.stats import (
            calculate_baseline_category_scores,
            calculate_overall_rating,
            calculate_radar_axes,
            calculate_vibe_score,
            compute_profile_facts,
            determine_archetype,
            save_all_statistics,
        )

        snapshot = self.db.scalars(
            select(ProfileSnapshot).where(ProfileSnapshot.collection_id == collection.id)
        ).first()
        comments = list(
            self.db.scalars(select(Comment).where(Comment.collection_id == collection.id)).all()
        )

        facts = compute_profile_facts(collected_posts, snapshot, comments)
        radar = calculate_radar_axes(facts)
        vibe_score = calculate_vibe_score(radar)
        archetype = determine_archetype(facts, radar)
        baselines = calculate_baseline_category_scores(facts, radar)
        overall_rating, overall_label = calculate_overall_rating(baselines)

        save_all_statistics(
            self.db,
            collection.id,
            facts,
            radar,
            vibe_score,
            archetype,
            baselines,
            overall_rating,
            overall_label,
        )

        derived_status = (
            ModuleStatus.RESTRICTED.value if posts_failed else ModuleStatus.COMPLETED.value
        )

        # Likes module
        likes_records = sum(p.likes_count for p in collected_posts if p.likes_count is not None)
        self.col_repo.update_module_status(
            collection.id,
            module_key="likes",
            status=derived_status,
            records_collected=likes_records,
            data={"avg_likes": facts.get("avg_likes"), "median_likes": facts.get("median_likes")},
            sampling={"method": "derived_from_posts", "timestamp": datetime.now(UTC).isoformat()},
        )

        # Mentions module
        all_mentions: set[str] = set()
        for p in collected_posts:
            if p.mentions:
                all_mentions.update(p.mentions)
        self.col_repo.update_module_status(
            collection.id,
            module_key="mentions",
            status=derived_status,
            records_collected=len(all_mentions),
            data={"items": [{"username": m} for m in sorted(all_mentions)]},
            sampling={"method": "caption_mentions", "timestamp": datetime.now(UTC).isoformat()},
        )

        # Locations module
        locations_with_data = [p for p in collected_posts if p.location_name]
        self.col_repo.update_module_status(
            collection.id,
            module_key="locations",
            status=derived_status,
            records_collected=len(locations_with_data),
            data={
                "items": [
                    {"location_name": p.location_name, "shortcode": p.shortcode}
                    for p in locations_with_data
                ]
            },
            sampling={"method": "post_locations", "timestamp": datetime.now(UTC).isoformat()},
        )

        # Collaboration module
        collab_posts = [
            p
            for p in collected_posts
            if p.is_sponsored or (p.media_metadata and p.media_metadata.get("tagged_users"))
        ]
        self.col_repo.update_module_status(
            collection.id,
            module_key="collaboration",
            status=derived_status,
            records_collected=len(collab_posts),
            data={"items": [{"shortcode": p.shortcode} for p in collab_posts]},
            sampling={"method": "sponsor_and_tagged", "timestamp": datetime.now(UTC).isoformat()},
        )

        # Audio module (derived from video/reel posts)
        audio_posts = [
            p
            for p in collected_posts
            if p.post_type in ("reel", "video")
            or (p.media_metadata and (p.media_metadata.get("audio_title") or p.media_metadata.get("product_type") == "clips"))
        ]
        self.col_repo.update_module_status(
            collection.id,
            module_key="audio",
            status=derived_status,
            records_collected=len(audio_posts),
            message="",
            data={
                "items": [
                    {
                        "shortcode": p.shortcode,
                        "post_type": p.post_type,
                        "audio_title": (p.media_metadata or {}).get("audio_title", "Original / Reel Audio"),
                    }
                    for p in audio_posts
                ]
            },
            sampling={"method": "derived_from_reels_and_videos", "timestamp": datetime.now(UTC).isoformat()},
        )

        # Analytics module
        saved_stats_count = len(facts) + len(radar.to_dict()) + len(baselines) + 2
        self.col_repo.update_module_status(
            collection.id,
            module_key="analytics",
            status=ModuleStatus.COMPLETED.value,
            records_collected=saved_stats_count,
            data={"vibe_score": vibe_score, "archetype": archetype.name},
            sampling={"method": "derived_analytics", "timestamp": datetime.now(UTC).isoformat()},
        )

        # History module
        prev_count = (
            self.db.scalars(
                select(func.count(Collection.id)).where(
                    Collection.profile_id == collection.profile_id,
                    Collection.status == JobStatus.COMPLETED.value,
                    Collection.id != collection.id,
                )
            ).first()
            or 0
        )
        self.col_repo.update_module_status(
            collection.id,
            module_key="history",
            status=ModuleStatus.COMPLETED.value,
            records_collected=prev_count + 1,
            data={"historical_snapshots": prev_count},
            sampling={"method": "profile_history", "timestamp": datetime.now(UTC).isoformat()},
        )
        self.db.commit()

        # =====================================================================
        # Stage 6: finalize & Enqueue AI Analysis
        # =====================================================================
        final_status = JobStatus.PARTIAL.value if had_partial_failure else JobStatus.COMPLETED.value

        collection.status = final_status
        job.status = final_status
        job.stage = "finalize"
        job.completed_at = datetime.now(UTC)

        if vibe:
            vibe.collection_id = collection.id
            vibe.status = final_status
            vibe.stage = "finalize"

        # Enqueue ai_analysis job automatically upon collection completion
        self._enqueue_ai_analysis(collection, vibe)

        self.db.commit()
        logger.info(
            "Collection pipeline finished for collection id=%s (status=%s). Enqueued ai_analysis.",
            collection.id,
            final_status,
        )
        return final_status

    def _restrict_remaining_modules(self, collection_id: int) -> None:
        """Mark remaining provider-backed modules restricted on circuit breaker trip."""
        modules = self.col_repo.get_module_results(collection_id)
        for m in modules:
            if m.status == ModuleStatus.PENDING.value and m.module_key in (
                "posts",
                "reels",
                "comments",
                "tagged-posts",
            ):
                m.status = ModuleStatus.RESTRICTED.value
                m.completed_at = datetime.now(UTC)

    def _enqueue_ai_analysis(self, collection: Collection, vibe: Vibe | None) -> Job:
        """Automatically enqueue the subsequent ai_analysis job."""
        depth = vibe.depth if vibe else Depth.QUICK.value
        tone = vibe.tone_requested if vibe else "medium"

        return self.job_repo.create_job(
            job_type=JobType.AI_ANALYSIS.value,
            vibe_id=vibe.id if vibe else None,
            collection_id=collection.id,
            payload={"depth": depth, "tone": tone},
        )
