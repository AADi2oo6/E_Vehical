import uuid
from enum import StrEnum

from sqlalchemy import Enum, Float, ForeignKey, Index, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin
from app.db.types import PointGeometry


class VehicleStatus(StrEnum):
    AVAILABLE = "available"
    EN_ROUTE = "en_route"
    CHARGING = "charging"
    MAINTENANCE = "maintenance"
    OFFLINE = "offline"


class Vehicle(TimestampMixin, Base):
    """Electric fleet vehicle record with battery spec FK and PostGIS location."""

    __tablename__ = "vehicles"
    __table_args__ = (
        Index("ix_vehicles_status_soc", "status", "current_soc_pct"),
        Index("ix_vehicles_battery_spec_id", "battery_spec_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    fleet_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    registration: Mapped[str | None] = mapped_column(
        String(40), unique=True, nullable=True, index=True
    )
    vin: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    make: Mapped[str] = mapped_column(String(80), nullable=False)
    model: Mapped[str] = mapped_column(String(80), nullable=False)
    model_year: Mapped[int] = mapped_column(nullable=False)
    connector_type: Mapped[str] = mapped_column(String(40), default="CCS2", nullable=False)
    payload_capacity_kg: Mapped[float] = mapped_column(Float, nullable=False)
    cargo_volume_m3: Mapped[float] = mapped_column(Float, nullable=False)
    current_soc_pct: Mapped[float] = mapped_column(Float, default=100.0, nullable=False)
    soh_pct: Mapped[float] = mapped_column(Float, default=100.0, nullable=False)
    odometer_km: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    status: Mapped[VehicleStatus] = mapped_column(
        Enum(VehicleStatus, name="vehicle_status", native_enum=False),
        default=VehicleStatus.AVAILABLE,
        nullable=False,
    )
    depot_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    last_location: Mapped[str | None] = mapped_column(PointGeometry, nullable=True)

    battery_spec_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("battery_specs.id", ondelete="RESTRICT"),
        nullable=False,
    )
    battery_spec: Mapped["BatterySpec"] = relationship(  # type: ignore[name-defined]  # noqa: F821
        back_populates="vehicles",
    )
    deliveries: Mapped[list["Delivery"]] = relationship(  # type: ignore[name-defined]  # noqa: F821
        back_populates="assigned_vehicle",
    )
