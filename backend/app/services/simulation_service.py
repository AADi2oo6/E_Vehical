"""SimPy Discrete-Event Digital Twin & What-If Simulator (Section 8).

Reuses the existing energy model (`haversine_km`, `DEFAULT_ROAD_TORTUOSITY`) and
piecewise charging curve (`estimate_piecewise_duration`). All outputs are explicitly
labeled `is_simulated=True` and are never presented as live telemetry.
"""

from __future__ import annotations

import random
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime

import simpy
from sqlalchemy import desc, select
from sqlalchemy.orm import Session, joinedload

from app.core.errors import AppError
from app.db.geo import parse_point
from app.models import ChargingStation, Delivery, OptimizationRun, Vehicle
from app.models.charging_station import StationStatus
from app.models.optimization_run import OptimizationStatus, OptimizationType
from app.schemas.common import GeoPoint
from app.schemas.simulation import (
    SimulationComparisonDelta,
    SimulationEvent,
    SimulationKpis,
    SimulationRequest,
    SimulationRunListResponse,
    SimulationRunResponse,
    VehicleAnimationFrame,
)
from app.services.charging_service import estimate_piecewise_duration
from app.services.energy_model import DEFAULT_ROAD_TORTUOSITY, haversine_km


@dataclass
class SimVehicleState:
    code: str
    usable_kwh: float
    soc_pct: float
    efficiency_kwh_per_km: float
    max_charge_kw: float
    location: GeoPoint
    energy_consumed: float = 0.0
    energy_charged: float = 0.0
    distance_km: float = 0.0


@dataclass
class SimDeliveryTask:
    ref: str
    pickup: GeoPoint
    dropoff: GeoPoint
    weight_kg: float
    service_min: float
    deadline_min: float
    priority: str


def _interp(p1: GeoPoint, p2: GeoPoint, frac: float) -> tuple[float, float]:
    f = min(max(frac, 0.0), 1.0)
    return (
        round(p1.latitude + (p2.latitude - p1.latitude) * f, 5),
        round(p1.longitude + (p2.longitude - p1.longitude) * f, 5),
    )


