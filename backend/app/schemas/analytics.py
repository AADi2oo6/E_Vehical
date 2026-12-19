import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class MetricDefinition(BaseModel):
    metric: str
    formula: str
    denominator: str
    unit: str


class AnalyticsKpis(BaseModel):
    total_vehicles: int
    fleet_utilization_pct: float | None
    average_battery_soc_pct: float | None
    total_stored_energy_kwh: float
    total_delivered_count: int
    total_deliveries_count: int
    delivery_punctuality_pct: float | None
    charging_sessions_count: int
    total_charging_energy_kwh: float
    charging_efficiency_assumption_pct: float = 90.0


class SavingsComparisonItem(BaseModel):
    metric: str
    unit: str
    baseline_value: float
    optimized_value: float
    absolute_diff: float
    percent_change: float | None
    note: str | None = None


class BaselineVsOptimizedSummary(BaseModel):
    source_run_id: uuid.UUID
    source_run_code: str
    scenario_type: str
    is_simulated: bool
    items: list[SavingsComparisonItem]


class ExplainabilitySummary(BaseModel):
    allocation_run_code: str | None = None
    assignment_explanations: list[dict[str, Any]] = Field(default_factory=list)
    objective_breakdown: dict[str, Any] | None = None
    routing_plan_code: str | None = None
    route_conflicts: list[dict[str, Any]] = Field(default_factory=list)
    unserved_deliveries: list[dict[str, Any]] = Field(default_factory=list)
    charging_schedule_code: str | None = None
    unscheduled_charging: list[dict[str, Any]] = Field(default_factory=list)


class EnergyBreakdownItem(BaseModel):
    category: str
    energy_kwh: float


class AnalyticsOverviewResponse(BaseModel):
    has_data: bool
    generated_at: datetime
    kpis: AnalyticsKpis
    metric_definitions: list[MetricDefinition]
    energy_breakdown: list[EnergyBreakdownItem]
    comparison: BaselineVsOptimizedSummary | None = None
    explainability: ExplainabilitySummary
    available_run_ids: list[dict[str, str]] = Field(default_factory=list)
    assumptions: list[str]
