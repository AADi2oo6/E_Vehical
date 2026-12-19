import uuid
from datetime import datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import JSON, DateTime, Enum, Float, ForeignKey, Index, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin


class OptimizationType(StrEnum):
    ALLOCATION = "allocation"
    ROUTING = "routing"
    CHARGING_SCHEDULE = "charging_schedule"
    COMBINED = "combined"


class OptimizationStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class OptimizationRun(TimestampMixin, Base):
    """Audit record for future optimization engine executions (no engine logic in Section 1)."""

    __tablename__ = "optimization_runs"
    __table_args__ = (
        Index("ix_optimization_runs_status_type", "status", "run_type"),
        Index("ix_optimization_runs_requested_by_id", "requested_by_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    run_code: Mapped[str] = mapped_column(String(48), unique=True, nullable=False, index=True)
    run_type: Mapped[OptimizationType] = mapped_column(
        Enum(OptimizationType, name="optimization_type", native_enum=False),
        nullable=False,
    )
    status: Mapped[OptimizationStatus] = mapped_column(
        Enum(OptimizationStatus, name="optimization_status", native_enum=False),
        default=OptimizationStatus.QUEUED,
        nullable=False,
    )
    solver_name: Mapped[str | None] = mapped_column(String(80), nullable=True)
    input_parameters: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    result_summary: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    objective_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    runtime_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    requested_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    requested_by: Mapped["User | None"] = relationship(  # type: ignore[name-defined]  # noqa: F821
        back_populates="optimization_runs",
    )