def _build_sim_inputs(
    session: Session,
    req: SimulationRequest,
    rng: random.Random,
) -> tuple[list[SimVehicleState], list[SimDeliveryTask], int, float]:
    db_vehicles = list(
        session.scalars(
            select(Vehicle).options(joinedload(Vehicle.battery_spec)).order_by(Vehicle.fleet_code)
        )
        .unique()
        .all()
    )
    db_deliveries = list(session.scalars(select(Delivery).order_by(Delivery.window_start)).all())
    db_stations = list(
        session.scalars(
            select(ChargingStation).where(ChargingStation.status == StationStatus.OPERATIONAL)
        ).all()
    )

    depot = GeoPoint(latitude=12.9716, longitude=77.5946)

    if db_vehicles:
        vehicles = [
            SimVehicleState(
                code=v.registration or v.fleet_code,
                usable_kwh=v.battery_spec.usable_capacity_kwh * (v.soh_pct / 100.0),
                soc_pct=v.current_soc_pct,
                efficiency_kwh_per_km=v.battery_spec.efficiency_kwh_per_km,
                max_charge_kw=v.battery_spec.max_dc_charge_kw,
                location=parse_point(v.last_location) or depot,
            )
            for v in db_vehicles
        ]
    else:
        vehicles = [
            SimVehicleState(
                code=f"SIM-EV-{i + 1}",
                usable_kwh=70.0,
                soc_pct=65.0 + rng.uniform(-10.0, 15.0),
                efficiency_kwh_per_km=0.28,
                max_charge_kw=100.0,
                location=depot,
            )
            for i in range(4)
        ]

    if req.scenario_type == "fleet_size_change":
        if req.fleet_size_delta > 0:
            for i in range(req.fleet_size_delta):
                vehicles.append(
                    SimVehicleState(
                        code=f"SIM-ADD-{i + 1}",
                        usable_kwh=75.0,
                        soc_pct=85.0,
                        efficiency_kwh_per_km=0.28,
                        max_charge_kw=120.0,
                        location=depot,
                    )
                )
        elif req.fleet_size_delta < 0:
            keep = max(len(vehicles) + req.fleet_size_delta, 1)
            vehicles = vehicles[:keep]

    if req.scenario_type == "low_battery":
        for v in vehicles:
            v.soc_pct = max(v.soc_pct - req.initial_soc_drop_pct, 15.0)

    if db_deliveries:
        tasks = [
            SimDeliveryTask(
                ref=d.reference_code,
                pickup=parse_point(d.pickup_location) or depot,
                dropoff=parse_point(d.dropoff_location)
                or GeoPoint(latitude=12.99, longitude=77.64),
                weight_kg=d.weight_kg,
                service_min=float(d.service_time_minutes),
                deadline_min=float(req.horizon_minutes * 0.75),
                priority=d.priority.value,
            )
            for d in db_deliveries
        ]
    else:
        tasks = [
            SimDeliveryTask(
                ref=f"SIM-DEL-{i + 1}",
                pickup=depot,
                dropoff=GeoPoint(
                    latitude=12.95 + rng.uniform(0.01, 0.08),
                    longitude=77.57 + rng.uniform(0.01, 0.09),
                ),
                weight_kg=180.0 + rng.uniform(0, 300),
                service_min=15.0,
                deadline_min=90.0 + i * 35.0,
                priority="high" if i % 3 == 0 else "normal",
            )
            for i in range(6)
        ]

    if req.scenario_type == "urgent_delivery":
        tasks.insert(
            0,
            SimDeliveryTask(
                ref="SIM-URGENT-01",
                pickup=depot,
                dropoff=GeoPoint(latitude=12.995, longitude=77.650),
                weight_kg=120.0,
                service_min=10.0,
                deadline_min=55.0,
                priority="critical",
            ),
        )

    total_ports = sum(max(s.available_ports, 1) for s in db_stations) or 2
    charger_capacity = req.charger_capacity_override or total_ports
    if req.scenario_type == "charger_outage":
        charger_capacity = 1
    elif req.scenario_type == "peak_charging_demand":
        charger_capacity = max(1, charger_capacity // 2)

    speed_kmh = 30.0 / (
        req.traffic_delay_multiplier if req.scenario_type == "traffic_delay" else 1.0
    )
    return vehicles, tasks, max(charger_capacity, 1), speed_kmh


def _run_simpy_mode(
    vehicles: list[SimVehicleState],
    tasks: list[SimDeliveryTask],
    charger_capacity: int,
    speed_kmh: float,
    req: SimulationRequest,
    *,
    optimized: bool,
    record_details: bool,
) -> tuple[SimulationKpis, list[SimulationEvent], list[VehicleAnimationFrame]]:
    env = simpy.Environment()
    chargers = simpy.Resource(env, capacity=charger_capacity)

    # Fresh deep copy of vehicle states
    sim_vehicles = [
        SimVehicleState(
            code=v.code,
            usable_kwh=v.usable_kwh,
            soc_pct=v.soc_pct,
            efficiency_kwh_per_km=v.efficiency_kwh_per_km,
            max_charge_kw=v.max_charge_kw,
            location=v.location,
        )
        for v in vehicles
    ]
    starting_energy = sum(v.usable_kwh * (v.soc_pct / 100.0) for v in sim_vehicles)

    # Optimized sorts urgent tasks first and prefers highest-SoC vehicles
    ordered_tasks = (
        sorted(
            tasks,
            key=lambda t: (
                {"critical": 0, "high": 1, "normal": 2, "low": 3}.get(t.priority, 2),
                t.deadline_min,
            ),
        )
        if optimized
        else list(tasks)
    )

    events: list[SimulationEvent] = []
    frames: list[VehicleAnimationFrame] = []
    metrics = {
        "completed": 0,
        "lateness": 0.0,
        "wait": 0.0,
        "charger_busy": 0.0,
    }

    def log(v_code: str, ev_type: str, desc_txt: str) -> None:
        if record_details:
            events.append(
                SimulationEvent(
                    sim_minute=round(env.now, 2),
                    event_type=ev_type,
                    vehicle_code=v_code,
                    description=desc_txt,
                )
            )

    def vehicle_proc(v: SimVehicleState, assigned: list[SimDeliveryTask]):
        cur_loc = v.location
        for task in assigned:
            dist_km = (
                haversine_km(cur_loc, task.pickup) + haversine_km(task.pickup, task.dropoff)
            ) * DEFAULT_ROAD_TORTUOSITY
            energy_needed = dist_km * v.efficiency_kwh_per_km
            reserve_soc = 20.0 if optimized else 10.0
            avail_kwh = v.usable_kwh * ((v.soc_pct - reserve_soc) / 100.0)

            # Charge if insufficient battery margin
            if avail_kwh < energy_needed:
                target_soc = 80.0 if optimized else 95.0
                req_start = env.now
                log(v.code, "charger_queued", f"Queued for charger (SoC {v.soc_pct:.1f}%)")
                with chargers.request() as req_handle:
                    yield req_handle
                    wait_min = env.now - req_start
                    metrics["wait"] += wait_min
                    deficit_kwh, _, chg_min = estimate_piecewise_duration(
                        v.soc_pct, target_soc, v.usable_kwh, v.max_charge_kw, 0.90
                    )
                    if env.now + chg_min > req.horizon_minutes:
                        log(v.code, "horizon_reached", "Insufficient time left to charge.")
                        return
                    log(
                        v.code,
                        "charging_started",
                        f"Charging +{deficit_kwh:.1f} kWh to {target_soc:.0f}% SoC",
                    )
                    yield env.timeout(chg_min)
                    metrics["charger_busy"] += chg_min
                    v.energy_charged += deficit_kwh
                    v.soc_pct = target_soc
                    log(v.code, "charging_completed", f"Reached {v.soc_pct:.0f}% SoC")

            travel_min = (dist_km / max(speed_kmh, 5.0)) * 60.0
            if env.now + travel_min + task.service_min > req.horizon_minutes:
                log(v.code, "delivery_missed", f"Skipped {task.ref} (exceeds horizon)")
                continue

            start_t = env.now
            log(v.code, "driving_started", f"Dispatched for {task.ref} ({dist_km:.1f} km)")
            if record_details:
                for step in (0.0, 0.5, 1.0):
                    lat, lon = _interp(cur_loc, task.dropoff, step)
                    frames.append(
                        VehicleAnimationFrame(
                            sim_minute=round(start_t + travel_min * step, 2),
                            vehicle_code=v.code,
                            latitude=lat,
                            longitude=lon,
                            soc_pct=round(
                                max(v.soc_pct - (energy_needed / v.usable_kwh) * 100.0 * step, 0.0),
                                1,
                            ),
                            state="driving",
                        )
                    )
            yield env.timeout(travel_min + task.service_min)
            v.distance_km += dist_km
            v.energy_consumed += energy_needed
            v.soc_pct = max(v.soc_pct - (energy_needed / max(v.usable_kwh, 1.0)) * 100.0, 0.0)
            cur_loc = task.dropoff
            metrics["completed"] += 1
            if env.now > task.deadline_min:
                metrics["lateness"] += env.now - task.deadline_min
            log(
                v.code,
                "delivery_completed",
                f"Completed {task.ref} (SoC {v.soc_pct:.1f}%)",
            )

    # Distribute tasks across vehicles
    assignments: dict[int, list[SimDeliveryTask]] = {i: [] for i in range(len(sim_vehicles))}
    if optimized:
        est_soc = [v.soc_pct for v in sim_vehicles]
        for task in ordered_tasks:
            best_idx = max(
                range(len(sim_vehicles)), key=lambda i: (est_soc[i], -len(assignments[i]))
            )
            assignments[best_idx].append(task)
            est_soc[best_idx] -= 10.0
    else:
        for t_idx, task in enumerate(ordered_tasks):
            assignments[t_idx % len(sim_vehicles)].append(task)

    for v_idx, v in enumerate(sim_vehicles):
        env.process(vehicle_proc(v, assignments[v_idx]))

    env.run(until=req.horizon_minutes)

    consumed = sum(v.energy_consumed for v in sim_vehicles)
    charged = sum(v.energy_charged for v in sim_vehicles)
    ending_energy = sum(v.usable_kwh * (v.soc_pct / 100.0) for v in sim_vehicles)
    balance_err = abs((starting_energy - consumed + charged) - ending_energy)
    total_dist = sum(v.distance_km for v in sim_vehicles)
    util_pct = (metrics["charger_busy"] / max(charger_capacity * req.horizon_minutes, 1.0)) * 100.0
    op_cost = consumed * req.energy_cost_per_kwh + metrics["lateness"] * 0.25

    kpis = SimulationKpis(
        completed_deliveries=int(metrics["completed"]),
        total_deliveries=len(tasks),
        completion_rate_pct=round((metrics["completed"] / max(len(tasks), 1)) * 100.0, 1),
        total_lateness_minutes=round(metrics["lateness"], 1),
        total_distance_km=round(total_dist, 2),
        total_energy_consumed_kwh=round(consumed, 2),
        total_energy_charged_kwh=round(charged, 2),
        starting_fleet_energy_kwh=round(starting_energy, 2),
        ending_fleet_energy_kwh=round(ending_energy, 2),
        energy_balance_error_kwh=round(balance_err, 3),
        total_charger_wait_minutes=round(metrics["wait"], 1),
        charger_utilization_pct=round(min(util_pct, 100.0), 1),
        estimated_operating_cost=round(op_cost, 2),
    )
    events.sort(key=lambda e: e.sim_minute)
    frames.sort(key=lambda f: f.sim_minute)
    return kpis, events, frames


def run_simulation(session: Session, req: SimulationRequest) -> SimulationRunResponse:
    rng = random.Random(req.random_seed)
    vehicles, tasks, charger_cap, speed_kmh = _build_sim_inputs(session, req, rng)

    baseline_kpis, _, _ = _run_simpy_mode(
        vehicles, tasks, charger_cap, speed_kmh, req, optimized=False, record_details=False
    )
    optimized_kpis, events, frames = _run_simpy_mode(
        vehicles, tasks, charger_cap, speed_kmh, req, optimized=True, record_details=True
    )

    delta = SimulationComparisonDelta(
        completed_deliveries_delta=(
            optimized_kpis.completed_deliveries - baseline_kpis.completed_deliveries
        ),
        lateness_minutes_delta=round(
            optimized_kpis.total_lateness_minutes - baseline_kpis.total_lateness_minutes, 1
        ),
        distance_km_delta=round(
            optimized_kpis.total_distance_km - baseline_kpis.total_distance_km, 2
        ),
        energy_consumed_kwh_delta=round(
            optimized_kpis.total_energy_consumed_kwh - baseline_kpis.total_energy_consumed_kwh, 2
        ),
        charger_wait_minutes_delta=round(
            optimized_kpis.total_charger_wait_minutes - baseline_kpis.total_charger_wait_minutes, 1
        ),
        operating_cost_delta=round(
            optimized_kpis.estimated_operating_cost - baseline_kpis.estimated_operating_cost, 2
        ),
    )

    run_code = f"SIM-{uuid.uuid4().hex[:8].upper()}"
    summary = {
        "scenario_type": req.scenario_type,
        "scenario_name": req.scenario_name,
        "random_seed": req.random_seed,
        "horizon_minutes": req.horizon_minutes,
        "status": "completed",
        "baseline_kpis": baseline_kpis.model_dump(mode="json"),
        "optimized_kpis": optimized_kpis.model_dump(mode="json"),
        "comparison_delta": delta.model_dump(mode="json"),
        "events": [e.model_dump(mode="json") for e in events],
        "frames": [f.model_dump(mode="json") for f in frames],
    }

    run = OptimizationRun(
        run_code=run_code,
        run_type=OptimizationType.COMBINED,
        status=OptimizationStatus.COMPLETED,
        solver_name="simpy_digital_twin",
        input_parameters=req.model_dump(mode="json"),
        result_summary=summary,
        objective_value=optimized_kpis.estimated_operating_cost,
        started_at=datetime.now(UTC),
        completed_at=datetime.now(UTC),
    )
    session.add(run)
    session.commit()
    session.refresh(run)
    return _to_response(run)


def _to_response(run: OptimizationRun) -> SimulationRunResponse:
    s = run.result_summary or {}
    return SimulationRunResponse(
        run_id=run.id,
        run_code=run.run_code,
        scenario_type=s.get("scenario_type", "traffic_delay"),
        scenario_name=s.get("scenario_name", "What-If Experiment"),
        random_seed=s.get("random_seed", 42),
        horizon_minutes=s.get("horizon_minutes", 360),
        status=run.status.value,
        baseline_kpis=SimulationKpis(**s["baseline_kpis"]),
        optimized_kpis=SimulationKpis(**s["optimized_kpis"]),
        comparison_delta=SimulationComparisonDelta(**s["comparison_delta"]),
        events=[SimulationEvent(**e) for e in s.get("events", [])],
        frames=[VehicleAnimationFrame(**f) for f in s.get("frames", [])],
        created_at=run.created_at,
    )


def list_simulation_runs(session: Session, limit: int = 20) -> SimulationRunListResponse:
    runs = list(
        session.scalars(
            select(OptimizationRun)
            .where(OptimizationRun.solver_name == "simpy_digital_twin")
            .order_by(desc(OptimizationRun.created_at))
            .limit(limit)
        ).all()
    )
    return SimulationRunListResponse(items=[_to_response(r) for r in runs], total=len(runs))


def cancel_simulation_run(session: Session, run_id: uuid.UUID) -> SimulationRunResponse:
    run = session.get(OptimizationRun, run_id)
    if not run or run.solver_name != "simpy_digital_twin":
        raise AppError("SIMULATION_NOT_FOUND", "Simulation run not found.", 404)
    run.status = OptimizationStatus.CANCELLED
    session.commit()
    session.refresh(run)
    return _to_response(run)
