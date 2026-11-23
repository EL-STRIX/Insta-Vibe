"""Repository for Profile and Collection queries (Database §10)."""

from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import and_, desc, select
from sqlalchemy.orm import Session

from backend.app.core.constants import JobStatus
from backend.app.db.models.module_result import ModuleResult
from backend.app.db.models.profile import Collection, Profile, ProfileSnapshot
from backend.app.pipeline.registry import create_initial_module_results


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
        retention_days: int = 30,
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
