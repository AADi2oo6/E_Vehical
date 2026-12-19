"""Smart Vehicle Allocation engine using Google OR-Tools CP-SAT (Section 4).

Important scope note:
Routing and charging schedules are downstream feasibility dependencies (Sections 5 & 7).
This service performs constrained assignment using a baseline energy/distance model and
does not claim globally optimal joint routing/charging results.
"""

from __future__ import annotations

import time
import uuid
from datetime import UTC, datetime, timedelta

from ortools.sat.python import cp_model
from sqlalchemy import desc, select
from sqlalchemy.orm import Session, joinedload

from app.core.errors import AppError
from app.db.geo import parse_point
from app.models import Delivery, OptimizationRun, Vehicle
from app.models.delivery import DeliveryPriority, DeliveryStatus
from app.models.optimization_run import OptimizationStatus, OptimizationType
from app.models.vehicle import VehicleStatus
from app.schemas.allocation import (
    AllocationCandidatesResponse,
    AllocationDeliverySummary,
    AllocationOptimizeRequest,
    AllocationRunListResponse,
    AllocationRunResponse,
    AllocationVehicleSummary,
    AllocationWeights,
    AssignmentDecision,
    CandidatePairSummary,
    ObjectiveBreakdown,
    UnassignedDeliveryReason,
)
from app.schemas.common import GeoPoint
from app.services.energy_model import TripEstimate, estimate_candidate_trip

SCOPE_NOTE = (
    "Allocation optimizes constrained assignment using a baseline Haversine/load energy model. "
    "Routing and charging are downstream feasibility dependencies (Sections 5 and 7); "
    "revalidate results after those sections are integrated."
)

PRIORITY_MULTIPLIER: dict[DeliveryPriority, int] = {
    DeliveryPriority.LOW: 1,
    DeliveryPriority.NORMAL: 2,
    DeliveryPriority.HIGH: 4,
    DeliveryPriority.CRITICAL: 8,
}


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def _evaluate_pair(
    vehicle: Vehicle,
    delivery: Delivery,
    ref_time: datetime,
    weights: AllocationWeights,
) -> tuple[bool, list[str], TripEstimate | None]:
    reasons: list[str] = []

    if vehicle.status != VehicleStatus.AVAILABLE:
        reasons.append(f"Vehicle unavailable (status: {vehicle.status.value})")

    if delivery.weight_kg > vehicle.payload_capacity_kg:
        reasons.append(
            f"Overweight ({delivery.weight_kg:.1f} kg > "
            f"{vehicle.payload_capacity_kg:.1f} kg capacity)"
        )

    pickup = parse_point(delivery.pickup_location) or GeoPoint(latitude=0.0, longitude=0.0)
    dropoff = parse_point(delivery.dropoff_location) or GeoPoint(latitude=0.0, longitude=0.0)
    veh_loc = parse_point(vehicle.last_location)

    estimate = estimate_candidate_trip(
        vehicle_location=veh_loc,
        pickup_location=pickup,
        dropoff_location=dropoff,
        battery_capacity_kwh=vehicle.battery_spec.capacity_kwh,
        soc_pct=vehicle.current_soc_pct,
        soh_pct=vehicle.soh_pct,
        consumption_kwh_per_km=vehicle.battery_spec.efficiency_kwh_per_km,
        payload_capacity_kg=vehicle.payload_capacity_kg,
        package_weight_kg=delivery.weight_kg,
        service_time_minutes=delivery.service_time_minutes,
        reserve_soc_pct=weights.battery_reserve_pct,
        avg_speed_kmh=weights.avg_speed_kmh,
    )

    if estimate.reserve_margin_kwh < 0:
        reasons.append(
            f"Insufficient battery reserve (needs {estimate.estimated_energy_kwh:.2f} kWh + "
            f"{estimate.reserve_energy_kwh:.2f} kWh reserve, "
            f"has {estimate.available_energy_kwh:.2f} kWh)"
        )

    earliest = _ensure_utc(delivery.window_start)
    latest = _ensure_utc(delivery.window_end)
    start_departure = max(ref_time, earliest)
    estimated_finish = start_departure + timedelta(minutes=estimate.estimated_travel_minutes)
    if latest < ref_time:
        reasons.append("Delivery deadline has already passed")
    elif estimated_finish > latest:
        reasons.append(
            f"Impossible deadline (estimated {estimate.estimated_travel_minutes:.0f} min "
            f"exceeds window ending {latest.isoformat()})"
        )

    return len(reasons) == 0, reasons, estimate


