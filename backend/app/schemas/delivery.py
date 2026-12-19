import uuid
from datetime import UTC, datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.delivery import DeliveryPriority, DeliveryStatus
from app.schemas.common import GeoPoint


def _ensure_tz_aware_utc(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("Timestamp must be timezone-aware (ISO 8601 with Z or UTC offset).")
    return value.astimezone(UTC)


class DeliveryCreateRequest(BaseModel):
    reference_code: str | None = Field(default=None, min_length=1, max_length=48)
    customer_name: str = Field(default="Enterprise Customer", min_length=1, max_length=160)
    pickup_address: str = Field(default="Pickup location", min_length=1, max_length=255)
    dropoff_address: str = Field(default="Dropoff location", min_length=1, max_length=255)
    pickup_coordinates: GeoPoint
    dropoff_coordinates: GeoPoint
    package_weight_kg: float = Field(..., ge=0, le=50000)
    volume_m3: float = Field(default=1.0, ge=0, le=500)
    service_time_minutes: int = Field(default=15, ge=0, le=480)
    earliest_delivery: datetime
    latest_delivery: datetime
    priority: DeliveryPriority = DeliveryPriority.NORMAL
    status: DeliveryStatus = DeliveryStatus.PENDING
    notes: str | None = None
    assigned_vehicle_id: uuid.UUID | None = None

    @field_validator("earliest_delivery", "latest_delivery")
    @classmethod
    def validate_tz(cls, v: datetime) -> datetime:
        return _ensure_tz_aware_utc(v)

    @model_validator(mode="after")
    def validate_time_window(self) -> "DeliveryCreateRequest":
        if self.latest_delivery <= self.earliest_delivery:
            raise ValueError("latest_delivery must be after earliest_delivery.")
        return self


class DeliveryUpdateRequest(BaseModel):
    customer_name: str | None = Field(default=None, min_length=1, max_length=160)
    pickup_address: str | None = Field(default=None, min_length=1, max_length=255)
    dropoff_address: str | None = Field(default=None, min_length=1, max_length=255)
    pickup_coordinates: GeoPoint | None = None
    dropoff_coordinates: GeoPoint | None = None
    package_weight_kg: float | None = Field(default=None, ge=0, le=50000)
    volume_m3: float | None = Field(default=None, ge=0, le=500)
    service_time_minutes: int | None = Field(default=None, ge=0, le=480)
    earliest_delivery: datetime | None = None
    latest_delivery: datetime | None = None
    priority: DeliveryPriority | None = None
    status: DeliveryStatus | None = None
    notes: str | None = None
    assigned_vehicle_id: uuid.UUID | None = None

    @field_validator("earliest_delivery", "latest_delivery")
    @classmethod
    def validate_tz(cls, v: datetime | None) -> datetime | None:
        if v is None:
            return None
        return _ensure_tz_aware_utc(v)


class DeliveryDetailResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    reference_code: str
    customer_name: str
    pickup_address: str
    dropoff_address: str
    pickup_coordinates: GeoPoint | None
    dropoff_coordinates: GeoPoint | None
    package_weight_kg: float
    volume_m3: float
    service_time_minutes: int
    earliest_delivery: datetime
    latest_delivery: datetime
    priority: DeliveryPriority
    status: DeliveryStatus
    notes: str | None
    assigned_vehicle_id: uuid.UUID | None
    assigned_vehicle_code: str | None
    created_at: datetime
    updated_at: datetime


class DeliveryListResponse(BaseModel):
    items: list[DeliveryDetailResponse]
    total: int
    limit: int
    offset: int
