import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import Boolean, DateTime, Enum, Float, ForeignKey, Index, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin


class ReservationStatus(StrEnum):
    SCHEDULED = "scheduled"
    ACTIVE = "active"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class Charger(TimestampMixin, Base):
    """Individual charger port belonging to a ChargingStation."""

    __tablename__ = "chargers"
    __table_args__ = (Index("ix_chargers_station_connector", "station_id", "connector_type"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    station_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("charging_stations.id", ondelete="CASCADE"),
        nullable=False,
    )
    charger_code: Mapped[str] = mapped_column(String(48), unique=True, nullable=False, index=True)
    connector_type: Mapped[str] = mapped_column(String(40), nullable=False)
    max_power_kw: Mapped[float] = mapped_column(Float, nullable=False)
    is_available: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class ChargingReservation(TimestampMixin, Base):
    """Time-window reservation on a specific charger with conflict safeguards."""

    __tablename__ = "charging_reservations"
    __table_args__ = (
        Index("ix_charging_res_charger_window", "charger_id", "start_time", "end_time"),
        Index("ix_charging_res_vehicle_status", "vehicle_id", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    station_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("charging_stations.id", ondelete="CASCADE"),
        nullable=False,
    )
    charger_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("chargers.id", ondelete="CASCADE"),
        nullable=False,
    )
    vehicle_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("vehicles.id", ondelete="CASCADE"),
        nullable=False,
    )
    schedule_run_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("optimization_runs.id", ondelete="SET NULL"),
        nullable=True,
    )
    start_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    end_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    energy_kwh: Mapped[float] = mapped_column(Float, nullable=False)
    estimated_cost: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    status: Mapped[ReservationStatus] = mapped_column(
        Enum(ReservationStatus, name="reservation_status", native_enum=False),
        default=ReservationStatus.SCHEDULED,
        nullable=False,
    )


class ChargingSession(TimestampMixin, Base):
    """Recorded charging session for a vehicle on a charger."""

    __tablename__ = "charging_sessions"
    __table_args__ = (Index("ix_charging_sessions_vehicle_started", "vehicle_id", "started_at"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    reservation_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("charging_reservations.id", ondelete="SET NULL"),
        nullable=True,
    )
    charger_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("chargers.id", ondelete="CASCADE"),
        nullable=False,
    )
    vehicle_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("vehicles.id", ondelete="CASCADE"),
        nullable=False,
    )
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    starting_soc_pct: Mapped[float] = mapped_column(Float, nullable=False)
    ending_soc_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    energy_delivered_kwh: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    cost: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="completed", nullable=False)
