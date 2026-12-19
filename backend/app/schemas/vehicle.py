import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.vehicle import VehicleStatus
from app.schemas.common import GeoPoint


class VehicleCreateRequest(BaseModel):
    fleet_code: str | None = Field(default=None, min_length=1, max_length=40)
    registration: str = Field(..., min_length=2, max_length=40)
    vin: str | None = Field(default=None, min_length=5, max_length=32)
    make: str = Field(default="Generic EV", min_length=1, max_length=80)
    model: str = Field(..., min_length=1, max_length=80)
    model_year: int = Field(default=2025, ge=2010, le=2035)
    battery_capacity_kwh: float = Field(..., gt=0, le=2000)
    consumption_kwh_per_km: float = Field(..., gt=0, le=10)
    soc_pct: float = Field(default=100.0, ge=0, le=100)
    soh_pct: float = Field(default=100.0, ge=0, le=100)
    payload_capacity_kg: float = Field(..., ge=0, le=100000)
    cargo_volume_m3: float = Field(default=10.0, ge=0, le=500)
    odometer_km: float = Field(default=0.0, ge=0)
    connector_type: str = Field(default="CCS2", min_length=1, max_length=40)
    depot_name: str | None = Field(default=None, max_length=120)
    status: VehicleStatus = VehicleStatus.AVAILABLE
    current_location: GeoPoint | None = None
    battery_spec_id: uuid.UUID | None = None


class VehicleUpdateRequest(BaseModel):
    registration: str | None = Field(default=None, min_length=2, max_length=40)
    make: str | None = Field(default=None, min_length=1, max_length=80)
    model: str | None = Field(default=None, min_length=1, max_length=80)
    model_year: int | None = Field(default=None, ge=2010, le=2035)
    battery_capacity_kwh: float | None = Field(default=None, gt=0, le=2000)
    consumption_kwh_per_km: float | None = Field(default=None, gt=0, le=10)
    soc_pct: float | None = Field(default=None, ge=0, le=100)
    soh_pct: float | None = Field(default=None, ge=0, le=100)
    payload_capacity_kg: float | None = Field(default=None, ge=0, le=100000)
    cargo_volume_m3: float | None = Field(default=None, ge=0, le=500)
    odometer_km: float | None = Field(default=None, ge=0)
    connector_type: str | None = Field(default=None, min_length=1, max_length=40)
    depot_name: str | None = Field(default=None, max_length=120)
    status: VehicleStatus | None = None
    current_location: GeoPoint | None = None


class VehicleDetailResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    fleet_code: str
    registration: str
    vin: str
    make: str
    model: str
    model_year: int
    battery_capacity_kwh: float
    usable_capacity_kwh: float
    consumption_kwh_per_km: float
    soc_pct: float
    soh_pct: float
    payload_capacity_kg: float
    cargo_volume_m3: float
    odometer_km: float
    connector_type: str
    depot_name: str | None
    status: VehicleStatus
    current_location: GeoPoint | None
    active_delivery_count: int
    battery_spec_id: uuid.UUID
    created_at: datetime
    updated_at: datetime


class VehicleListResponse(BaseModel):
    items: list[VehicleDetailResponse]
    total: int
    limit: int
    offset: int
