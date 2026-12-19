import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.common import GeoPoint


class RoutingOptimizeRequest(BaseModel):
    vehicle_ids: list[uuid.UUID] | None = Field(
        default=None,
        description="Optional subset of vehicle IDs; defaults to all available vehicles.",
    )
    delivery_ids: list[uuid.UUID] | None = Field(
        default=None,
        description="Optional subset of delivery IDs; defaults to pending/assigned deliveries.",
    )
    reference_time: datetime | None = Field(default=None)
    battery_reserve_pct: float = Field(default=15.0, ge=0.0, le=50.0)
    use_payload_factor: bool = True
    allow_fallback_estimate: bool = Field(
        default=False,
        description=(
            "Explicit opt-in only. When false (default), OSRM failures return 503/504 "
            "instead of silently substituting straight-line estimates."
        ),
    )


class RouteStopDetail(BaseModel):
    sequence: int
    stop_type: Literal["depot_start", "pickup", "dropoff", "depot_end"]
    delivery_id: uuid.UUID | None = None
    delivery_reference: str | None = None
    location: GeoPoint
    cumulative_distance_km: float
    estimated_arrival_minutes: float
    service_time_minutes: int
    load_kg: float
    estimated_soc_pct: float


class VehicleRoutePlan(BaseModel):
    vehicle_id: uuid.UUID
    vehicle_registration: str
    total_distance_km: float
    estimated_duration_minutes: float
    estimated_energy_kwh: float
    starting_soc_pct: float
    ending_soc_pct: float
    stops: list[RouteStopDetail]
    geometry_geojson: list[list[float]]  # [[lon, lat], ...]
    geometry_source: str


class UnservedDelivery(BaseModel):
    delivery_id: uuid.UUID
    delivery_reference: str
    reasons: list[str]


class RevalidationConflict(BaseModel):
    delivery_id: uuid.UUID
    delivery_reference: str
    preassigned_vehicle_id: uuid.UUID | None
    issue: str


class RoutePlanResponse(BaseModel):
    plan_id: uuid.UUID
    plan_code: str
    solver_status: str
    distance_source: Literal["osrm", "fallback_estimated_not_road"]
    fallback_warning: str | None = None
    input_version: str
    runtime_ms: float
    total_distance_km: float
    total_duration_minutes: float
    total_energy_kwh: float
    served_deliveries_count: int
    unserved_deliveries_count: int
    routes: list[VehicleRoutePlan]
    unserved: list[UnservedDelivery]
    revalidation_conflicts: list[RevalidationConflict]
    created_at: datetime


class RoutePlanListResponse(BaseModel):
    items: list[RoutePlanResponse]
    total: int


class RoutingStatusResponse(BaseModel):
    osrm_base_url: str
    timeout_seconds: float
    cache_ttl_seconds: int
    cache_entries: int
