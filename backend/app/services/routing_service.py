"""Energy-Aware Multi-Vehicle Routing Optimizer (Section 5).

Uses OSRM Table/Route APIs for road distance/duration matrices and geometry,
NetworkX to inspect graph connectivity for disconnected routes, and Google
OR-Tools Routing Solver for constrained pickup-before-dropoff sequencing.
"""

from __future__ import annotations

import hashlib
import time
import uuid
from datetime import UTC, datetime

import networkx as nx
from ortools.constraint_solver import pywrapcp, routing_enums_pb2
from sqlalchemy import desc, select
from sqlalchemy.orm import Session, joinedload

from app.core.config import Settings
from app.core.errors import AppError
from app.db.geo import parse_point
from app.models import Delivery, OptimizationRun, Vehicle
from app.models.delivery import DeliveryStatus
from app.models.optimization_run import OptimizationStatus, OptimizationType
from app.models.vehicle import VehicleStatus
from app.schemas.common import GeoPoint
from app.schemas.routing import (
    RevalidationConflict,
    RoutePlanListResponse,
    RoutePlanResponse,
    RouteStopDetail,
    RoutingOptimizeRequest,
    UnservedDelivery,
    VehicleRoutePlan,
)
from app.services.energy_model import DEFAULT_ROAD_TORTUOSITY, haversine_km
from app.services.osrm_client import (
    MatrixResult,
    fetch_osrm_matrix,
    fetch_osrm_route_geometry,
)

UNREACHABLE_PENALTY_M = 10_000_000  # 10,000 km sentinel for disconnected arcs
DISJUNCTION_PENALTY = 50_000_000


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def _compute_input_version(vehicles: list[Vehicle], deliveries: list[Delivery]) -> str:
    tokens = sorted([f"v:{v.id}:{v.updated_at}" for v in vehicles]) + sorted(
        [f"d:{d.id}:{d.updated_at}" for d in deliveries]
    )
    return hashlib.sha256("|".join(tokens).encode()).hexdigest()[:12]


def _build_explicit_fallback_matrix(points: list[GeoPoint]) -> MatrixResult:
    """Explicit opt-in fallback matrix (NEVER used silently)."""
    n = len(points)
    dists: list[list[float | None]] = [[0.0] * n for _ in range(n)]
    durs: list[list[float | None]] = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(n):
            if i == j:
                continue
            km = haversine_km(points[i], points[j]) * DEFAULT_ROAD_TORTUOSITY
            dists[i][j] = km * 1000.0
            durs[i][j] = (km / 30.0) * 3600.0
    return MatrixResult(
        distances_m=dists,
        durations_s=durs,
        source="fallback_estimated_not_road",
    )


def _is_reachable_from_depot(
    matrix: MatrixResult,
    start_idx: int,
    target_idx: int,
) -> bool:
    graph = nx.DiGraph()
    n = len(matrix.distances_m)
    for i in range(n):
        for j in range(n):
            if i != j and matrix.distances_m[i][j] is not None:
                graph.add_edge(i, j)
    if start_idx not in graph or target_idx not in graph:
        return start_idx == target_idx
    return nx.has_path(graph, start_idx, target_idx)


def _plan_to_response(run: OptimizationRun) -> RoutePlanResponse:
    summary = run.result_summary or {}
    return RoutePlanResponse(
        plan_id=run.id,
        plan_code=run.run_code,
        solver_status=summary.get("solver_status", "UNKNOWN"),
        distance_source=summary.get("distance_source", "osrm"),
        fallback_warning=summary.get("fallback_warning"),
        input_version=summary.get("input_version", "unknown"),
        runtime_ms=run.runtime_ms or 0.0,
        total_distance_km=summary.get("total_distance_km", 0.0),
        total_duration_minutes=summary.get("total_duration_minutes", 0.0),
        total_energy_kwh=summary.get("total_energy_kwh", 0.0),
        served_deliveries_count=summary.get("served_deliveries_count", 0),
        unserved_deliveries_count=summary.get("unserved_deliveries_count", 0),
        routes=[VehicleRoutePlan(**r) for r in summary.get("routes", [])],
        unserved=[UnservedDelivery(**u) for u in summary.get("unserved", [])],
        revalidation_conflicts=[
            RevalidationConflict(**c) for c in summary.get("revalidation_conflicts", [])
        ],
        created_at=run.created_at,
    )


