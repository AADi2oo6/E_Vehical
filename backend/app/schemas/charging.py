import uuid
from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.charging_entities import ReservationStatus
from app.models.charging_station import StationStatus
from app.schemas.common import GeoPoint


def _ensure_utc(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("Timestamp must be timezone-aware (ISO 8601 with Z or offset).")
    return value.astimezone(UTC)


class ChargerCreate(BaseModel):
    charger_code: str = Field(..., min_length=1, max_length=48)
    connector_type: str = Field(..., min_length=1, max_length=40)
    max_power_kw: float = Field(..., gt=0.0, le=1000.0)
    is_available: bool = True


class ChargerRead(ChargerCreate):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    station_id: uuid.UUID
    created_at: datetime
    updated_at: datetime


class StationCreate(BaseModel):
    station_code: str = Field(..., min_length=1, max_length=48)
    name: str = Field(..., min_length=1, max_length=160)
    operator: str = Field(default="VoltRoute Internal", min_length=1, max_length=120)
    address: str = Field(..., min_length=1, max_length=255)
    location: GeoPoint
    connector_types: str = Field(default="CCS2", min_length=1, max_length=160)
    total_ports: int = Field(..., ge=1, le=200)
    available_ports: int = Field(..., ge=0, le=200)
    max_power_kw: float = Field(..., gt=0.0, le=1000.0)
    station_power_capacity_kw: float = Field(default=300.0, gt=0.0, le=50000.0)
    cost_per_kwh: float = Field(..., ge=0.0, le=20.0)
    peak_tariff_per_kwh: float | None = Field(default=None, ge=0.0, le=20.0)
    opening_hour_utc: int = Field(default=0, ge=0, le=23)
    closing_hour_utc: int = Field(default=24, ge=1, le=24)
    is_depot_private: bool = False
    status: StationStatus = StationStatus.OPERATIONAL


class StationUpdate(BaseModel):
    name: str | None = None
    available_ports: int | None = Field(default=None, ge=0)
    station_power_capacity_kw: float | None = Field(default=None, gt=0.0)
    cost_per_kwh: float | None = Field(default=None, ge=0.0)
    peak_tariff_per_kwh: float | None = Field(default=None, ge=0.0)
    status: StationStatus | None = None


class StationDetail(BaseModel):
    id: uuid.UUID
    station_code: str
    name: str
    operator: str
    address: str
    location: GeoPoint | None
    connector_types: str
    total_ports: int
    available_ports: int
    max_power_kw: float
    station_power_capacity_kw: float
    cost_per_kwh: float
    peak_tariff_per_kwh: float | None
    opening_hour_utc: int
    closing_hour_utc: int
    is_depot_private: bool
    status: StationStatus
    chargers: list[ChargerRead] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class StationListResponse(BaseModel):
    items: list[StationDetail]
    total: int


class DurationEstimateRequest(BaseModel):
    vehicle_id: uuid.UUID
    charger_id: uuid.UUID | None = None
    charger_power_kw: float | None = Field(default=None, gt=0.0, le=1000.0)
    target_soc_pct: float = Field(default=80.0, gt=0.0, le=100.0)
    charging_efficiency: float = Field(default=0.90, gt=0.5, le=1.0)


class DurationEstimateResponse(BaseModel):
    vehicle_id: uuid.UUID
    current_soc_pct: float
    target_soc_pct: float
    energy_deficit_kwh: float
    grid_energy_kwh: float
    effective_power_kw: float
    estimated_minutes: float
    piecewise_note: str


class ReservationCreate(BaseModel):
    charger_id: uuid.UUID
    vehicle_id: uuid.UUID
    start_time: datetime
    end_time: datetime
    energy_kwh: float = Field(..., gt=0.0, le=2000.0)

    @field_validator("start_time", "end_time")
    @classmethod
    def check_tz(cls, v: datetime) -> datetime:
        return _ensure_utc(v)

    @model_validator(mode="after")
    def check_window(self) -> "ReservationCreate":
        if self.end_time <= self.start_time:
            raise ValueError("end_time must be after start_time.")
        return self


class ReservationRead(BaseModel):
    id: uuid.UUID
    station_id: uuid.UUID
    charger_id: uuid.UUID
    vehicle_id: uuid.UUID
    start_time: datetime
    end_time: datetime
    energy_kwh: float
    estimated_cost: float
    status: ReservationStatus
    created_at: datetime


class ChargingSessionCreate(BaseModel):
    charger_id: uuid.UUID
    vehicle_id: uuid.UUID
    reservation_id: uuid.UUID | None = None
    started_at: datetime
    ended_at: datetime | None = None
    starting_soc_pct: float = Field(..., ge=0.0, le=100.0)
    ending_soc_pct: float | None = Field(default=None, ge=0.0, le=100.0)
    energy_delivered_kwh: float = Field(default=0.0, ge=0.0)
    cost: float = Field(default=0.0, ge=0.0)

    @field_validator("started_at", "ended_at")
    @classmethod
    def check_tz(cls, v: datetime | None) -> datetime | None:
        return None if v is None else _ensure_utc(v)


class ChargingSessionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    charger_id: uuid.UUID
    vehicle_id: uuid.UUID
    reservation_id: uuid.UUID | None
    started_at: datetime
    ended_at: datetime | None
    starting_soc_pct: float
    ending_soc_pct: float | None
    energy_delivered_kwh: float
    cost: float
    status: str


class ChargingScheduleRequest(BaseModel):
    vehicle_ids: list[uuid.UUID] | None = None
    target_soc_pct: float = Field(default=80.0, gt=0.0, le=100.0)
    horizon_minutes: int = Field(default=240, ge=30, le=1440)
    slot_minutes: int = Field(default=15, ge=5, le=60)
    charging_efficiency: float = Field(default=0.90, gt=0.5, le=1.0)
    reference_time: datetime | None = None


class ScheduledChargingSlot(BaseModel):
    vehicle_id: uuid.UUID
    vehicle_registration: str
    station_id: uuid.UUID
    station_code: str
    charger_id: uuid.UUID
    charger_code: str
    start_time: datetime
    end_time: datetime
    slots_required: int
    energy_kwh: float
    estimated_cost: float
    wait_minutes: int
    ending_soc_pct: float


class UnscheduledVehicleReason(BaseModel):
    vehicle_id: uuid.UUID
    vehicle_registration: str
    reasons: list[str]


class ChargingScheduleResponse(BaseModel):
    schedule_id: uuid.UUID
    schedule_code: str
    solver_status: str
    scheduled_count: int
    unscheduled_count: int
    total_energy_kwh: float
    total_estimated_cost: float
    total_wait_minutes: int
    runtime_ms: float
    scheduled: list[ScheduledChargingSlot]
    unscheduled: list[UnscheduledVehicleReason]
    created_at: datetime


class CoordinateJobRequest(BaseModel):
    target_soc_pct: float = Field(default=80.0, gt=0.0, le=100.0)
    battery_reserve_pct: float = Field(default=15.0, ge=0.0, le=50.0)
    horizon_minutes: int = Field(default=240, ge=60, le=1440)
    reference_time: datetime | None = None


class CoordinatedDeliveryStatus(BaseModel):
    delivery_id: uuid.UUID
    delivery_reference: str
    status: Literal["feasible", "requires_charging", "unserved"]
    vehicle_registration: str | None = None
    reason: str


class CoordinateJobResponse(BaseModel):
    coordination_id: uuid.UUID
    feasible_count: int
    requires_charging_count: int
    unserved_count: int
    items: list[CoordinatedDeliveryStatus]
    charging_schedule: ChargingScheduleResponse | None = None
