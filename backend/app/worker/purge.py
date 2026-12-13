"""Purge engine for expired collections, orphaned media, and old scan counters (Database §9, Security §3)."""

import logging
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from backend.app.core.config import Settings, get_settings
from backend.app.core.constants import JobStatus
from backend.app.db.models.job import Job
from backend.app.db.models.operational import MediaAsset, ScanCounter
from backend.app.db.models.profile import Collection, Profile
from backend.app.db.models.vibe import Vibe

logger = logging.getLogger("instavibe.purge")


class PurgeService:
    def __init__(self, db: Session, settings: Settings | None = None):
        self.db = db
        self.settings = settings or get_settings()

    def run_purge(self) -> dict[str, int]:
        """Execute complete retention purge:

        1. Expired collections (expires_at < now(UTC)) -> delete media files, delete collections (cascades).
        2. Orphaned media assets (no profile_id or referencing profile deleted, or unreferenced).
        3. Old scan counters older than 7 days.
        """
        now = datetime.now(UTC)
        media_cache_dir = Path(self.settings.MEDIA_CACHE_DIR)

        stats = {
            "expired_collections_purged": 0,
            "expired_vibes_purged": 0,
            "expired_profiles_purged": 0,
            "media_files_deleted": 0,
            "orphaned_media_purged": 0,
            "old_counters_purged": 0,
            "old_jobs_purged": 0,
        }
        retention_cutoff = now - timedelta(days=self.settings.RETENTION_DAYS)

        # ---------------------------------------------------------------------
        # 1. Expired Collections
        # ---------------------------------------------------------------------
        expired_colls_stmt = select(Collection).where(Collection.expires_at < now)
        expired_colls = self.db.scalars(expired_colls_stmt).all()
        expired_profile_ids = {c.profile_id for c in expired_colls}

        if expired_profile_ids:
            # Check media assets linked to profiles whose collections expired
            # If all collections of a profile are expired, clean its media assets
            for pid in expired_profile_ids:
                active_colls = self.db.scalars(
                    select(Collection.id).where(
                        Collection.profile_id == pid,
                        Collection.expires_at >= now,
                    )
                ).all()
                if not active_colls:
                    # Clean up all media assets for this profile
                    p_assets = self.db.scalars(
                        select(MediaAsset).where(MediaAsset.profile_id == pid)
                    ).all()
                    for asset in p_assets:
                        try:
                            fpath = Path(asset.file_path)
                            if fpath.exists() and fpath.is_file():
                                fpath.unlink()
                                stats["media_files_deleted"] += 1
                        except OSError as e:
                            logger.warning("Failed to delete media file %s: %s", asset.file_path, e)
                        self.db.delete(asset)

        for coll in expired_colls:
            self.db.delete(coll)
            stats["expired_collections_purged"] += 1

        self.db.flush()

        # Delete expired Vibes (older than RETENTION_DAYS / 24h)
        expired_vibes = self.db.scalars(
            select(Vibe).where(Vibe.created_at < retention_cutoff)
        ).all()
        for v in expired_vibes:
            self.db.delete(v)
            stats["expired_vibes_purged"] += 1

        # Clean profiles whose collections all expired (or older than retention_cutoff with no active collections)
        candidate_pids = set(expired_profile_ids)
        old_profiles = self.db.scalars(
            select(Profile.id).where(Profile.created_at < retention_cutoff)
        ).all()
        candidate_pids.update(old_profiles)

        for pid in candidate_pids:
            remaining_colls = self.db.scalars(
                select(Collection.id).where(Collection.profile_id == pid)
            ).first()
            if not remaining_colls:
                prof = self.db.get(Profile, pid)
                if prof:
                    self.db.delete(prof)
                    stats["expired_profiles_purged"] += 1

        self.db.flush()

        # ---------------------------------------------------------------------
        # 2. Orphaned Media Assets & Missing Files
        # ---------------------------------------------------------------------
        all_assets = self.db.scalars(select(MediaAsset)).all()
        for asset in all_assets:
            fpath = Path(asset.file_path)
            # If file does not exist on disk, remove the dangling DB row
            if not fpath.exists():
                self.db.delete(asset)
                stats["orphaned_media_purged"] += 1
            # If media file has not been accessed for RETENTION_DAYS
            elif (
                asset.last_accessed_at
                and (
                    now
                    - asset.last_accessed_at.replace(
                        tzinfo=UTC
                        if asset.last_accessed_at.tzinfo is None
                        else asset.last_accessed_at.tzinfo
                    )
                ).days
                >= self.settings.RETENTION_DAYS
            ):
                try:
                    if fpath.is_file():
                        fpath.unlink()
                        stats["media_files_deleted"] += 1
                except OSError:
                    pass
                self.db.delete(asset)
                stats["orphaned_media_purged"] += 1

        # Also purge any unreferenced bin files in MEDIA_CACHE_DIR not in media_assets
        if media_cache_dir.exists():
            known_hashes = {a.url_hash for a in self.db.scalars(select(MediaAsset)).all()}
            for f in media_cache_dir.glob("*.bin"):
                file_stem = f.stem
                if file_stem not in known_hashes:
                    try:
                        f.unlink()
                        stats["media_files_deleted"] += 1
                    except OSError:
                        pass

        self.db.flush()

        # ---------------------------------------------------------------------
        # 3. Old Scan Counters & Completed/Failed Jobs
        # ---------------------------------------------------------------------
        counter_cutoff = (now - timedelta(days=max(2, self.settings.RETENTION_DAYS))).date()
        del_counters_stmt = delete(ScanCounter).where(ScanCounter.day < counter_cutoff)
        del_result = self.db.execute(del_counters_stmt)
        stats["old_counters_purged"] = del_result.rowcount or 0

        del_jobs_stmt = (
            delete(Job)
            .where(
                Job.created_at < retention_cutoff,
                Job.status.in_([JobStatus.COMPLETED.value, JobStatus.FAILED.value]),
            )
            .execution_options(synchronize_session=False)
        )
        job_del_result = self.db.execute(del_jobs_stmt)
        stats["old_jobs_purged"] = job_del_result.rowcount or 0

        self.db.commit()
        logger.info("Purge job completed successfully: %s", stats)
        return stats
