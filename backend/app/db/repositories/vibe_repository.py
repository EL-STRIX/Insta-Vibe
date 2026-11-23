"""Repository for Vibe operations and queries (Database §10)."""

from sqlalchemy import and_, desc, select
from sqlalchemy.orm import Session

from backend.app.core.constants import JobStatus, ReportState, ReviewState
from backend.app.db.models.vibe import Vibe


class VibeRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_by_public_id(self, public_id: str) -> Vibe | None:
        stmt = select(Vibe).where(Vibe.public_id == public_id)
        return self.db.scalars(stmt).first()

    def get_by_public_id_and_device(self, public_id: str, device_id: str) -> Vibe | None:
        stmt = select(Vibe).where(and_(Vibe.public_id == public_id, Vibe.device_id == device_id))
        return self.db.scalars(stmt).first()

    def find_inflight(self, device_id: str, profile_id: int, depth: str) -> Vibe | None:
        """Find an existing queued or running vibe for the same device, profile, and depth."""
        stmt = (
            select(Vibe)
            .where(
                and_(
                    Vibe.device_id == device_id,
                    Vibe.profile_id == profile_id,
                    Vibe.depth == depth,
                    Vibe.status.in_([JobStatus.QUEUED.value, JobStatus.RUNNING.value]),
                )
            )
            .order_by(desc(Vibe.created_at))
            .limit(1)
        )
        return self.db.scalars(stmt).first()

    def list_by_device(
        self, device_id: str, page: int = 1, page_size: int = 20
    ) -> tuple[list[Vibe], int]:
        """Paginated list of vibes owned by device_id."""
        offset = (page - 1) * page_size
        stmt = (
            select(Vibe)
            .where(Vibe.device_id == device_id)
            .order_by(desc(Vibe.created_at))
            .offset(offset)
            .limit(page_size)
        )
        items = list(self.db.scalars(stmt).all())

        # Count total
        count_stmt = select(Vibe.id).where(Vibe.device_id == device_id)
        total = len(self.db.scalars(count_stmt).all())
        return items, total

    def find_previous_vibe_for_glowup(
        self, profile_id: int, device_id: str, current_vibe_id: int
    ) -> Vibe | None:
        """Find the most recent earlier completed/partial vibe of the same profile on this device."""
        stmt = (
            select(Vibe)
            .where(
                and_(
                    Vibe.profile_id == profile_id,
                    Vibe.device_id == device_id,
                    Vibe.id != current_vibe_id,
                    Vibe.status.in_([JobStatus.COMPLETED.value, JobStatus.PARTIAL.value]),
                )
            )
            .order_by(desc(Vibe.created_at))
            .limit(1)
        )
        return self.db.scalars(stmt).first()

    def create_vibe(
        self,
        public_id: str,
        device_id: str,
        profile_id: int,
        depth: str,
        tone_requested: str,
        tone_applied: str,
        collection_id: int | None = None,
        from_cache: bool = False,
        status: str = JobStatus.QUEUED.value,
        report_state: str = ReportState.PENDING.value,
        review_state: str = ReviewState.NONE.value,
    ) -> Vibe:
        vibe = Vibe(
            public_id=public_id,
            device_id=device_id,
            profile_id=profile_id,
            collection_id=collection_id,
            depth=depth,
            tone_requested=tone_requested,
            tone_applied=tone_applied,
            status=status,
            report_state=report_state,
            review_state=review_state,
            from_cache=from_cache,
        )
        self.db.add(vibe)
        self.db.flush()
        return vibe
