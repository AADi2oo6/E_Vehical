import uuid

from sqlalchemy import Float, Index, Integer, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin


class BatterySpec(TimestampMixin, Base):
    """EV battery pack specification and thermal/charging characteristics."""

    __tablename__ = "battery_specs"
    __table_args__ = (Index("ix_battery_specs_chemistry_capacity", "chemistry", "capacity_kwh"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False, index=True)
    chemistry: Mapped[str] = mapped_column(String(60), nullable=False)
    capacity_kwh: Mapped[float] = mapped_column(Float, nullable=False)
    usable_capacity_kwh: Mapped[float] = mapped_column(Float, nullable=False)
    max_dc_charge_kw: Mapped[float] = mapped_column(Float, nullable=False)
    max_ac_charge_kw: Mapped[float] = mapped_column(Float, nullable=False)
    nominal_voltage_v: Mapped[float] = mapped_column(Float, nullable=False)
    efficiency_kwh_per_km: Mapped[float] = mapped_column(Float, nullable=False)
    cycle_life_rating: Mapped[int] = mapped_column(Integer, nullable=False)

    vehicles: Mapped[list["Vehicle"]] = relationship(  # type: ignore[name-defined]  # noqa: F821
        back_populates="battery_spec",
    )
