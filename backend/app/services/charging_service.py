"""Intelligent Charging Scheduler & Reservation Service (Section 7).

Uses piecewise CC/CV charging power estimates, OR-Tools CP-SAT discrete slot
scheduling with charger exclusivity and station power limits, and transactional
reservation conflict checks (SELECT FOR UPDATE on PostgreSQL).
"""

from __future__ import annotations

import math
import time
import uuid
from datetime import UTC, datetime, timedelta

from ortools.sat.python import cp_model
from sqlalchemy import desc, select
from sqlalchemy.orm import Session, joinedload

from app.core.errors import AppError
from app.db.geo import format_point, parse_point
from app.models import (
    Charger,
    ChargingReservation,
    ChargingSession,
    ChargingStation,
    Delivery,
    OptimizationRun,
    Vehicle,
)
from app.models.charging_entities import ReservationStatus
from app.models.charging_station import StationStatus
from app.models.delivery import DeliveryStatus
from app.models.optimization_run import OptimizationStatus, OptimizationType
from app.schemas.charging import (
    ChargerCreate,
    ChargerRead,
    ChargingScheduleRequest,
    ChargingScheduleResponse,
    ChargingSessionCreate,
    ChargingSessionRead,
    CoordinatedDeliveryStatus,
    CoordinateJobRequest,
    CoordinateJobResponse,
    DurationEstimateRequest,
    DurationEstimateResponse,
    ReservationCreate,
    ReservationRead,
    ScheduledChargingSlot,
    StationCreate,
    StationDetail,
    StationListResponse,
    StationUpdate,
    UnscheduledVehicleReason,
)
from app.schemas.common import GeoPoint
from app.services.energy_model import estimate_candidate_trip


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def _station_to_detail(session: Session, st: ChargingStation) -> StationDetail:
    chargers = list(
        session.scalars(
            select(Charger).where(Charger.station_id == st.id).order_by(Charger.charger_code)
        ).all()
    )
    return StationDetail(
        id=st.id,
        station_code=st.station_code,
        name=st.name,
        operator=st.operator,
        address=st.address,
        location=parse_point(st.location),
        connector_types=st.connector_types,
        total_ports=st.total_ports,
        available_ports=st.available_ports,
        max_power_kw=st.max_power_kw,
        station_power_capacity_kw=st.station_power_capacity_kw,
        cost_per_kwh=st.cost_per_kwh,
        peak_tariff_per_kwh=st.peak_tariff_per_kwh,
        opening_hour_utc=st.opening_hour_utc,
        closing_hour_utc=st.closing_hour_utc,
        is_depot_private=st.is_depot_private,
        status=st.status,
        chargers=[ChargerRead.model_validate(c) for c in chargers],
        created_at=st.created_at,
        updated_at=st.updated_at,
    )


def list_stations(session: Session) -> StationListResponse:
    stations = list(
        session.scalars(select(ChargingStation).order_by(ChargingStation.station_code)).all()
    )
    return StationListResponse(
        items=[_station_to_detail(session, s) for s in stations],
        total=len(stations),
    )


def create_station(session: Session, payload: StationCreate) -> StationDetail:
    station = ChargingStation(
        station_code=payload.station_code.strip().upper(),
        name=payload.name.strip(),
        operator=payload.operator.strip(),
        address=payload.address.strip(),
        location=format_point(session, payload.location) or "POINT(0 0)",
        connector_types=payload.connector_types.strip(),
        total_ports=payload.total_ports,
        available_ports=min(payload.available_ports, payload.total_ports),
        max_power_kw=payload.max_power_kw,
        station_power_capacity_kw=payload.station_power_capacity_kw,
        cost_per_kwh=payload.cost_per_kwh,
        peak_tariff_per_kwh=payload.peak_tariff_per_kwh,
        opening_hour_utc=payload.opening_hour_utc,
        closing_hour_utc=payload.closing_hour_utc,
        is_depot_private=payload.is_depot_private,
        status=payload.status,
    )
    session.add(station)
    session.commit()
    session.refresh(station)
    return _station_to_detail(session, station)


def update_station(
    session: Session, station_id: uuid.UUID, payload: StationUpdate
) -> StationDetail:
    station = session.get(ChargingStation, station_id)
    if not station:
        raise AppError("STATION_NOT_FOUND", "Charging station not found.", 404)
    for key, val in payload.model_dump(exclude_unset=True).items():
        setattr(station, key, val)
    session.commit()
    session.refresh(station)
    return _station_to_detail(session, station)


