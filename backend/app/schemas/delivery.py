import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.delivery import DeliveryPriority, DeliveryStatus
from app.schemas.common import GeoPoint


class DeliveryBase(BaseModel):
    reference_code: str = Field(..., min_length=1, max_length=48)
    customer_name: str = Field(..., min_length=1, max_length=160)
    pickup_address: str = Field(..., min_length=1, max_length=255)
    dropoff_address: str = Field(..., min_length=1, max_length=255)
    weight_kg: float = Field(..., gt=0)
    volume_m3: float = Field(..., gt=0)
    window_start: datetime
    window_end: datetime
    priority: DeliveryPriority = DeliveryPriority.NORMAL
    status: DeliveryStatus = DeliveryStatus.PENDING
    notes: str | None = None
    assigned_vehicle_id: uuid.UUID | None = None


class DeliveryCreate(DeliveryBase):
    pickup_location: GeoPoint | None = None
    dropoff_location: GeoPoint | None = None


class DeliveryRead(DeliveryBase):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    created_at: datetime
    updated_at: datetime
