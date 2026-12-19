import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

ScenarioType = Literal[
    "baseline_only",
    "traffic_delay",
    "urgent_delivery",
    "charger_outage",
    "low_battery",
    "peak_charging_demand",
    "fleet_size_change",
]


class SimulationRequest(BaseModel):
    scenario_type: ScenarioType = "traffic_delay"
    scenario_name: str = Field(default="What-If Experiment", min_length=1, max_length=120)
    random_seed: int = Field(default=42, ge=0, le=1_000_000)
    horizon_minutes: int = Field(default=360, ge=60, le=1440)
    traffic_delay_multiplier: float = Field(default=1.35, ge=1.0, le=4.0)
    initial_soc_drop_pct: float = Field(default=25.0, ge=0.0, le=80.0)
    charger_capacity_override: int | None = Field(default=None, ge=1, le=50)
    fleet_size_delta: int = Field(default=0, ge=-5, le=10)
    energy_cost_per_kwh: float = Field(default=0.20, ge=0.0, le=5.0)


class SimulationKpis(BaseModel):
    completed_deliveries: int
    total_deliveries: int
    completion_rate_pct: float
    total_lateness_minutes: float
    total_distance_km: float
    total_energy_consumed_kwh: float
    total_energy_charged_kwh: float
    starting_fleet_energy_kwh: float
    ending_fleet_energy_kwh: float
    energy_balance_error_kwh: float
    total_charger_wait_minutes: float
    charger_utilization_pct: float
    estimated_operating_cost: float
    is_simulated: bool = True


class SimulationEvent(BaseModel):
    sim_minute: float
    event_type: str
    vehicle_code: str
    description: str
    is_simulated: bool = True


class VehicleAnimationFrame(BaseModel):
    sim_minute: float
    vehicle_code: str
    latitude: float
    longitude: float
    soc_pct: float
    state: Literal["idle", "driving", "charging", "queued"]
    is_simulated: bool = True


class SimulationComparisonDelta(BaseModel):
    completed_deliveries_delta: int
    lateness_minutes_delta: float
    distance_km_delta: float
    energy_consumed_kwh_delta: float
    charger_wait_minutes_delta: float
    operating_cost_delta: float


class SimulationRunResponse(BaseModel):
    run_id: uuid.UUID
    run_code: str
    scenario_type: ScenarioType
    scenario_name: str
    random_seed: int
    horizon_minutes: int
    status: str
    is_simulated: bool = True
    disclaimer: str = (
        "All vehicle positions, events, and KPIs are SIMULATED by SimPy and are NOT live telemetry."
    )
    baseline_kpis: SimulationKpis
    optimized_kpis: SimulationKpis
    comparison_delta: SimulationComparisonDelta
    events: list[SimulationEvent]
    frames: list[VehicleAnimationFrame]
    created_at: datetime


class SimulationRunListResponse(BaseModel):
    items: list[SimulationRunResponse]
    total: int
