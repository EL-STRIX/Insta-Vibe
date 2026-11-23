"""SQLAlchemy model for ModuleResult (Database §4.4)."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    BIGINT,
    INT,
    VARCHAR,
    CheckConstraint,
    ForeignKey,
    UniqueConstraint,
)
from sqlalchemy.dialects.mysql import JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON as FallbackJSON

from backend.app.core.constants import ModuleClass, ModuleStatus
from backend.app.db.session import Base, BigIntPk, DateTimeType, TinyIntType

if TYPE_CHECKING:
    from backend.app.db.models.profile import Collection

JsonType = JSON().with_variant(FallbackJSON(), "sqlite")


class ModuleResult(Base):
    __tablename__ = "module_results"
    __table_args__ = (
        UniqueConstraint("collection_id", "module_key", name="uq_module_results_col_key"),
        CheckConstraint(
            f"module_class IN ('{ModuleClass.DIRECT}', '{ModuleClass.CONDITIONAL}', '{ModuleClass.DERIVED}', '{ModuleClass.LIMITED}', '{ModuleClass.UNSUPPORTED}')",
            name="chk_module_results_class",
        ),
        CheckConstraint(
            f"status IN ('{ModuleStatus.PENDING}', '{ModuleStatus.RUNNING}', '{ModuleStatus.COMPLETED}', '{ModuleStatus.SAMPLED}', '{ModuleStatus.PARTIAL}', '{ModuleStatus.RESTRICTED}', '{ModuleStatus.UNSUPPORTED}', '{ModuleStatus.FAILED}', '{ModuleStatus.SKIPPED}')",
            name="chk_module_results_status",
        ),
    )

    id: Mapped[int] = mapped_column(BigIntPk, primary_key=True, autoincrement=True)
    collection_id: Mapped[int] = mapped_column(
        BIGINT, ForeignKey("collections.id", ondelete="CASCADE"), nullable=False, index=True
    )
    module_key: Mapped[str] = mapped_column(VARCHAR(40), nullable=False)
    module_number: Mapped[int] = mapped_column(TinyIntType, nullable=False)
    module_class: Mapped[str] = mapped_column(VARCHAR(15), nullable=False)
    status: Mapped[str] = mapped_column(VARCHAR(15), default=ModuleStatus.PENDING, nullable=False)
    records_collected: Mapped[int] = mapped_column(INT, default=0, nullable=False)
    sampling: Mapped[dict[str, Any] | None] = mapped_column(JsonType, nullable=True)
    data: Mapped[dict[str, Any] | None] = mapped_column(JsonType, nullable=True)
    message: Mapped[str | None] = mapped_column(VARCHAR(300), nullable=True)
    error_code: Mapped[str | None] = mapped_column(VARCHAR(40), nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTimeType, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTimeType, nullable=True)

    collection: Mapped[Collection] = relationship("Collection", back_populates="module_results")
