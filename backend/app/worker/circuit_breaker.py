"""Circuit breaker and cooldown management for Instagram collection (Architecture §6.1, TRD §4.3)."""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.db.models.operational import SystemState

logger = logging.getLogger("instavibe.circuit_breaker")

COOLDOWN_STATE_KEY = "collector_cooldown"


class CircuitBreaker:
    """Manages system-wide collector cooldown state in system_state table."""

    @staticmethod
    def is_cooldown_active(db: Session) -> tuple[bool, datetime | None, str | None]:
        """Check if Instagram collection is currently in cooldown.

        Returns (is_active, cooldown_until_datetime, reason).
        """
        stmt = select(SystemState).where(SystemState.key == COOLDOWN_STATE_KEY)
        row = db.scalars(stmt).first()
        if not row or not row.value:
            return False, None, None

        until_str = row.value.get("cooldown_until")
        reason = row.value.get("reason", "Rate limit cooldown")
        if not until_str:
            return False, None, None

        try:
            cooldown_until = datetime.fromisoformat(until_str.replace("Z", "+00:00"))
        except ValueError:
            return False, None, None

        now = datetime.now(UTC)
        if cooldown_until > now:
            return True, cooldown_until, reason

        return False, cooldown_until, None

    @staticmethod
    def activate_cooldown(
        db: Session, cooldown_minutes: int = 15, reason: str = "Rate limited by Instagram"
    ) -> datetime:
        """Activate the collector cooldown for cooldown_minutes.

        Writes {cooldown_until, reason} into system_state.
        """
        now = datetime.now(UTC)
        cooldown_until = now + timedelta(minutes=cooldown_minutes)

        stmt = select(SystemState).where(SystemState.key == COOLDOWN_STATE_KEY)
        row = db.scalars(stmt).first()
        payload = {
            "cooldown_until": cooldown_until.isoformat(),
            "reason": reason,
            "activated_at": now.isoformat(),
        }

        if row:
            row.value = payload
            row.updated_at = now
        else:
            row = SystemState(key=COOLDOWN_STATE_KEY, value=payload, updated_at=now)
            db.add(row)

        db.flush()
        logger.warning(
            "Circuit breaker tripped! Cooldown active until %s. Reason: %s",
            cooldown_until.isoformat(),
            reason,
        )
        return cooldown_until

    @staticmethod
    def clear_cooldown(db: Session) -> None:
        """Clear active cooldown."""
        stmt = select(SystemState).where(SystemState.key == COOLDOWN_STATE_KEY)
        row = db.scalars(stmt).first()
        if row:
            db.delete(row)
            db.flush()
            logger.info("Circuit breaker cooldown cleared.")