def delete_station(session: Session, station_id: uuid.UUID) -> None:
    station = session.get(ChargingStation, station_id)
    if not station:
        raise AppError("STATION_NOT_FOUND", "Charging station not found.", 404)
    session.delete(station)
    session.commit()


def add_charger(session: Session, station_id: uuid.UUID, payload: ChargerCreate) -> ChargerRead:
    station = session.get(ChargingStation, station_id)
    if not station:
        raise AppError("STATION_NOT_FOUND", "Charging station not found.", 404)
    charger = Charger(
        station_id=station_id,
        charger_code=payload.charger_code.strip().upper(),
        connector_type=payload.connector_type.strip(),
        max_power_kw=payload.max_power_kw,
        is_available=payload.is_available,
    )
    session.add(charger)
    session.commit()
    session.refresh(charger)
    return ChargerRead.model_validate(charger)


def estimate_piecewise_duration(
    current_soc_pct: float,
    target_soc_pct: float,
    usable_capacity_kwh: float,
    max_power_kw: float,
    efficiency: float = 0.90,
) -> tuple[float, float, float]:
    """Return (energy_deficit_kwh, grid_energy_kwh, duration_minutes) using CC/CV curve."""
    if target_soc_pct <= current_soc_pct:
        return 0.0, 0.0, 0.0

    deficit_kwh = usable_capacity_kwh * ((target_soc_pct - current_soc_pct) / 100.0)
    grid_kwh = deficit_kwh / max(efficiency, 0.5)

    # Piecewise power: 0-80% at 100% power, 80-100% tapered at 45% power
    cc_end = min(target_soc_pct, 80.0)
    cc_pct = max(cc_end - current_soc_pct, 0.0)
    cv_start = max(current_soc_pct, 80.0)
    cv_pct = max(target_soc_pct - cv_start, 0.0)

    cc_energy_kwh = usable_capacity_kwh * (cc_pct / 100.0) / max(efficiency, 0.5)
    cv_energy_kwh = usable_capacity_kwh * (cv_pct / 100.0) / max(efficiency, 0.5)

    cc_hours = cc_energy_kwh / max(max_power_kw, 1.0)
    cv_hours = cv_energy_kwh / max(max_power_kw * 0.45, 1.0)
    minutes = (cc_hours + cv_hours) * 60.0
    return round(deficit_kwh, 2), round(grid_kwh, 2), round(minutes, 1)


def estimate_charging_duration(
    session: Session, payload: DurationEstimateRequest
) -> DurationEstimateResponse:
    vehicle = session.scalar(
        select(Vehicle)
        .options(joinedload(Vehicle.battery_spec))
        .where(Vehicle.id == payload.vehicle_id)
    )
    if not vehicle:
        raise AppError("VEHICLE_NOT_FOUND", "Vehicle not found.", 404)

    charger_kw = payload.charger_power_kw or vehicle.battery_spec.max_dc_charge_kw
    if payload.charger_id:
        charger = session.get(Charger, payload.charger_id)
        if not charger:
            raise AppError("CHARGER_NOT_FOUND", "Charger not found.", 404)
        charger_kw = charger.max_power_kw

    effective_kw = min(charger_kw, vehicle.battery_spec.max_dc_charge_kw)
    usable_kwh = vehicle.battery_spec.usable_capacity_kwh * (vehicle.soh_pct / 100.0)
    deficit, grid, mins = estimate_piecewise_duration(
        vehicle.current_soc_pct,
        payload.target_soc_pct,
        usable_kwh,
        effective_kw,
        payload.charging_efficiency,
    )
    return DurationEstimateResponse(
        vehicle_id=vehicle.id,
        current_soc_pct=vehicle.current_soc_pct,
        target_soc_pct=payload.target_soc_pct,
        energy_deficit_kwh=deficit,
        grid_energy_kwh=grid,
        effective_power_kw=round(effective_kw, 1),
        estimated_minutes=mins,
        piecewise_note=(
            "Piecewise CC/CV curve: 100% effective power up to 80% SoC, "
            "45% tapered power from 80–100% SoC."
        ),
    )


