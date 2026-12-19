import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.models.delivery import DeliveryPriority, DeliveryStatus
from app.models.vehicle import VehicleStatus

ApprovalStatus = Literal["pending_review", "approved", "rejected"]


class AllocationWeights(BaseModel):
    energy_weight: float = Field(default=1.0, ge=0.0, le=100.0)
    distance_weight: float = Field(default=1.0, ge=0.0, le=100.0)
    cost_weight: float = Field(default=1.0, ge=0.0, le=100.0)
    unassigned_penalty: int = Field(default=1_000_000, ge=1000, le=100_000_000)
    battery_reserve_pct: float = Field(default=15.0, ge=0.0, le=50.0)
    avg_speed_kmh: float = Field(default=30.0, ge=5.0, le=120.0)


class AllocationOptimizeRequest(BaseModel):
    delivery_ids: list[uuid.UUID] | None = Field(
        default=None,
        description="Optional subset of pending delivery IDs; defaults to all pending.",
    )
    vehicle_ids: list[uuid.UUID] | None = Field(
        default=None,
        description="Optional subset of vehicle IDs; defaults to all vehicles.",
    )
    reference_time: datetime | None = Field(
        default=None,
        description="Optional timezone-aware reference timestamp for deadline checks.",
    )
    weights: AllocationWeights = Field(default_factory=AllocationWeights)


class AssignmentDecision(BaseModel):
    delivery_id: uuid.UUID
    delivery_reference: str
    vehicle_id: uuid.UUID
    vehicle_registration: str
    priority: DeliveryPriority
    package_weight_kg: float
    deadhead_km: float
    trip_km: float
    total_distance_km: float
    estimated_energy_kwh: float
    estimated_cost: float
    estimated_travel_minutes: float
    starting_soc_pct: float
    post_trip_soc_pct: float
    reserve_margin_kwh: float
    explanation: str


class UnassignedDeliveryReason(BaseModel):
    delivery_id: uuid.UUID
    delivery_reference: str
    priority: DeliveryPriority
    package_weight_kg: float
    reasons: list[str]


class ObjectiveBreakdown(BaseModel):
    total_scaled_cost: int
    energy_term: int
    distance_term: int
    cost_term: int
    unassigned_penalty_term: int
    total_energy_kwh: float
    total_distance_km: float
    total_estimated_cost: float


class AllocationRunResponse(BaseModel):
    run_id: uuid.UUID
    run_code: str
    solver_name: str
    solver_status: str
    approval_status: ApprovalStatus
    assigned_count: int
    unassigned_count: int
    runtime_ms: float
    weights: AllocationWeights
    assignments: list[AssignmentDecision]
    unassigned: list[UnassignedDeliveryReason]
    objective_breakdown: ObjectiveBreakdown
    scope_note: str
    reviewer_note: str | None = None
    reviewed_at: datetime | None = None
    created_at: datetime


class CandidatePairSummary(BaseModel):
    vehicle_id: uuid.UUID
    vehicle_registration: str
    delivery_id: uuid.UUID
    delivery_reference: str
    feasible: bool
    reasons: list[str]
    estimated_distance_km: float | None = None
    estimated_energy_kwh: float | None = None
    post_trip_soc_pct: float | None = None


class AllocationVehicleSummary(BaseModel):
    id: uuid.UUID
    registration: str
    model: str
    status: VehicleStatus
    soc_pct: float
    soh_pct: float
    payload_capacity_kg: float
    battery_capacity_kwh: float
    consumption_kwh_per_km: float


class AllocationDeliverySummary(BaseModel):
    id: uuid.UUID
    reference_code: str
    customer_name: str
    package_weight_kg: float
    priority: DeliveryPriority
    status: DeliveryStatus
    earliest_delivery: datetime
    latest_delivery: datetime


class AllocationCandidatesResponse(BaseModel):
    unassigned_deliveries: list[AllocationDeliverySummary]
    vehicles: list[AllocationVehicleSummary]
    feasible_pair_count: int
    infeasible_pair_count: int
    pair_checks: list[CandidatePairSummary]


class AllocationReviewRequest(BaseModel):
    reviewer_note: str | None = Field(default=None, max_length=500)


class AllocationRunListResponse(BaseModel):
    items: list[AllocationRunResponse]
    total: int