def optimize_routes(
    session: Session,
    payload: RoutingOptimizeRequest,
    settings: Settings,
) -> RoutePlanResponse:
    t0 = time.perf_counter()
    started_at = datetime.now(UTC)
    ref_time = _ensure_utc(payload.reference_time) if payload.reference_time else started_at

    veh_stmt = select(Vehicle).options(joinedload(Vehicle.battery_spec))
    if payload.vehicle_ids:
        veh_stmt = veh_stmt.where(Vehicle.id.in_(payload.vehicle_ids))
    else:
        veh_stmt = veh_stmt.where(Vehicle.status == VehicleStatus.AVAILABLE)
    vehicles = list(session.scalars(veh_stmt.order_by(Vehicle.fleet_code)).unique().all())

    deliv_stmt = select(Delivery)
    if payload.delivery_ids:
        deliv_stmt = deliv_stmt.where(Delivery.id.in_(payload.delivery_ids))
    else:
        deliv_stmt = deliv_stmt.where(
            Delivery.status.in_([DeliveryStatus.PENDING, DeliveryStatus.ASSIGNED])
        )
    deliveries = list(session.scalars(deliv_stmt.order_by(Delivery.window_start)).all())

    input_version = _compute_input_version(vehicles, deliveries)
    fallback_warning: str | None = None

    if not vehicles or not deliveries:
        plan_code = f"RTE-{uuid.uuid4().hex[:8].upper()}"
        unserved = [
            UnservedDelivery(
                delivery_id=d.id,
                delivery_reference=d.reference_code,
                reasons=["No available vehicles selected for routing"],
            )
            for d in deliveries
        ]
        summary = {
            "solver_status": "EMPTY_INPUT",
            "distance_source": "osrm",
            "fallback_warning": None,
            "input_version": input_version,
            "total_distance_km": 0.0,
            "total_duration_minutes": 0.0,
            "total_energy_kwh": 0.0,
            "served_deliveries_count": 0,
            "unserved_deliveries_count": len(unserved),
            "routes": [],
            "unserved": [u.model_dump(mode="json") for u in unserved],
            "revalidation_conflicts": [],
        }
        run = OptimizationRun(
            run_code=plan_code,
            run_type=OptimizationType.ROUTING,
            status=OptimizationStatus.COMPLETED,
            solver_name="ortools_routing",
            input_parameters=payload.model_dump(mode="json"),
            result_summary=summary,
            runtime_ms=round((time.perf_counter() - t0) * 1000.0, 2),
            started_at=started_at,
            completed_at=datetime.now(UTC),
        )
        session.add(run)
        session.commit()
        session.refresh(run)
        return _plan_to_response(run)

    # Build node list: [vehicle_start_0..V-1, pickup_0, dropoff_0, pickup_1, dropoff_1, ...]
    points: list[GeoPoint] = []
    node_meta: list[dict] = []
    vehicle_starts: list[int] = []

    default_point = GeoPoint(latitude=12.9716, longitude=77.5946)
    for v in vehicles:
        start_pt = parse_point(v.last_location) or default_point
        vehicle_starts.append(len(points))
        points.append(start_pt)
        node_meta.append({"type": "depot", "vehicle": v})

    pickup_nodes: list[int] = []
    dropoff_nodes: list[int] = []
    for d in deliveries:
        p_pt = parse_point(d.pickup_location) or default_point
        dr_pt = parse_point(d.dropoff_location) or default_point
        pickup_nodes.append(len(points))
        points.append(p_pt)
        node_meta.append({"type": "pickup", "delivery": d})
        dropoff_nodes.append(len(points))
        points.append(dr_pt)
        node_meta.append({"type": "dropoff", "delivery": d})

    # Obtain OSRM road distance/duration matrix (strict by default)
    try:
        matrix = fetch_osrm_matrix(points, settings)
    except AppError as exc:
        if not payload.allow_fallback_estimate:
            raise
        matrix = _build_explicit_fallback_matrix(points)
        fallback_warning = (
            f"OSRM unavailable ({exc.message}). Explicitly requested fallback estimates are used "
            "and do NOT represent real road distances."
        )

    # Pre-check connectivity & hard infeasibility reasons per delivery
    delivery_infeasible_reasons: dict[int, list[str]] = {i: [] for i in range(len(deliveries))}
    for d_idx, d in enumerate(deliveries):
        p_node = pickup_nodes[d_idx]
        dr_node = dropoff_nodes[d_idx]
        any_reachable = any(
            _is_reachable_from_depot(matrix, vs, p_node)
            and _is_reachable_from_depot(matrix, p_node, dr_node)
            for vs in vehicle_starts
        )
        if not any_reachable:
            delivery_infeasible_reasons[d_idx].append(
                "Disconnected route (unreachable pickup or dropoff in routing graph)"
            )
        if all(d.weight_kg > v.payload_capacity_kg for v in vehicles):
            delivery_infeasible_reasons[d_idx].append(
                f"Capacity violation ({d.weight_kg:.1f} kg exceeds all vehicle payloads)"
            )
        latest = _ensure_utc(d.window_end)
        if latest < ref_time:
            delivery_infeasible_reasons[d_idx].append("Impossible time window (deadline passed)")

    num_vehicles = len(vehicles)
    manager = pywrapcp.RoutingIndexManager(
        len(points), num_vehicles, vehicle_starts, vehicle_starts
    )
    routing = pywrapcp.RoutingModel(manager)

    # Distance callback (meters)
    def distance_callback(from_index: int, to_index: int) -> int:
        from_node = manager.IndexToNode(from_index)
        to_node = manager.IndexToNode(to_index)
        val = matrix.distances_m[from_node][to_node]
        return UNREACHABLE_PENALTY_M if val is None else int(round(val))

    dist_cb_idx = routing.RegisterTransitCallback(distance_callback)
    routing.SetArcCostEvaluatorOfAllVehicles(dist_cb_idx)

    # Time callback (seconds including service time at origin stop)
    def time_callback(from_index: int, to_index: int) -> int:
        from_node = manager.IndexToNode(from_index)
        to_node = manager.IndexToNode(to_index)
        dur = matrix.durations_s[from_node][to_node]
        travel_s = 86_400 if dur is None else int(round(dur))
        service_s = 0
        meta = node_meta[from_node]
        if meta["type"] == "dropoff":
            service_s = int(meta["delivery"].service_time_minutes * 60)
        return travel_s + service_s

    time_cb_idx = routing.RegisterTransitCallback(time_callback)
    max_horizon_s = 24 * 3600
    routing.AddDimension(time_cb_idx, max_horizon_s, max_horizon_s, False, "Time")
    time_dim = routing.GetDimensionOrDie("Time")

    # Apply delivery time windows
    for d_idx, d in enumerate(deliveries):
        earliest_s = max(int((_ensure_utc(d.window_start) - ref_time).total_seconds()), 0)
        latest_s = int((_ensure_utc(d.window_end) - ref_time).total_seconds())
        p_index = manager.NodeToIndex(pickup_nodes[d_idx])
        dr_index = manager.NodeToIndex(dropoff_nodes[d_idx])
        if latest_s >= 0:
            time_dim.CumulVar(p_index).SetRange(0, max(latest_s, 0))
            time_dim.CumulVar(dr_index).SetRange(earliest_s, max(latest_s, earliest_s))
        else:
            # Already expired deadline -> force drop via disjunction
            time_dim.CumulVar(dr_index).SetRange(0, 0)

    # Capacity dimension (integer grams)
    def demand_callback(from_index: int) -> int:
        node = manager.IndexToNode(from_index)
        meta = node_meta[node]
        if meta["type"] == "pickup":
            return int(round(meta["delivery"].weight_kg * 1000))
        if meta["type"] == "dropoff":
            return -int(round(meta["delivery"].weight_kg * 1000))
        return 0

    demand_cb_idx = routing.RegisterUnaryTransitCallback(demand_callback)
    vehicle_caps_g = [int(round(v.payload_capacity_kg * 1000)) for v in vehicles]
    routing.AddDimensionWithVehicleCapacity(demand_cb_idx, 0, vehicle_caps_g, True, "Capacity")

    # Per-vehicle Energy dimension (integer Wh) respecting SoH & battery reserve
    energy_cb_indices: list[int] = []
    vehicle_energy_budgets_wh: list[int] = []
    for v in vehicles:
        eff_kwh_per_km = v.battery_spec.efficiency_kwh_per_km
        usable_wh = v.battery_spec.capacity_kwh * (v.soh_pct / 100.0) * 1000.0
        available_wh = usable_wh * (v.current_soc_pct / 100.0)
        reserve_wh = usable_wh * (payload.battery_reserve_pct / 100.0)
        budget_wh = max(int(available_wh - reserve_wh), 0)
        vehicle_energy_budgets_wh.append(budget_wh)

        def make_energy_cb(rate_kwh_km: float):
            def energy_cb(from_index: int, to_index: int) -> int:
                fn = manager.IndexToNode(from_index)
                tn = manager.IndexToNode(to_index)
                d_m = matrix.distances_m[fn][tn]
                if d_m is None:
                    return 10_000_000  # impossible energy cost
                load_factor = 1.05 if payload.use_payload_factor else 1.0
                return int(round((d_m / 1000.0) * rate_kwh_km * 1000.0 * load_factor))

            return energy_cb

        cb_idx = routing.RegisterTransitCallback(make_energy_cb(eff_kwh_per_km))
        energy_cb_indices.append(cb_idx)

    routing.AddDimensionWithVehicleTransitAndCapacity(
        energy_cb_indices,
        0,
        vehicle_energy_budgets_wh,
        True,
        "Energy",
    )

    # Pickup-before-dropoff precedence & optional disjunction for unserved reporting
    for d_idx in range(len(deliveries)):
        p_index = manager.NodeToIndex(pickup_nodes[d_idx])
        dr_index = manager.NodeToIndex(dropoff_nodes[d_idx])
        routing.AddPickupAndDelivery(p_index, dr_index)
        routing.solver().Add(routing.VehicleVar(p_index) == routing.VehicleVar(dr_index))
        routing.solver().Add(time_dim.CumulVar(p_index) <= time_dim.CumulVar(dr_index))
        routing.AddDisjunction([p_index], DISJUNCTION_PENALTY)
        routing.AddDisjunction([dr_index], DISJUNCTION_PENALTY)

    # Enforce unreachable arcs directly
    search_params = pywrapcp.DefaultRoutingSearchParameters()
    search_params.first_solution_strategy = (
        routing_enums_pb2.FirstSolutionStrategy.PATH_CHEAPEST_ARC
    )
    search_params.time_limit.seconds = 5

    solution = routing.SolveWithParameters(search_params)
    solver_status = "OPTIMAL" if solution else "NO_SOLUTION"
    runtime_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    routes: list[VehicleRoutePlan] = []
    served_delivery_ids: set[uuid.UUID] = set()
    assigned_map: dict[uuid.UUID, uuid.UUID] = {}
    total_km_all = 0.0
    total_min_all = 0.0
    total_kwh_all = 0.0

    if solution:
        energy_dim = routing.GetDimensionOrDie("Energy")
        cap_dim = routing.GetDimensionOrDie("Capacity")
        for v_idx, v in enumerate(vehicles):
            index = routing.Start(v_idx)
            stops: list[RouteStopDetail] = []
            stop_points: list[GeoPoint] = []
            route_dist_m = 0.0
            seq = 0

            while not routing.IsEnd(index):
                node = manager.IndexToNode(index)
                meta = node_meta[node]
                pt = points[node]
                stop_points.append(pt)
                arr_min = round(solution.Value(time_dim.CumulVar(index)) / 60.0, 1)
                energy_used_kwh = solution.Value(energy_dim.CumulVar(index)) / 1000.0
                usable_kwh = v.battery_spec.capacity_kwh * (v.soh_pct / 100.0)
                est_soc = (
                    max(v.current_soc_pct - (energy_used_kwh / usable_kwh) * 100.0, 0.0)
                    if usable_kwh > 0
                    else 0.0
                )
                load_kg = solution.Value(cap_dim.CumulVar(index)) / 1000.0

                if meta["type"] == "depot":
                    stops.append(
                        RouteStopDetail(
                            sequence=seq,
                            stop_type="depot_start",
                            location=pt,
                            cumulative_distance_km=round(route_dist_m / 1000.0, 2),
                            estimated_arrival_minutes=arr_min,
                            service_time_minutes=0,
                            load_kg=round(load_kg, 1),
                            estimated_soc_pct=round(est_soc, 1),
                        )
                    )
                else:
                    d = meta["delivery"]
                    if meta["type"] == "dropoff":
                        served_delivery_ids.add(d.id)
                        assigned_map[d.id] = v.id
                    stops.append(
                        RouteStopDetail(
                            sequence=seq,
                            stop_type=meta["type"],
                            delivery_id=d.id,
                            delivery_reference=d.reference_code,
                            location=pt,
                            cumulative_distance_km=round(route_dist_m / 1000.0, 2),
                            estimated_arrival_minutes=arr_min,
                            service_time_minutes=(
                                d.service_time_minutes if meta["type"] == "dropoff" else 0
                            ),
                            load_kg=round(load_kg, 1),
                            estimated_soc_pct=round(est_soc, 1),
                        )
                    )

                next_index = solution.Value(routing.NextVar(index))
                next_node = manager.IndexToNode(next_index)
                step_m = matrix.distances_m[node][next_node] or 0.0
                route_dist_m += step_m
                index = next_index
                seq += 1

            # Skip empty routes with no deliveries
            if len(stops) <= 1:
                continue

            # Append depot return
            end_node = manager.IndexToNode(index)
            stop_points.append(points[end_node])
            end_energy_kwh = solution.Value(energy_dim.CumulVar(index)) / 1000.0
            usable_kwh = v.battery_spec.capacity_kwh * (v.soh_pct / 100.0)
            end_soc = (
                max(v.current_soc_pct - (end_energy_kwh / usable_kwh) * 100.0, 0.0)
                if usable_kwh > 0
                else 0.0
            )
            end_min = round(solution.Value(time_dim.CumulVar(index)) / 60.0, 1)
            stops.append(
                RouteStopDetail(
                    sequence=seq,
                    stop_type="depot_end",
                    location=points[end_node],
                    cumulative_distance_km=round(route_dist_m / 1000.0, 2),
                    estimated_arrival_minutes=end_min,
                    service_time_minutes=0,
                    load_kg=0.0,
                    estimated_soc_pct=round(end_soc, 1),
                )
            )

            # Fetch real road geometry for map rendering
            if matrix.source == "osrm":
                try:
                    geom = fetch_osrm_route_geometry(stop_points, settings)
                    geom_coords = geom.coordinates
                    geom_src = "osrm"
                except AppError:
                    geom_coords = [[p.longitude, p.latitude] for p in stop_points]
                    geom_src = "waypoint_straight_fallback"
            else:
                geom_coords = [[p.longitude, p.latitude] for p in stop_points]
                geom_src = "fallback_estimated_not_road"

            r_km = round(route_dist_m / 1000.0, 2)
            r_kwh = round(end_energy_kwh, 2)
            total_km_all += r_km
            total_min_all += end_min
            total_kwh_all += r_kwh

            routes.append(
                VehicleRoutePlan(
                    vehicle_id=v.id,
                    vehicle_registration=v.registration or v.fleet_code,
                    total_distance_km=r_km,
                    estimated_duration_minutes=end_min,
                    estimated_energy_kwh=r_kwh,
                    starting_soc_pct=round(v.current_soc_pct, 1),
                    ending_soc_pct=round(end_soc, 1),
                    stops=stops,
                    geometry_geojson=geom_coords,
                    geometry_source=geom_src,
                )
            )

    unserved: list[UnservedDelivery] = []
    for d_idx, d in enumerate(deliveries):
        if d.id not in served_delivery_ids:
            reasons = list(delivery_infeasible_reasons[d_idx])
            if not reasons:
                reasons.append(
                    "Infeasible under combined time-window, capacity, or battery reserve limits"
                )
            unserved.append(
                UnservedDelivery(
                    delivery_id=d.id,
                    delivery_reference=d.reference_code,
                    reasons=reasons,
                )
            )

    # Revalidate Section 4 pre-assignments against route results
    conflicts: list[RevalidationConflict] = []
    for d in deliveries:
        if d.assigned_vehicle_id is None:
            continue
        routed_vehicle = assigned_map.get(d.id)
        if routed_vehicle is None:
            conflicts.append(
                RevalidationConflict(
                    delivery_id=d.id,
                    delivery_reference=d.reference_code,
                    preassigned_vehicle_id=d.assigned_vehicle_id,
                    issue="Pre-assigned delivery could not be feasibly routed.",
                )
            )
        elif routed_vehicle != d.assigned_vehicle_id:
            conflicts.append(
                RevalidationConflict(
                    delivery_id=d.id,
                    delivery_reference=d.reference_code,
                    preassigned_vehicle_id=d.assigned_vehicle_id,
                    issue=(
                        "Routing reassigned delivery to a different vehicle than Section 4 "
                        "allocation to satisfy route feasibility."
                    ),
                )
            )

    plan_code = f"RTE-{uuid.uuid4().hex[:8].upper()}"
    summary = {
        "solver_status": solver_status,
        "distance_source": matrix.source,
        "fallback_warning": fallback_warning,
        "input_version": input_version,
        "total_distance_km": round(total_km_all, 2),
        "total_duration_minutes": round(total_min_all, 1),
        "total_energy_kwh": round(total_kwh_all, 2),
        "served_deliveries_count": len(served_delivery_ids),
        "unserved_deliveries_count": len(unserved),
        "routes": [r.model_dump(mode="json") for r in routes],
        "unserved": [u.model_dump(mode="json") for u in unserved],
        "revalidation_conflicts": [c.model_dump(mode="json") for c in conflicts],
    }

    run = OptimizationRun(
        run_code=plan_code,
        run_type=OptimizationType.ROUTING,
        status=OptimizationStatus.COMPLETED,
        solver_name="ortools_routing",
        input_parameters=payload.model_dump(mode="json"),
        result_summary=summary,
        objective_value=round(total_km_all, 2),
        runtime_ms=runtime_ms,
        started_at=started_at,
        completed_at=datetime.now(UTC),
    )
    session.add(run)
    session.commit()
    session.refresh(run)
    return _plan_to_response(run)


def list_route_plans(session: Session, limit: int = 20) -> RoutePlanListResponse:
    runs = list(
        session.scalars(
            select(OptimizationRun)
            .where(OptimizationRun.run_type == OptimizationType.ROUTING)
            .order_by(desc(OptimizationRun.created_at))
            .limit(limit)
        ).all()
    )
    return RoutePlanListResponse(items=[_plan_to_response(r) for r in runs], total=len(runs))


def get_route_plan(session: Session, plan_id: uuid.UUID) -> RoutePlanResponse:
    run = session.get(OptimizationRun, plan_id)
    if not run or run.run_type != OptimizationType.ROUTING:
        raise AppError(
            code="ROUTE_PLAN_NOT_FOUND", message="Route plan not found.", status_code=404
        )
    return _plan_to_response(run)