def get_allocation_candidates(
    session: Session,
    weights: AllocationWeights | None = None,
    reference_time: datetime | None = None,
) -> AllocationCandidatesResponse:
    w = weights or AllocationWeights()
    ref_time = _ensure_utc(reference_time) if reference_time else datetime.now(UTC)

    deliveries = list(
        session.scalars(
            select(Delivery)
            .where(Delivery.status == DeliveryStatus.PENDING)
            .order_by(Delivery.window_start)
        ).all()
    )
    vehicles = list(
        session.scalars(
            select(Vehicle).options(joinedload(Vehicle.battery_spec)).order_by(Vehicle.fleet_code)
        )
        .unique()
        .all()
    )

    pair_checks: list[CandidatePairSummary] = []
    feasible_count = 0
    infeasible_count = 0

    for d in deliveries:
        for v in vehicles:
            feasible, reasons, est = _evaluate_pair(v, d, ref_time, w)
            if feasible:
                feasible_count += 1
            else:
                infeasible_count += 1
            pair_checks.append(
                CandidatePairSummary(
                    vehicle_id=v.id,
                    vehicle_registration=v.registration or v.fleet_code,
                    delivery_id=d.id,
                    delivery_reference=d.reference_code,
                    feasible=feasible,
                    reasons=reasons,
                    estimated_distance_km=est.total_distance_km if est else None,
                    estimated_energy_kwh=est.estimated_energy_kwh if est else None,
                    post_trip_soc_pct=est.post_trip_soc_pct if est else None,
                )
            )

    return AllocationCandidatesResponse(
        unassigned_deliveries=[
            AllocationDeliverySummary(
                id=d.id,
                reference_code=d.reference_code,
                customer_name=d.customer_name,
                package_weight_kg=d.weight_kg,
                priority=d.priority,
                status=d.status,
                earliest_delivery=_ensure_utc(d.window_start),
                latest_delivery=_ensure_utc(d.window_end),
            )
            for d in deliveries
        ],
        vehicles=[
            AllocationVehicleSummary(
                id=v.id,
                registration=v.registration or v.fleet_code,
                model=f"{v.make} {v.model}",
                status=v.status,
                soc_pct=round(v.current_soc_pct, 1),
                soh_pct=round(v.soh_pct, 1),
                payload_capacity_kg=v.payload_capacity_kg,
                battery_capacity_kwh=v.battery_spec.capacity_kwh,
                consumption_kwh_per_km=v.battery_spec.efficiency_kwh_per_km,
            )
            for v in vehicles
        ],
        feasible_pair_count=feasible_count,
        infeasible_pair_count=infeasible_count,
        pair_checks=pair_checks,
    )


def _run_to_response(run: OptimizationRun) -> AllocationRunResponse:
    summary = run.result_summary or {}
    params = run.input_parameters or {}
    weights = AllocationWeights(**params.get("weights", {}))
    assignments = [AssignmentDecision(**a) for a in summary.get("assignments", [])]
    unassigned = [UnassignedDeliveryReason(**u) for u in summary.get("unassigned", [])]
    breakdown = ObjectiveBreakdown(**summary["objective_breakdown"])
    reviewed_at_raw = summary.get("reviewed_at")
    return AllocationRunResponse(
        run_id=run.id,
        run_code=run.run_code,
        solver_name=run.solver_name or "ortools_cp_sat",
        solver_status=summary.get("solver_status", "UNKNOWN"),
        approval_status=summary.get("approval_status", "pending_review"),
        assigned_count=len(assignments),
        unassigned_count=len(unassigned),
        runtime_ms=run.runtime_ms or 0.0,
        weights=weights,
        assignments=assignments,
        unassigned=unassigned,
        objective_breakdown=breakdown,
        scope_note=summary.get("scope_note", SCOPE_NOTE),
        reviewer_note=summary.get("reviewer_note"),
        reviewed_at=datetime.fromisoformat(reviewed_at_raw) if reviewed_at_raw else None,
        created_at=run.created_at,
    )