def create_reservation(session: Session, payload: ReservationCreate) -> ReservationRead:
    """Create a charger reservation transactionally with overlap conflict detection."""
    charger = session.get(Charger, payload.charger_id)
    if not charger:
        raise AppError("CHARGER_NOT_FOUND", "Charger not found.", 404)
    station = session.get(ChargingStation, charger.station_id)
    if not station or station.status != StationStatus.OPERATIONAL:
        raise AppError("STATION_UNAVAILABLE", "Charging station is not operational.", 409)
    vehicle = session.get(Vehicle, payload.vehicle_id)
    if not vehicle:
        raise AppError("VEHICLE_NOT_FOUND", "Vehicle not found.", 404)

    if charger.connector_type.strip().lower() != vehicle.connector_type.strip().lower():
        raise AppError(
            "INCOMPATIBLE_CONNECTOR",
            f"Connector mismatch: vehicle needs {vehicle.connector_type}, "
            f"charger provides {charger.connector_type}.",
            409,
        )

    overlap_stmt = select(ChargingReservation).where(
        ChargingReservation.charger_id == charger.id,
        ChargingReservation.status.in_([ReservationStatus.SCHEDULED, ReservationStatus.ACTIVE]),
        ChargingReservation.start_time < payload.end_time,
        ChargingReservation.end_time > payload.start_time,
    )
    bind = session.get_bind()
    if bind is not None and bind.dialect.name == "postgresql":
        overlap_stmt = overlap_stmt.with_for_update()

    if session.scalar(overlap_stmt) is not None:
        raise AppError(
            "RESERVATION_TIME_CONFLICT",
            f"Charger {charger.charger_code} is already reserved during that window.",
            409,
        )

    res = ChargingReservation(
        station_id=station.id,
        charger_id=charger.id,
        vehicle_id=vehicle.id,
        start_time=payload.start_time,
        end_time=payload.end_time,
        energy_kwh=payload.energy_kwh,
        estimated_cost=round(payload.energy_kwh * station.cost_per_kwh, 2),
        status=ReservationStatus.SCHEDULED,
    )
    session.add(res)
    session.commit()
    session.refresh(res)
    return ReservationRead(
        id=res.id,
        station_id=res.station_id,
        charger_id=res.charger_id,
        vehicle_id=res.vehicle_id,
        start_time=_ensure_utc(res.start_time),
        end_time=_ensure_utc(res.end_time),
        energy_kwh=res.energy_kwh,
        estimated_cost=res.estimated_cost,
        status=res.status,
        created_at=res.created_at,
    )


def list_reservations(session: Session) -> list[ReservationRead]:
    rows = list(
        session.scalars(
            select(ChargingReservation).order_by(desc(ChargingReservation.start_time))
        ).all()
    )
    return [
        ReservationRead(
            id=r.id,
            station_id=r.station_id,
            charger_id=r.charger_id,
            vehicle_id=r.vehicle_id,
            start_time=_ensure_utc(r.start_time),
            end_time=_ensure_utc(r.end_time),
            energy_kwh=r.energy_kwh,
            estimated_cost=r.estimated_cost,
            status=r.status,
            created_at=r.created_at,
        )
        for r in rows
    ]


def cancel_reservation(session: Session, reservation_id: uuid.UUID) -> None:
    res = session.get(ChargingReservation, reservation_id)
    if not res:
        raise AppError("RESERVATION_NOT_FOUND", "Reservation not found.", 404)
    res.status = ReservationStatus.CANCELLED
    session.commit()


def create_charging_session(
    session: Session, payload: ChargingSessionCreate
) -> ChargingSessionRead:
    record = ChargingSession(**payload.model_dump(), status="completed")
    session.add(record)
    session.commit()
    session.refresh(record)
    return ChargingSessionRead.model_validate(record)


def list_charging_sessions(session: Session) -> list[ChargingSessionRead]:
    rows = list(
        session.scalars(select(ChargingSession).order_by(desc(ChargingSession.started_at))).all()
    )
    return [ChargingSessionRead.model_validate(r) for r in rows]


