import uuid
from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, Index, Integer, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin


class BatteryTelemetry(TimestampMixin, Base):
    """Time-series battery telemetry snapshot for a fleet vehicle.

    measured_soh_pct is strictly nullable and must ONLY store directly measured SoH,
    never model-estimated values.
    """

    __tablename__ = "battery_telemetry"
    __table_args__ = (
        Index("ix_battery_telemetry_vehicle_recorded", "vehicle_id", "recorded_at"),
        Index("ix_battery_telemetry_recorded_at", "recorded_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    vehicle_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("vehicles.id", ondelete="CASCADE"),
        nullable=False,
    )
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    soc_pct: Mapped[float] = mapped_column(Float, nullable=False)
    measured_soh_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    temperature_c: Mapped[float | None] = mapped_column(Float, nullable=True)
    energy_consumed_kwh: Mapped[float | None] = mapped_column(Float, nullable=True)
    distance_km: Mapped[float | None] = mapped_column(Float, nullable=True)
    payload_kg: Mapped[float | None] = mapped_column(Float, nullable=True)
    avg_speed_kmh: Mapped[float | None] = mapped_column(Float, nullable=True)
    charging_cycles: Mapped[int | None] = mapped_column(Integer, nullable=True)
    odometer_km: Mapped[float | None] = mapped_column(Float, nullable=True)
    data_source: Mapped[str] = mapped_column(String(60), default="telemetry", nullable=False)