def optimize_allocation(
    session: Session,
    payload: AllocationOptimizeRequest,
) -> AllocationRunResponse:
    t0 = time.perf_counter()
    started_at = datetime.now(UTC)
    ref_time = _ensure_utc(payload.reference_time) if payload.reference_time else started_at
    w = payload.weights

    deliv_stmt = select(Delivery).where(Delivery.status == DeliveryStatus.PENDING)
    if payload.delivery_ids:
        deliv_stmt = deliv_stmt.where(Delivery.id.in_(payload.delivery_ids))
    deliveries = list(session.scalars(deliv_stmt.order_by(Delivery.window_start)).all())

    veh_stmt = select(Vehicle).options(joinedload(Vehicle.battery_spec))
    if payload.vehicle_ids:
        veh_stmt = veh_stmt.where(Vehicle.id.in_(payload.vehicle_ids))
    vehicles = list(session.scalars(veh_stmt.order_by(Vehicle.fleet_code)).unique().all())

    # Evaluate every pair and retain only feasible arcs for CP-SAT
    feasible_arcs: dict[tuple[int, int], TripEstimate] = {}
    delivery_reasons: dict[int, set[str]] = {idx: set() for idx in range(len(deliveries))}

    for d_idx, d in enumerate(deliveries):
        for v_idx, v in enumerate(vehicles):
            feasible, reasons, est = _evaluate_pair(v, d, ref_time, w)
            if feasible and est is not None:
                feasible_arcs[(v_idx, d_idx)] = est
            else:
                delivery_reasons[d_idx].update(reasons)

    model = cp_model.CpModel()
    x: dict[tuple[int, int], cp_model.IntVar] = {}
    u: dict[int, cp_model.IntVar] = {}

    for v_idx, d_idx in feasible_arcs:
        x[(v_idx, d_idx)] = model.new_bool_var(f"x_{v_idx}_{d_idx}")

    for d_idx, _d in enumerate(deliveries):
        u[d_idx] = model.new_bool_var(f"u_{d_idx}")
        incoming = [x[(v_idx, d_idx)] for v_idx in range(len(vehicles)) if (v_idx, d_idx) in x]
        model.add(sum(incoming) + u[d_idx] == 1)

    # Vehicle capacity & battery energy constraints (integer-scaled)
    for v_idx, v in enumerate(vehicles):
        arcs = [
            (d_idx, feasible_arcs[(v_idx, d_idx)])
            for d_idx in range(len(deliveries))
            if (v_idx, d_idx) in x
        ]
        if not arcs:
            continue
        payload_cap_g = int(round(v.payload_capacity_kg * 1000))
        model.add(
            sum(
                int(round(deliveries[d_idx].weight_kg * 1000)) * x[(v_idx, d_idx)]
                for d_idx, _ in arcs
            )
            <= payload_cap_g
        )

        usable_wh = v.battery_spec.capacity_kwh * (v.soh_pct / 100.0) * 1000.0
        available_wh = usable_wh * (v.current_soc_pct / 100.0)
        reserve_wh = usable_wh * (w.battery_reserve_pct / 100.0)
        max_spend_wh = max(int(available_wh - reserve_wh), 0)
        model.add(
            sum(
                int(round(est.estimated_energy_kwh * 1000)) * x[(v_idx, d_idx)]
                for d_idx, est in arcs
            )
            <= max_spend_wh
        )

    # Integer-scaled objective terms
    energy_terms = []
    distance_terms = []
    cost_terms = []
    unassigned_terms = []

    for (v_idx, d_idx), est in feasible_arcs.items():
        var = x[(v_idx, d_idx)]
        energy_terms.append(int(round(est.estimated_energy_kwh * 1000 * w.energy_weight)) * var)
        distance_terms.append(int(round(est.total_distance_km * 1000 * w.distance_weight)) * var)
        cost_terms.append(int(round(est.estimated_cost * 100 * w.cost_weight)) * var)

    for d_idx, d in enumerate(deliveries):
        mult = PRIORITY_MULTIPLIER.get(d.priority, 2)
        unassigned_terms.append(int(w.unassigned_penalty * mult) * u[d_idx])

    model.minimize(
        sum(energy_terms) + sum(distance_terms) + sum(cost_terms) + sum(unassigned_terms)
    )

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = 10.0
    status = solver.solve(model)
    status_name = solver.status_name(status)
    runtime_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    assignments: list[AssignmentDecision] = []
    unassigned: list[UnassignedDeliveryReason] = []
    energy_term_val = 0
    distance_term_val = 0
    cost_term_val = 0
    unassigned_term_val = 0
    total_energy_kwh = 0.0
    total_distance_km = 0.0
    total_est_cost = 0.0

    if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        for (v_idx, d_idx), var in x.items():
            if solver.value(var) == 1:
                v = vehicles[v_idx]
                d = deliveries[d_idx]
                est = feasible_arcs[(v_idx, d_idx)]
                energy_term_val += int(round(est.estimated_energy_kwh * 1000 * w.energy_weight))
                distance_term_val += int(round(est.total_distance_km * 1000 * w.distance_weight))
                cost_term_val += int(round(est.estimated_cost * 100 * w.cost_weight))
                total_energy_kwh += est.estimated_energy_kwh
                total_distance_km += est.total_distance_km
                total_est_cost += est.estimated_cost

                assignments.append(
                    AssignmentDecision(
                        delivery_id=d.id,
                        delivery_reference=d.reference_code,
                        vehicle_id=v.id,
                        vehicle_registration=v.registration or v.fleet_code,
                        priority=d.priority,
                        package_weight_kg=d.weight_kg,
                        deadhead_km=est.deadhead_km,
                        trip_km=est.trip_km,
                        total_distance_km=est.total_distance_km,
                        estimated_energy_kwh=est.estimated_energy_kwh,
                        estimated_cost=est.estimated_cost,
                        estimated_travel_minutes=est.estimated_travel_minutes,
                        starting_soc_pct=round(v.current_soc_pct, 1),
                        post_trip_soc_pct=est.post_trip_soc_pct,
                        reserve_margin_kwh=est.reserve_margin_kwh,
                        explanation=(
                            f"Assigned {v.registration or v.fleet_code} "
                            f"({v.current_soc_pct:.0f}% SoC, {v.payload_capacity_kg:.0f} kg cap) "
                            f"for {est.total_distance_km:.2f} km "
                            f"({est.estimated_energy_kwh:.2f} kWh). Remaining reserve margin: "
                            f"{est.reserve_margin_kwh:.2f} kWh."
                        ),
                    )
                )

        for d_idx, var in u.items():
            if solver.value(var) == 1:
                d = deliveries[d_idx]
                mult = PRIORITY_MULTIPLIER.get(d.priority, 2)
                unassigned_term_val += int(w.unassigned_penalty * mult)
                reasons = sorted(delivery_reasons[d_idx])
                if not reasons:
                    reasons = ["No feasible vehicle had remaining combined capacity/energy budget."]
                unassigned.append(
                    UnassignedDeliveryReason(
                        delivery_id=d.id,
                        delivery_reference=d.reference_code,
                        priority=d.priority,
                        package_weight_kg=d.weight_kg,
                        reasons=reasons,
                    )
                )
    else:
        for _d_idx, d in enumerate(deliveries):
            unassigned.append(
                UnassignedDeliveryReason(
                    delivery_id=d.id,
                    delivery_reference=d.reference_code,
                    priority=d.priority,
                    package_weight_kg=d.weight_kg,
                    reasons=[f"Solver terminated with status: {status_name}"],
                )
            )

    breakdown = ObjectiveBreakdown(
        total_scaled_cost=energy_term_val + distance_term_val + cost_term_val + unassigned_term_val,
        energy_term=energy_term_val,
        distance_term=distance_term_val,
        cost_term=cost_term_val,
        unassigned_penalty_term=unassigned_term_val,
        total_energy_kwh=round(total_energy_kwh, 2),
        total_distance_km=round(total_distance_km, 2),
        total_estimated_cost=round(total_est_cost, 2),
    )

    run_code = f"ALLOC-{uuid.uuid4().hex[:8].upper()}"
    completed_at = datetime.now(UTC)
    run = OptimizationRun(
        run_code=run_code,
        run_type=OptimizationType.ALLOCATION,
        status=OptimizationStatus.COMPLETED,
        solver_name="ortools_cp_sat",
        input_parameters={
            "weights": w.model_dump(mode="json"),
            "delivery_ids": [str(d.id) for d in deliveries],
            "vehicle_ids": [str(v.id) for v in vehicles],
            "reference_time": ref_time.isoformat(),
        },
        result_summary={
            "solver_status": status_name,
            "approval_status": "pending_review",
            "assignments": [a.model_dump(mode="json") for a in assignments],
            "unassigned": [u_item.model_dump(mode="json") for u_item in unassigned],
            "objective_breakdown": breakdown.model_dump(mode="json"),
            "scope_note": SCOPE_NOTE,
        },
        objective_value=float(breakdown.total_scaled_cost),
        runtime_ms=runtime_ms,
        started_at=started_at,
        completed_at=completed_at,
    )
    session.add(run)
    session.commit()
    session.refresh(run)
    return _run_to_response(run)


