"""Repository for operational state, daily rate counters, and media assets (Database §8.3-§8.5)."""

from datetime import UTC, date, datetime, time, timedelta

from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from backend.app.core.config import Settings, get_settings
from backend.app.core.constants import CounterKind, CounterScope
from backend.app.core.exceptions import DailyLimitReachedException
from backend.app.db.models.operational import MediaAsset, ScanCounter, SystemState


def get_next_utc_midnight_iso() -> str:
    """Return ISO 8601 string for the next UTC midnight (when daily limits reset)."""
    now = datetime.now(UTC)
    tomorrow = now.date() + timedelta(days=1)
    reset_dt = datetime.combine(tomorrow, time.min, tzinfo=UTC)
    return reset_dt.isoformat()


class CounterRepository:
    def __init__(self, db: Session, settings: Settings | None = None):
        self.db = db
        self.settings = settings or get_settings()

    def get_count(
        self,
        counter: CounterKind | str,
        scope: CounterScope | str,
        scope_key: str,
        day: date | None = None,
    ) -> int:
        """Get the current count for a counter, scope, and key on a specific UTC day."""
        target_day = day or datetime.now(UTC).date()
        c_val = counter.value if isinstance(counter, CounterKind) else str(counter)
        s_val = scope.value if isinstance(scope, CounterScope) else str(scope)

        stmt = select(ScanCounter.count).where(
            and_(
                ScanCounter.counter == c_val,
                ScanCounter.scope == s_val,
                ScanCounter.scope_key == scope_key,
                ScanCounter.day == target_day,
            )
        )
        result = self.db.scalars(stmt).first()
        return result or 0

    def increment(
        self,
        counter: CounterKind | str,
        scope: CounterScope | str,
        scope_key: str,
        day: date | None = None,
    ) -> int:
        """Increment count by 1 for (counter, scope, scope_key, day) atomically."""
        target_day = day or datetime.now(UTC).date()
        c_val = counter.value if isinstance(counter, CounterKind) else str(counter)
        s_val = scope.value if isinstance(scope, CounterScope) else str(scope)

        # Check if row exists (cross-dialect compatible for SQLite in tests and MySQL in prod)
        stmt = select(ScanCounter).where(
            and_(
                ScanCounter.counter == c_val,
                ScanCounter.scope == s_val,
                ScanCounter.scope_key == scope_key,
                ScanCounter.day == target_day,
            )
        )
        row = self.db.scalars(stmt).first()
        if row:
            row.count += 1
            self.db.flush()
            return row.count
        else:
            new_row = ScanCounter(
                counter=c_val,
                scope=s_val,
                scope_key=scope_key,
                day=target_day,
                count=1,
            )
            self.db.add(new_row)
            self.db.flush()
            return 1

    def check_scan_caps(self, device_id: str, ip_hash: str) -> None:
        """Verify device and IP have not exceeded daily scan limit (API §4.1, TRD §9)."""
        today = datetime.now(UTC).date()
        dev_count = self.get_count(CounterKind.SCAN, CounterScope.DEVICE, device_id, today)
        if dev_count >= self.settings.DAILY_SCANS_PER_DEVICE:
            raise DailyLimitReachedException(
                scope="scan",
                resets_at=get_next_utc_midnight_iso(),
                message="Daily scan limit reached for this device.",
            )

        ip_count = self.get_count(CounterKind.SCAN, CounterScope.IP, ip_hash, today)
        if ip_count >= self.settings.DAILY_SCANS_PER_IP:
            raise DailyLimitReachedException(
                scope="scan",
                resets_at=get_next_utc_midnight_iso(),
                message="Daily scan limit reached for your network IP address.",
            )

    def check_review_caps(self, device_id: str, ip_hash: str) -> None:
        """Verify device and IP have not exceeded daily review limit (API §4.6, v2.1 addition)."""
        today = datetime.now(UTC).date()
        dev_count = self.get_count(CounterKind.REVIEW, CounterScope.DEVICE, device_id, today)
        if dev_count >= self.settings.DAILY_REVIEWS_PER_DEVICE:
            raise DailyLimitReachedException(
                scope="review",
                resets_at=get_next_utc_midnight_iso(),
                message="Daily review limit reached for this device.",
            )

        ip_count = self.get_count(CounterKind.REVIEW, CounterScope.IP, ip_hash, today)
        if ip_count >= self.settings.DAILY_REVIEWS_PER_IP:
            raise DailyLimitReachedException(
                scope="review",
                resets_at=get_next_utc_midnight_iso(),
                message="Daily review limit reached for your network IP address.",
            )

    def record_scan_consumed(self, device_id: str, ip_hash: str) -> None:
        """Record one live scan consumed for device and IP (cache hits are free)."""
        today = datetime.now(UTC).date()
        self.increment(CounterKind.SCAN, CounterScope.DEVICE, device_id, today)
        self.increment(CounterKind.SCAN, CounterScope.IP, ip_hash, today)

    def record_review_consumed(self, device_id: str, ip_hash: str) -> None:
        """Record one review consumed for device and IP (cached reviews are free)."""
        today = datetime.now(UTC).date()
        self.increment(CounterKind.REVIEW, CounterScope.DEVICE, device_id, today)
        self.increment(CounterKind.REVIEW, CounterScope.IP, ip_hash, today)

    # -------------------------------------------------------------------------
    # System State & Cooldowns (Database §8.3)
    # -------------------------------------------------------------------------
    def get_system_state(self, key: str) -> dict | None:
        stmt = select(SystemState).where(SystemState.key == key)
        row = self.db.scalars(stmt).first()
        return row.value if row else None

    def set_system_state(self, key: str, value: dict) -> None:
        stmt = select(SystemState).where(SystemState.key == key)
        row = self.db.scalars(stmt).first()
        if row:
            row.value = value
            row.updated_at = datetime.now(UTC)
        else:
            self.db.add(SystemState(key=key, value=value))
        self.db.flush()

    def get_cooldown_status(self) -> tuple[bool, str | None]:
        """Check if collector is currently in cooldown. Returns (is_cooling, cooldown_until_iso)."""
        data = self.get_system_state("collector_cooldown")
        if not data:
            return False, None
        cooldown_until_str = data.get("cooldown_until")
        if not cooldown_until_str:
            return False, None
        try:
            cooldown_until = datetime.fromisoformat(cooldown_until_str)
            if cooldown_until.tzinfo is None:
                cooldown_until = cooldown_until.replace(tzinfo=UTC)
            now = datetime.now(UTC)
            if cooldown_until > now:
                return True, cooldown_until.isoformat()
        except Exception:
            pass
        return False, None

    # -------------------------------------------------------------------------
    # Media Assets (Database §8.5)
    # -------------------------------------------------------------------------
    def get_media_asset(self, url_hash: str) -> MediaAsset | None:
        stmt = select(MediaAsset).where(MediaAsset.url_hash == url_hash)
        return self.db.scalars(stmt).first()

    def create_media_asset(
        self,
        url_hash: str,
        file_path: str,
        content_type: str,
        bytes_count: int,
        profile_id: int | None = None,
    ) -> MediaAsset:
        now = datetime.now(UTC)
        asset = self.get_media_asset(url_hash)
        if asset:
            asset.file_path = file_path
            asset.content_type = content_type
            asset.bytes = bytes_count
            if profile_id is not None:
                asset.profile_id = profile_id
            asset.last_accessed_at = now
        else:
            asset = MediaAsset(
                url_hash=url_hash,
                file_path=file_path,
                content_type=content_type,
                bytes=bytes_count,
                profile_id=profile_id,
                created_at=now,
                last_accessed_at=now,
            )
            self.db.add(asset)
        self.db.flush()
        return asset