def schedule_charging(
    session: Session,
    payload: ChargingScheduleRequest,
) -> ChargingScheduleResponse:
    t0 = time.perf_counter()
    ref_time = _ensure_utc(payload.reference_time) if payload.reference_time else datetime.now(UTC)
    num_slots = max(payload.horizon_minutes // payload.slot_minutes, 1)

    veh_stmt = select(Vehicle).options(joinedload(Vehicle.battery_spec))
    if payload.vehicle_ids:
        veh_stmt = veh_stmt.where(Vehicle.id.in_(payload.vehicle_ids))
    vehicles = [
        v
        for v in session.scalars(veh_stmt.order_by(Vehicle.fleet_code)).unique().all()
        if v.current_soc_pct < payload.target_soc_pct
    ]

    stations = {s.id: s for s in session.scalars(select(ChargingStation)).all()}
    chargers = list(session.scalars(select(Charger).order_by(Charger.charger_code)).all())
    existing_res = list(
        session.scalars(
            select(ChargingReservation).where(
                ChargingReservation.status.in_(
                    [ReservationStatus.SCHEDULED, ReservationStatus.ACTIVE]
                )
            )
        ).all()
    )

    model = cp_model.CpModel()
    # start_vars[(v_idx, c_idx, t)] = 1 if vehicle v starts charging on charger c at slot t
    start_vars: dict[tuple[int, int, int], cp_model.IntVar] = {}
    unscheduled_vars: dict[int, cp_model.IntVar] = {}
    pair_meta: dict[tuple[int, int], tuple[int, float, float, float]] = {}
    reasons_by_veh: dict[int, set[str]] = {i: set() for i in range(len(vehicles))}

    def slot_blocked_by_reservation(charger_id: uuid.UUID, slot_start: datetime) -> bool:
        slot_end = slot_start + timedelta(minutes=payload.slot_minutes)
        return any(
            r.charger_id == charger_id
            and _ensure_utc(r.start_time) < slot_end
            and _ensure_utc(r.end_time) > slot_start
            for r in existing_res
        )

    for v_idx, v in enumerate(vehicles):
        unscheduled_vars[v_idx] = model.new_bool_var(f"unsched_{v_idx}")
        usable_kwh = v.battery_spec.usable_capacity_kwh * (v.soh_pct / 100.0)
        veh_choices = []

        for c_idx, c in enumerate(chargers):
            st = stations.get(c.station_id)
            if not st or st.status != StationStatus.OPERATIONAL or not c.is_available:
                reasons_by_veh[v_idx].add("No operational/available charging station")
                continue
            if c.connector_type.strip().lower() != v.connector_type.strip().lower():
                reasons_by_veh[v_idx].add(
                    f"Incompatible connector ({v.connector_type} vs {c.connector_type})"
                )
                continue

            eff_kw = min(c.max_power_kw, v.battery_spec.max_dc_charge_kw)
            _, grid_kwh, mins = estimate_piecewise_duration(
                v.current_soc_pct,
                payload.target_soc_pct,
                usable_kwh,
                eff_kw,
                payload.charging_efficiency,
            )
            dur_slots = max(math.ceil(mins / payload.slot_minutes), 1)
            if dur_slots > num_slots:
                reasons_by_veh[v_idx].add(
                    f"Insufficient charging time (needs {mins:.0f} min > "
                    f"{payload.horizon_minutes} min horizon)"
                )
                continue

            pair_meta[(v_idx, c_idx)] = (dur_slots, grid_kwh, eff_kw, st.cost_per_kwh)

            for t in range(num_slots - dur_slots + 1):
                st_time = ref_time + timedelta(minutes=t * payload.slot_minutes)
                # Station opening hours check
                if not (st.opening_hour_utc <= st_time.hour < st.closing_hour_utc):
                    continue
                if any(
                    slot_blocked_by_reservation(
                        c.id, ref_time + timedelta(minutes=s * payload.slot_minutes)
                    )
                    for s in range(t, t + dur_slots)
                ):
                    continue
                var = model.new_bool_var(f"x_{v_idx}_{c_idx}_{t}")
                start_vars[(v_idx, c_idx, t)] = var
                veh_choices.append(var)

        model.add(sum(veh_choices) + unscheduled_vars[v_idx] == 1)

    # Charger exclusivity per time slot
    for c_idx in range(len(chargers)):
        for t in range(num_slots):
            active = []
            for v_idx in range(len(vehicles)):
                meta = pair_meta.get((v_idx, c_idx))
                if not meta:
                    continue
                dur_slots = meta[0]
                for s in range(max(0, t - dur_slots + 1), t + 1):
                    var = start_vars.get((v_idx, c_idx, s))
                    if var is not None:
                        active.append(var)
            if active:
                model.add(sum(active) <= 1)

    # Station aggregate power capacity per time slot
    for st_id, st in stations.items():
        st_chargers = [i for i, c in enumerate(chargers) if c.station_id == st_id]
        if not st_chargers:
            continue
        cap_w = int(round(st.station_power_capacity_kw * 1000))
        for t in range(num_slots):
            draw = []
            for c_idx in st_chargers:
                for v_idx in range(len(vehicles)):
                    meta = pair_meta.get((v_idx, c_idx))
                    if not meta:
                        continue
                    dur_slots, _, eff_kw, _ = meta
                    for s in range(max(0, t - dur_slots + 1), t + 1):
                        var = start_vars.get((v_idx, c_idx, s))
                        if var is not None:
                            draw.append(int(round(eff_kw * 1000)) * var)
            if draw:
                model.add(sum(draw) <= cap_w)

    # Objective: minimize unscheduled penalty + wait time + cost
    obj = [1_000_000 * unscheduled_vars[i] for i in range(len(vehicles))]
    for (v_idx, c_idx, t), var in start_vars.items():
        _, grid_kwh, _, tariff = pair_meta[(v_idx, c_idx)]
        wait_cost = t * 100
        energy_cost = int(round(grid_kwh * tariff * 100))
        obj.append((wait_cost + energy_cost) * var)

    model.minimize(sum(obj))
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = 8.0
    status = solver.solve(model)
    status_name = solver.status_name(status)
    runtime_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    scheduled: list[ScheduledChargingSlot] = []
    unscheduled: list[UnscheduledVehicleReason] = []
    total_energy = 0.0
    total_cost = 0.0
    total_wait = 0

    if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        scheduled_v: set[int] = set()
        for (v_idx, c_idx, t), var in start_vars.items():
            if solver.value(var) == 1:
                scheduled_v.add(v_idx)
                v = vehicles[v_idx]
                c = chargers[c_idx]
                st = stations[c.station_id]
                dur_slots, grid_kwh, _, tariff = pair_meta[(v_idx, c_idx)]
                start_dt = ref_time + timedelta(minutes=t * payload.slot_minutes)
                end_dt = start_dt + timedelta(minutes=dur_slots * payload.slot_minutes)
                est_cost = round(grid_kwh * tariff, 2)
                wait_min = t * payload.slot_minutes
                total_energy += grid_kwh
                total_cost += est_cost
                total_wait += wait_min
                scheduled.append(
                    ScheduledChargingSlot(
                        vehicle_id=v.id,
                        vehicle_registration=v.registration or v.fleet_code,
                        station_id=st.id,
                        station_code=st.station_code,
                        charger_id=c.id,
                        charger_code=c.charger_code,
                        start_time=start_dt,
                        end_time=end_dt,
                        slots_required=dur_slots,
                        energy_kwh=grid_kwh,
                        estimated_cost=est_cost,
                        wait_minutes=wait_min,
                        ending_soc_pct=payload.target_soc_pct,
                    )
                )
        for v_idx, v in enumerate(vehicles):
            if v_idx not in scheduled_v:
                reasons = sorted(reasons_by_veh[v_idx]) or [
                    "No free charger slot satisfies power cap and existing reservations."
                ]
                unscheduled.append(
                    UnscheduledVehicleReason(
                        vehicle_id=v.id,
                        vehicle_registration=v.registration or v.fleet_code,
                        reasons=reasons,
                    )
                )

    run_code = f"CHG-{uuid.uuid4().hex[:8].upper()}"
    summary = {
        "solver_status": status_name,
        "scheduled": [s.model_dump(mode="json") for s in scheduled],
        "unscheduled": [u.model_dump(mode="json") for u in unscheduled],
        "total_energy_kwh": round(total_energy, 2),
        "total_estimated_cost": round(total_cost, 2),
        "total_wait_minutes": total_wait,
    }
    run = OptimizationRun(
        run_code=run_code,
        run_type=OptimizationType.CHARGING_SCHEDULE,
        status=OptimizationStatus.COMPLETED,
        solver_name="ortools_cp_sat_charging",
        input_parameters=payload.model_dump(mode="json"),
        result_summary=summary,
        runtime_ms=runtime_ms,
        started_at=ref_time,
        completed_at=datetime.now(UTC),
    )
    session.add(run)
    session.commit()
    session.refresh(run)

    return ChargingScheduleResponse(
        schedule_id=run.id,
        schedule_code=run.run_code,
        solver_status=status_name,
        scheduled_count=len(scheduled),
        unscheduled_count=len(unscheduled),
        total_energy_kwh=round(total_energy, 2),
        total_estimated_cost=round(total_cost, 2),
        total_wait_minutes=total_wait,
        runtime_ms=runtime_ms,
        scheduled=scheduled,
        unscheduled=unscheduled,
        created_at=run.created_at,
    )


def coordinate_assignment_route_charging(
    session: Session,
    payload: CoordinateJobRequest,
) -> CoordinateJobResponse:
    """Iterative coordinator checking delivery, vehicle energy, and charging feasibility."""
    ref_time = _ensure_utc(payload.reference_time) if payload.reference_time else datetime.now(UTC)
    deliveries = list(
        session.scalars(
            select(Delivery).where(
                Delivery.status.in_([DeliveryStatus.PENDING, DeliveryStatus.ASSIGNED])
            )
        ).all()
    )
    vehicles = list(
        session.scalars(select(Vehicle).options(joinedload(Vehicle.battery_spec))).unique().all()
    )

    items: list[CoordinatedDeliveryStatus] = []
    need_charge_ids: list[uuid.UUID] = []
    feasible_count = 0
    requires_charge_count = 0
    unserved_count = 0

    for d in deliveries:
        pickup = parse_point(d.pickup_location) or GeoPoint(latitude=12.97, longitude=77.59)
        dropoff = parse_point(d.dropoff_location) or GeoPoint(latitude=12.98, longitude=77.62)
        matched_v = None
        needs_charge_v = None
        for v in vehicles:
            if d.weight_kg > v.payload_capacity_kg:
                continue
            est = estimate_candidate_trip(
                vehicle_location=parse_point(v.last_location),
                pickup_location=pickup,
                dropoff_location=dropoff,
                battery_capacity_kwh=v.battery_spec.capacity_kwh,
                soc_pct=v.current_soc_pct,
                soh_pct=v.soh_pct,
                consumption_kwh_per_km=v.battery_spec.efficiency_kwh_per_km,
                payload_capacity_kg=v.payload_capacity_kg,
                package_weight_kg=d.weight_kg,
                service_time_minutes=d.service_time_minutes,
                reserve_soc_pct=payload.battery_reserve_pct,
            )
            if est.reserve_margin_kwh >= 0:
                matched_v = v
                break
            elif needs_charge_v is None:
                needs_charge_v = v

        if matched_v:
            feasible_count += 1
            items.append(
                CoordinatedDeliveryStatus(
                    delivery_id=d.id,
                    delivery_reference=d.reference_code,
                    status="feasible",
                    vehicle_registration=matched_v.registration or matched_v.fleet_code,
                    reason="Sufficient payload and battery reserve without charging detour.",
                )
            )
        elif needs_charge_v:
            requires_charge_count += 1
            need_charge_ids.append(needs_charge_v.id)
            items.append(
                CoordinatedDeliveryStatus(
                    delivery_id=d.id,
                    delivery_reference=d.reference_code,
                    status="requires_charging",
                    vehicle_registration=needs_charge_v.registration or needs_charge_v.fleet_code,
                    reason="Payload fits, but vehicle requires pre-trip charging to meet reserve.",
                )
            )
        else:
            unserved_count += 1
            items.append(
                CoordinatedDeliveryStatus(
                    delivery_id=d.id,
                    delivery_reference=d.reference_code,
                    status="unserved",
                    reason="No vehicle satisfies payload capacity constraint.",
                )
            )

    sched = None
    if need_charge_ids:
        sched = schedule_charging(
            session,
            ChargingScheduleRequest(
                vehicle_ids=list(set(need_charge_ids)),
                target_soc_pct=payload.target_soc_pct,
                horizon_minutes=payload.horizon_minutes,
                reference_time=ref_time,
            ),
        )

    return CoordinateJobResponse(
        coordination_id=uuid.uuid4(),
        feasible_count=feasible_count,
        requires_charging_count=requires_charge_count,
        unserved_count=unserved_count,
        items=items,
        charging_schedule=sched,
    )
