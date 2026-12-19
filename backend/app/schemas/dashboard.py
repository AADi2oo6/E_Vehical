import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.models.delivery import DeliveryStatus
from app.models.vehicle import VehicleStatus

LOW_BATTERY_THRESHOLD_PCT = 25.0


class DashboardKpis(BaseModel):
    total_vehicles: int
    available_vehicles: int
    active_deliveries: int
    completed_deliveries: int
    total_energy_kwh: float = Field(
        ...,
        description=(
            "Sum of currently stored energy across filtered vehicles "
            "(usable_capacity_kwh * current_soc_pct / 100)."
        ),
    )
    charging_vehicles: int
    low_battery_alerts: int
    charger_utilization_pct: float = Field(
        ...,
        description=(
            "Percentage of charging station ports currently occupied across persisted stations."
        ),
    )
    low_battery_threshold_pct: float = LOW_BATTERY_THRESHOLD_PCT


class DashboardSummaryResponse(BaseModel):
    kpis: DashboardKpis
    has_data: bool
    available_depots: list[str]
    generated_at: datetime
    is_simulated: bool = False
    energy_metric_note: str = (
        "Stored fleet energy computed from persisted usable_capacity_kwh and current_soc_pct."
    )


class EnergyTrendPoint(BaseModel):
    date: str
    energy_kwh: float
    deliveries_count: int
    is_estimated: bool = True


class EnergyTrendsResponse(BaseModel):
    points: list[EnergyTrendPoint]
    total_energy_kwh: float
    has_data: bool
    generated_at: datetime
    is_simulated: bool = False
    note: str = (
        "Estimated from persisted delivery cargo weight/distance baseline per day; "
        "no live vehicle telemetry is attached."
    )


class BatteryDistributionBucket(BaseModel):
    bucket: str
    min_soc: float
    max_soc: float
    count: int


class BatteryDistributionResponse(BaseModel):
    buckets: list[BatteryDistributionBucket]
    total_vehicles: int
    average_soc_pct: float | None
    has_data: bool
    generated_at: datetime


class DeliveryStatusCount(BaseModel):
    status: DeliveryStatus
    count: int


class DeliveryStatusResponse(BaseModel):
    items: list[DeliveryStatusCount]
    total_deliveries: int
    has_data: bool
    generated_at: datetime


class VehicleActivityRow(BaseModel):
    id: uuid.UUID
    fleet_code: str
    vehicle_name: str
    battery_spec_name: str
    usable_capacity_kwh: float
    current_soc_pct: float
    soh_pct: float
    stored_energy_kwh: float
    status: VehicleStatus
    depot_name: str | None
    active_delivery_count: int
    odometer_km: float
    updated_at: datetime


class VehicleActivityResponse(BaseModel):
    items: list[VehicleActivityRow]
    total: int
    limit: int
    offset: int
    generated_at: datetime


class DashboardAlert(BaseModel):
    id: str
    severity: Literal["critical", "warning", "info"]
    category: Literal["battery", "charger", "maintenance"]
    title: str
    message: str
    resource_code: str
    created_at: datetime


class DashboardAlertsResponse(BaseModel):
    items: list[DashboardAlert]
    total: int
    generated_at: datetime


class DemoSeedResponse(BaseModel):
    status: Literal["seeded", "already_populated"]
    is_demo_data: bool = True
    message: str
    battery_specs_created: int
    vehicles_created: int
    charging_stations_created: int
    deliveries_created: int
