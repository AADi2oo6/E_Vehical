import uuid
from enum import StrEnum

from sqlalchemy import Boolean, Enum, Float, Index, Integer, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin
from app.db.types import PointGeometry


class StationStatus(StrEnum):
    OPERATIONAL = "operational"
    DEGRADED = "degraded"
    OFFLINE = "offline"
    MAINTENANCE = "maintenance"


class ChargingStation(TimestampMixin, Base):
    """EV charging station with connector capacity, pricing, and PostGIS coordinates."""

    __tablename__ = "charging_stations"
    __table_args__ = (Index("ix_charging_stations_status_power", "status", "max_power_kw"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    station_code: Mapped[str] = mapped_column(String(48), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    operator: Mapped[str] = mapped_column(String(120), nullable=False)
    address: Mapped[str] = mapped_column(String(255), nullable=False)
    location: Mapped[str] = mapped_column(PointGeometry, nullable=False)
    connector_types: Mapped[str] = mapped_column(String(160), nullable=False)
    total_ports: Mapped[int] = mapped_column(Integer, nullable=False)
    available_ports: Mapped[int] = mapped_column(Integer, nullable=False)
    max_power_kw: Mapped[float] = mapped_column(Float, nullable=False)
    station_power_capacity_kw: Mapped[float] = mapped_column(Float, default=300.0, nullable=False)
    cost_per_kwh: Mapped[float] = mapped_column(Float, nullable=False)
    peak_tariff_per_kwh: Mapped[float | None] = mapped_column(Float, nullable=True)
    opening_hour_utc: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    closing_hour_utc: Mapped[int] = mapped_column(Integer, default=24, nullable=False)
    is_depot_private: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    status: Mapped[StationStatus] = mapped_column(
        Enum(StationStatus, name="station_status", native_enum=False),
        default=StationStatus.OPERATIONAL,
        nullable=False,
    )
