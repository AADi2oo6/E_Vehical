import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class BatterySpecBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    chemistry: str = Field(..., min_length=1, max_length=60)
    capacity_kwh: float = Field(..., gt=0)
    usable_capacity_kwh: float = Field(..., gt=0)
    max_dc_charge_kw: float = Field(..., gt=0)
    max_ac_charge_kw: float = Field(..., gt=0)
    nominal_voltage_v: float = Field(..., gt=0)
    efficiency_kwh_per_km: float = Field(..., gt=0)
    cycle_life_rating: int = Field(..., gt=0)


class BatterySpecCreate(BatterySpecBase):
    pass


class BatterySpecRead(BatterySpecBase):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    created_at: datetime
    updated_at: datetime
