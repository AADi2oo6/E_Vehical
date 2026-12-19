import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.charging_station import StationStatus
from app.schemas.common import GeoPoint


class ChargingStationBase(BaseModel):
    station_code: str = Field(..., min_length=1, max_length=48)
    name: str = Field(..., min_length=1, max_length=160)
    operator: str = Field(..., min_length=1, max_length=120)
    address: str = Field(..., min_length=1, max_length=255)
    connector_types: str = Field(..., min_length=1, max_length=160)
    total_ports: int = Field(..., ge=1)
    available_ports: int = Field(..., ge=0)
    max_power_kw: float = Field(..., gt=0)
    cost_per_kwh: float = Field(..., ge=0)
    is_depot_private: bool = False
    status: StationStatus = StationStatus.OPERATIONAL


class ChargingStationCreate(ChargingStationBase):
    location: GeoPoint


class ChargingStationRead(ChargingStationBase):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    created_at: datetime
    updated_at: datetime