def list_allocation_runs(session: Session, limit: int = 20) -> AllocationRunListResponse:
    runs = list(
        session.scalars(
            select(OptimizationRun)
            .where(OptimizationRun.run_type == OptimizationType.ALLOCATION)
            .order_by(desc(OptimizationRun.created_at))
            .limit(limit)
        ).all()
    )
    return AllocationRunListResponse(items=[_run_to_response(r) for r in runs], total=len(runs))


def get_allocation_run(session: Session, run_id: uuid.UUID) -> AllocationRunResponse:
    run = session.get(OptimizationRun, run_id)
    if not run or run.run_type != OptimizationType.ALLOCATION:
        raise AppError(code="RUN_NOT_FOUND", message="Allocation run not found.", status_code=404)
    return _run_to_response(run)


def approve_allocation_run(
    session: Session,
    run_id: uuid.UUID,
    reviewer_note: str | None = None,
) -> AllocationRunResponse:
    run = session.get(OptimizationRun, run_id)
    if not run or run.run_type != OptimizationType.ALLOCATION:
        raise AppError(code="RUN_NOT_FOUND", message="Allocation run not found.", status_code=404)

    summary = dict(run.result_summary or {})
    if summary.get("approval_status") != "pending_review":
        raise AppError(
            code="INVALID_APPROVAL_STATE",
            message=f"Run is already {summary.get('approval_status')}.",
            status_code=409,
        )

    for item in summary.get("assignments", []):
        delivery = session.get(Delivery, uuid.UUID(item["delivery_id"]))
        vehicle = session.get(Vehicle, uuid.UUID(item["vehicle_id"]))
        if delivery and vehicle and delivery.status == DeliveryStatus.PENDING:
            delivery.assigned_vehicle_id = vehicle.id
            delivery.status = DeliveryStatus.ASSIGNED

    summary["approval_status"] = "approved"
    summary["reviewer_note"] = reviewer_note
    summary["reviewed_at"] = datetime.now(UTC).isoformat()
    run.result_summary = summary
    session.commit()
    session.refresh(run)
    return _run_to_response(run)


def reject_allocation_run(
    session: Session,
    run_id: uuid.UUID,
    reviewer_note: str | None = None,
) -> AllocationRunResponse:
    run = session.get(OptimizationRun, run_id)
    if not run or run.run_type != OptimizationType.ALLOCATION:
        raise AppError(code="RUN_NOT_FOUND", message="Allocation run not found.", status_code=404)

    summary = dict(run.result_summary or {})
    if summary.get("approval_status") != "pending_review":
        raise AppError(
            code="INVALID_APPROVAL_STATE",
            message=f"Run is already {summary.get('approval_status')}.",
            status_code=409,
        )

    summary["approval_status"] = "rejected"
    summary["reviewer_note"] = reviewer_note
    summary["reviewed_at"] = datetime.now(UTC).isoformat()
    run.result_summary = summary
    session.commit()
    session.refresh(run)
    return _run_to_response(run)
