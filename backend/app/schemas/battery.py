import uuid
from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class BatteryTelemetryCreate(BaseModel):
    vehicle_id: uuid.UUID
    recorded_at: datetime
    soc_pct: float = Field(..., ge=0.0, le=100.0)
    measured_soh_pct: float | None = Field(
        default=None,
        ge=0.0,
        le=100.0,
        description="Only set when SoH is directly measured; never pass estimated values.",
    )
    temperature_c: float | None = Field(default=None, ge=-40.0, le=70.0)
    energy_consumed_kwh: float | None = Field(default=None, ge=0.0, le=2000.0)
    distance_km: float | None = Field(default=None, ge=0.0, le=5000.0)
    payload_kg: float | None = Field(default=None, ge=0.0, le=100000.0)
    avg_speed_kmh: float | None = Field(default=None, ge=0.0, le=200.0)
    charging_cycles: int | None = Field(default=None, ge=0)
    odometer_km: float | None = Field(default=None, ge=0.0)
    data_source: str = Field(default="telemetry", min_length=1, max_length=60)

    @field_validator("recorded_at")
    @classmethod
    def ensure_tz_aware(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("recorded_at must be timezone-aware (ISO 8601 with Z or offset).")
        return value.astimezone(UTC)


class BatteryTelemetryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    vehicle_id: uuid.UUID
    recorded_at: datetime
    soc_pct: float
    measured_soh_pct: float | None
    temperature_c: float | None
    energy_consumed_kwh: float | None
    distance_km: float | None
    payload_kg: float | None
    avg_speed_kmh: float | None
    charging_cycles: int | None
    odometer_km: float | None
    data_source: str
    created_at: datetime


class BatteryTelemetryListResponse(BaseModel):
    items: list[BatteryTelemetryRead]
    total: int
    limit: int
    offset: int


class BatteryVehicleSummary(BaseModel):
    vehicle_id: uuid.UUID
    registration: str
    model: str
    soc_pct: float
    vehicle_soh_pct: float
    measured_soh_pct: float | None
    is_soh_measured: bool
    usable_capacity_kwh: float
    available_energy_kwh: float
    estimated_range_km: float
    latest_temperature_c: float | None
    charging_cycles: int | None
    alert_level: Literal["ok", "warning", "critical"]
    charging_recommendation: str | None


class BatteryAlert(BaseModel):
    vehicle_id: uuid.UUID
    registration: str
    severity: Literal["critical", "warning"]
    title: str
    message: str


class ActiveModelInfo(BaseModel):
    model_version: str
    model_type: Literal["deterministic_baseline", "xgboost_ml"]
    labeled_sample_count: int
    min_samples_for_ml: int
    validation_mae_kwh: float | None = None
    validation_rmse_kwh: float | None = None
    test_mae_kwh: float | None = None
    test_rmse_kwh: float | None = None
    trained_at: str | None = None
    limitations: str


class BatteryOverviewResponse(BaseModel):
    total_vehicles: int
    average_soc_pct: float | None
    measured_soh_vehicle_count: int
    total_usable_energy_kwh: float
    low_range_alerts_count: int
    telemetry_record_count: int
    active_model: ActiveModelInfo
    vehicles: list[BatteryVehicleSummary]
    alerts: list[BatteryAlert]
    generated_at: datetime


class BatteryTrendPoint(BaseModel):
    date: str
    energy_consumed_kwh: float
    avg_soc_pct: float
    sample_count: int


class BatteryTrendsResponse(BaseModel):
    points: list[BatteryTrendPoint]
    has_data: bool
    generated_at: datetime


class BatteryPredictRequest(BaseModel):
    vehicle_id: uuid.UUID
    route_distance_km: float = Field(..., gt=0.0, le=2000.0)
    payload_kg: float = Field(default=0.0, ge=0.0, le=100000.0)
    temperature_c: float = Field(default=22.0, ge=-40.0, le=70.0)
    avg_speed_kmh: float = Field(default=35.0, gt=0.0, le=160.0)
    reserve_soc_pct: float = Field(default=15.0, ge=0.0, le=50.0)


class BatteryPredictResponse(BaseModel):
    vehicle_id: uuid.UUID
    registration: str
    model_version: str
    data_source: str
    confidence: Literal["high", "medium", "baseline"]
    predicted_energy_kwh: float
    estimated_range_km: float
    starting_soc_pct: float
    post_trip_soc_pct: float
    is_soh_measured: bool
    measured_soh_pct: float | None
    feasible_with_reserve: bool
    charging_recommendation: str | None
    limitations: str


class BatteryTrainResponse(BaseModel):
    status: Literal["trained", "insufficient_data"]
    message: str
    model_info: ActiveModelInfo
