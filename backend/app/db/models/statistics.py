"""SQLAlchemy model for Statistics (Database §6)."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    BIGINT,
    BOOLEAN,
    DECIMAL,
    INT,
    VARCHAR,
    ForeignKey,
    UniqueConstraint,
)
from sqlalchemy.dialects.mysql import JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON as FallbackJSON

from backend.app.db.session import Base, BigIntPk, DateTimeType

if TYPE_CHECKING:
    from backend.app.db.models.profile import Collection

JsonType = JSON().with_variant(FallbackJSON(), "sqlite")


class Statistic(Base):
    __tablename__ = "statistics"
    __table_args__ = (UniqueConstraint("collection_id", "metric_key", name="uq_stats_col_key"),)

    id: Mapped[int] = mapped_column(BigIntPk, primary_key=True, autoincrement=True)
    collection_id: Mapped[int] = mapped_column(
        BIGINT, ForeignKey("collections.id", ondelete="CASCADE"), nullable=False, index=True
    )
    metric_key: Mapped[str] = mapped_column(VARCHAR(60), nullable=False)
    value: Mapped[Decimal | None] = mapped_column(DECIMAL(20, 6), nullable=True)
    sample_size: Mapped[int | None] = mapped_column(INT, nullable=True)
    period: Mapped[str | None] = mapped_column(VARCHAR(60), nullable=True)
    is_estimate: Mapped[bool] = mapped_column(BOOLEAN, default=False, nullable=False)
    details: Mapped[dict[str, Any] | None] = mapped_column(JsonType, nullable=True)
    calculated_at: Mapped[datetime] = mapped_column(
        DateTimeType, default=lambda: datetime.now(UTC), nullable=False
    )

    collection: Mapped[Collection] = relationship("Collection", back_populates="statistics")
