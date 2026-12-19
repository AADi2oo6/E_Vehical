import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import DateTime, Enum, Float, ForeignKey, Index, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin
from app.db.types import PointGeometry


class DeliveryStatus(StrEnum):
    PENDING = "pending"
    ASSIGNED = "assigned"
    IN_TRANSIT = "in_transit"
    DELIVERED = "delivered"
    CANCELLED = "cancelled"


class DeliveryPriority(StrEnum):
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    CRITICAL = "critical"


class Delivery(TimestampMixin, Base):
    """Customer delivery task with PostGIS pickup/dropoff locations and time windows."""

    __tablename__ = "deliveries"
    __table_args__ = (
        Index("ix_deliveries_status_priority", "status", "priority"),
        Index("ix_deliveries_window", "window_start", "window_end"),
        Index("ix_deliveries_assigned_vehicle_id", "assigned_vehicle_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    reference_code: Mapped[str] = mapped_column(String(48), unique=True, nullable=False, index=True)
    customer_name: Mapped[str] = mapped_column(String(160), nullable=False)
    pickup_address: Mapped[str] = mapped_column(String(255), nullable=False)
    dropoff_address: Mapped[str] = mapped_column(String(255), nullable=False)
    pickup_location: Mapped[str | None] = mapped_column(PointGeometry, nullable=True)
    dropoff_location: Mapped[str | None] = mapped_column(PointGeometry, nullable=True)
    weight_kg: Mapped[float] = mapped_column(Float, nullable=False)
    volume_m3: Mapped[float] = mapped_column(Float, nullable=False)
    service_time_minutes: Mapped[int] = mapped_column(default=15, nullable=False)
    window_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    window_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    priority: Mapped[DeliveryPriority] = mapped_column(
        Enum(DeliveryPriority, name="delivery_priority", native_enum=False),
        default=DeliveryPriority.NORMAL,
        nullable=False,
    )
    status: Mapped[DeliveryStatus] = mapped_column(
        Enum(DeliveryStatus, name="delivery_status", native_enum=False),
        default=DeliveryStatus.PENDING,
        nullable=False,
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    assigned_vehicle_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("vehicles.id", ondelete="SET NULL"),
        nullable=True,
    )
    assigned_vehicle: Mapped["Vehicle | None"] = relationship(  # type: ignore[name-defined]  # noqa: F821
        back_populates="deliveries",
    )
