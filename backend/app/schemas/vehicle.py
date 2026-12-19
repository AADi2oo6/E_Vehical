import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.vehicle import VehicleStatus
from app.schemas.common import GeoPoint


class VehicleBase(BaseModel):
    fleet_code: str = Field(..., min_length=1, max_length=40)
    vin: str = Field(..., min_length=5, max_length=32)
    make: str = Field(..., min_length=1, max_length=80)
    model: str = Field(..., min_length=1, max_length=80)
    model_year: int = Field(..., ge=2010, le=2035)
    payload_capacity_kg: float = Field(..., gt=0)
    cargo_volume_m3: float = Field(..., gt=0)
    current_soc_pct: float = Field(default=100.0, ge=0, le=100)
    soh_pct: float = Field(default=100.0, ge=0, le=100)
    odometer_km: float = Field(default=0.0, ge=0)
    status: VehicleStatus = VehicleStatus.AVAILABLE
    depot_name: str | None = Field(default=None, max_length=120)
    battery_spec_id: uuid.UUID


class VehicleCreate(VehicleBase):
    last_location: GeoPoint | None = None


class VehicleRead(VehicleBase):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    created_at: datetime
    updated_at: datetime
