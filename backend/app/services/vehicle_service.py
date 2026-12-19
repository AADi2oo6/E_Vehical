import io
import uuid
from typing import Any

import pandas as pd
from pydantic import ValidationError
from sqlalchemy import asc, desc, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.core.errors import AppError
from app.db.geo import format_point, parse_point
from app.models import BatterySpec, Vehicle
from app.models.delivery import DeliveryStatus
from app.models.vehicle import VehicleStatus
from app.schemas.common import GeoPoint
from app.schemas.csv_import import CsvCommitResponse, CsvPreviewResponse, CsvRowError
from app.schemas.vehicle import (
    VehicleCreateRequest,
    VehicleDetailResponse,
    VehicleListResponse,
    VehicleUpdateRequest,
)

ACTIVE_DELIVERY_STATUSES = (DeliveryStatus.ASSIGNED, DeliveryStatus.IN_TRANSIT)

REQUIRED_VEHICLE_CSV_COLUMNS = {
    "model",
    "registration",
    "battery_capacity_kwh",
    "soc_pct",
    "soh_pct",
    "payload_capacity_kg",
    "consumption_kwh_per_km",
    "connector_type",
    "status",
}

SORTABLE_VEHICLE_COLUMNS = {
    "registration": Vehicle.registration,
    "model": Vehicle.model,
    "soc_pct": Vehicle.current_soc_pct,
    "soh_pct": Vehicle.soh_pct,
    "payload_capacity_kg": Vehicle.payload_capacity_kg,
    "status": Vehicle.status,
    "created_at": Vehicle.created_at,
    "updated_at": Vehicle.updated_at,
}


def _to_vehicle_response(vehicle: Vehicle) -> VehicleDetailResponse:
    active_count = sum(1 for d in vehicle.deliveries if d.status in ACTIVE_DELIVERY_STATUSES)
    return VehicleDetailResponse(
        id=vehicle.id,
        fleet_code=vehicle.fleet_code,
        registration=vehicle.registration or vehicle.fleet_code,
        vin=vehicle.vin,
        make=vehicle.make,
        model=vehicle.model,
        model_year=vehicle.model_year,
        battery_capacity_kwh=vehicle.battery_spec.capacity_kwh,
        usable_capacity_kwh=vehicle.battery_spec.usable_capacity_kwh,
        consumption_kwh_per_km=vehicle.battery_spec.efficiency_kwh_per_km,
        soc_pct=round(vehicle.current_soc_pct, 1),
        soh_pct=round(vehicle.soh_pct, 1),
        payload_capacity_kg=vehicle.payload_capacity_kg,
        cargo_volume_m3=vehicle.cargo_volume_m3,
        odometer_km=vehicle.odometer_km,
        connector_type=vehicle.connector_type,
        depot_name=vehicle.depot_name,
        status=vehicle.status,
        current_location=parse_point(vehicle.last_location),
        active_delivery_count=active_count,
        battery_spec_id=vehicle.battery_spec_id,
        created_at=vehicle.created_at,
        updated_at=vehicle.updated_at,
    )


def _get_or_create_battery_spec(
    session: Session,
    capacity_kwh: float,
    consumption_kwh_per_km: float,
    battery_spec_id: uuid.UUID | None = None,
) -> BatterySpec:
    if battery_spec_id is not None:
        spec = session.get(BatterySpec, battery_spec_id)
        if not spec:
            raise AppError(
                code="BATTERY_SPEC_NOT_FOUND",
                message=f"BatterySpec {battery_spec_id} not found.",
                status_code=404,
            )
        return spec

    spec_name = f"Pack-{capacity_kwh:g}kWh-{consumption_kwh_per_km:.2f}kwhkm"
    existing = session.scalar(select(BatterySpec).where(BatterySpec.name == spec_name))
    if existing:
        return existing

    spec = BatterySpec(
        name=spec_name,
        chemistry="LFP/NMC",
        capacity_kwh=capacity_kwh,
        usable_capacity_kwh=round(capacity_kwh * 0.92, 2),
        max_dc_charge_kw=120.0,
        max_ac_charge_kw=11.0,
        nominal_voltage_v=400.0,
        efficiency_kwh_per_km=consumption_kwh_per_km,
        cycle_life_rating=2500,
    )
    session.add(spec)
    session.flush()
    return spec


def list_vehicles(
    session: Session,
    search: str | None = None,
    status: VehicleStatus | None = None,
    depot: str | None = None,
    sort_by: str = "updated_at",
    sort_order: str = "desc",
    limit: int = 20,
    offset: int = 0,
) -> VehicleListResponse:
    stmt = select(Vehicle).options(
        joinedload(Vehicle.battery_spec),
        joinedload(Vehicle.deliveries),
    )
    if search:
        term = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                Vehicle.registration.ilike(term),
                Vehicle.fleet_code.ilike(term),
                Vehicle.model.ilike(term),
                Vehicle.make.ilike(term),
                Vehicle.vin.ilike(term),
            )
        )
    if status:
        stmt = stmt.where(Vehicle.status == status)
    if depot:
        stmt = stmt.where(Vehicle.depot_name == depot)

    col = SORTABLE_VEHICLE_COLUMNS.get(sort_by, Vehicle.updated_at)
    order_fn = asc if sort_order.lower() == "asc" else desc
    stmt = stmt.order_by(order_fn(col), Vehicle.fleet_code)

    all_rows = list(session.scalars(stmt).unique().all())
    total = len(all_rows)
    sliced = all_rows[offset : offset + limit]
    return VehicleListResponse(
        items=[_to_vehicle_response(v) for v in sliced],
        total=total,
        limit=limit,
        offset=offset,
    )


def get_vehicle_by_id(session: Session, vehicle_id: uuid.UUID) -> VehicleDetailResponse:
    vehicle = session.scalar(
        select(Vehicle)
        .options(joinedload(Vehicle.battery_spec), joinedload(Vehicle.deliveries))
        .where(Vehicle.id == vehicle_id)
    )
    if not vehicle:
        raise AppError(code="VEHICLE_NOT_FOUND", message="Vehicle not found.", status_code=404)
    return _to_vehicle_response(vehicle)


def create_vehicle(session: Session, payload: VehicleCreateRequest) -> VehicleDetailResponse:
    registration = payload.registration.strip().upper()
    fleet_code = (payload.fleet_code or registration).strip().upper()
    vin = (payload.vin or f"VR{uuid.uuid4().hex[:15].upper()}").strip().upper()

    spec = _get_or_create_battery_spec(
        session=session,
        capacity_kwh=payload.battery_capacity_kwh,
        consumption_kwh_per_km=payload.consumption_kwh_per_km,
        battery_spec_id=payload.battery_spec_id,
    )

    vehicle = Vehicle(
        fleet_code=fleet_code,
        registration=registration,
        vin=vin,
        make=payload.make.strip(),
        model=payload.model.strip(),
        model_year=payload.model_year,
        connector_type=payload.connector_type.strip(),
        payload_capacity_kg=payload.payload_capacity_kg,
        cargo_volume_m3=payload.cargo_volume_m3,
        current_soc_pct=payload.soc_pct,
        soh_pct=payload.soh_pct,
        odometer_km=payload.odometer_km,
        status=payload.status,
        depot_name=payload.depot_name.strip() if payload.depot_name else None,
        last_location=format_point(session, payload.current_location),
        battery_spec_id=spec.id,
    )
    try:
        session.add(vehicle)
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise AppError(
            code="VEHICLE_CONFLICT",
            message="A vehicle with this registration, fleet_code, or VIN already exists.",
            status_code=409,
        ) from exc

    return get_vehicle_by_id(session, vehicle.id)


def update_vehicle(
    session: Session,
    vehicle_id: uuid.UUID,
    payload: VehicleUpdateRequest,
) -> VehicleDetailResponse:
    vehicle = session.scalar(
        select(Vehicle)
        .options(joinedload(Vehicle.battery_spec), joinedload(Vehicle.deliveries))
        .where(Vehicle.id == vehicle_id)
    )
    if not vehicle:
        raise AppError(code="VEHICLE_NOT_FOUND", message="Vehicle not found.", status_code=404)

    data = payload.model_dump(exclude_unset=True)
    if "registration" in data and data["registration"] is not None:
        vehicle.registration = data["registration"].strip().upper()
    if "make" in data and data["make"] is not None:
        vehicle.make = data["make"].strip()
    if "model" in data and data["model"] is not None:
        vehicle.model = data["model"].strip()
    if "model_year" in data and data["model_year"] is not None:
        vehicle.model_year = data["model_year"]
    if "connector_type" in data and data["connector_type"] is not None:
        vehicle.connector_type = data["connector_type"].strip()
    if "payload_capacity_kg" in data and data["payload_capacity_kg"] is not None:
        vehicle.payload_capacity_kg = data["payload_capacity_kg"]
    if "cargo_volume_m3" in data and data["cargo_volume_m3"] is not None:
        vehicle.cargo_volume_m3 = data["cargo_volume_m3"]
    if "soc_pct" in data and data["soc_pct"] is not None:
        vehicle.current_soc_pct = data["soc_pct"]
    if "soh_pct" in data and data["soh_pct"] is not None:
        vehicle.soh_pct = data["soh_pct"]
    if "odometer_km" in data and data["odometer_km"] is not None:
        vehicle.odometer_km = data["odometer_km"]
    if "depot_name" in data:
        vehicle.depot_name = data["depot_name"].strip() if data["depot_name"] else None
    if "status" in data and data["status"] is not None:
        vehicle.status = data["status"]
    if "current_location" in data:
        vehicle.last_location = format_point(
            session,
            GeoPoint(**data["current_location"])
            if isinstance(data["current_location"], dict)
            else data["current_location"],
        )

    if "battery_capacity_kwh" in data or "consumption_kwh_per_km" in data:
        cap = data.get("battery_capacity_kwh") or vehicle.battery_spec.capacity_kwh
        eff = data.get("consumption_kwh_per_km") or vehicle.battery_spec.efficiency_kwh_per_km
        spec = _get_or_create_battery_spec(
            session=session,
            capacity_kwh=float(cap),
            consumption_kwh_per_km=float(eff),
        )
        vehicle.battery_spec_id = spec.id

    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise AppError(
            code="VEHICLE_CONFLICT",
            message="Registration conflicts with an existing vehicle.",
            status_code=409,
        ) from exc

    return get_vehicle_by_id(session, vehicle.id)


def delete_vehicle(session: Session, vehicle_id: uuid.UUID) -> None:
    vehicle = session.scalar(
        select(Vehicle).options(joinedload(Vehicle.deliveries)).where(Vehicle.id == vehicle_id)
    )
    if not vehicle:
        raise AppError(code="VEHICLE_NOT_FOUND", message="Vehicle not found.", status_code=404)

    active = [d.reference_code for d in vehicle.deliveries if d.status in ACTIVE_DELIVERY_STATUSES]
    if active:
        raise AppError(
            code="ACTIVE_ASSIGNMENT_CONFLICT",
            message=(
                f"Cannot delete vehicle {vehicle.registration or vehicle.fleet_code} while "
                f"assigned to active deliveries: {', '.join(active)}."
            ),
            status_code=409,
        )

    session.delete(vehicle)
    session.commit()


def _parse_vehicle_csv(
    session: Session,
    content: bytes,
    filename: str,
) -> tuple[list[VehicleCreateRequest], list[CsvRowError], list[str], int, list[dict[str, Any]]]:
    try:
        df = pd.read_csv(io.BytesIO(content))
    except Exception as exc:
        raise AppError(
            code="INVALID_CSV",
            message=f"Could not parse CSV file: {exc}",
            status_code=400,
        ) from exc

    df.columns = [str(c).strip().lower() for c in df.columns]
    missing = sorted(REQUIRED_VEHICLE_CSV_COLUMNS - set(df.columns))
    if missing:
        raise AppError(
            code="MISSING_CSV_COLUMNS",
            message=f"CSV is missing required columns: {', '.join(missing)}",
            status_code=400,
        )

    existing_regs = {
        (r or "").upper() for r in session.scalars(select(Vehicle.registration)).all() if r
    } | {c.upper() for c in session.scalars(select(Vehicle.fleet_code)).all()}

    seen_in_file: set[str] = set()
    valid_payloads: list[VehicleCreateRequest] = []
    errors: list[CsvRowError] = []
    duplicate_keys: list[str] = []
    preview: list[dict[str, Any]] = []

    for idx, row in df.iterrows():
        row_num = int(idx) + 1
        raw = {k: (None if pd.isna(v) else v) for k, v in row.to_dict().items()}
        reg = str(raw.get("registration") or "").strip().upper()
        if not reg:
            errors.append(
                CsvRowError(row_number=row_num, field="registration", message="Required value.")
            )
            continue

        if reg in existing_regs or reg in seen_in_file:
            duplicate_keys.append(reg)
            continue
        seen_in_file.add(reg)

        lat = raw.get("latitude")
        lon = raw.get("longitude")
        location: GeoPoint | None = None
        if lat is not None and lon is not None:
            try:
                location = GeoPoint(latitude=float(lat), longitude=float(lon))
            except Exception as exc:
                errors.append(
                    CsvRowError(
                        row_number=row_num,
                        field="latitude/longitude",
                        message=f"Invalid WGS84 coordinates: {exc}",
                    )
                )
                continue

        try:
            payload = VehicleCreateRequest(
                registration=reg,
                fleet_code=str(raw.get("fleet_code") or reg).strip().upper(),
                make=str(raw.get("make") or "Generic EV").strip(),
                model=str(raw.get("model") or "").strip(),
                model_year=int(raw.get("model_year") or 2025),
                battery_capacity_kwh=float(raw.get("battery_capacity_kwh")),
                consumption_kwh_per_km=float(raw.get("consumption_kwh_per_km")),
                soc_pct=float(raw.get("soc_pct")),
                soh_pct=float(raw.get("soh_pct")),
                payload_capacity_kg=float(raw.get("payload_capacity_kg")),
                connector_type=str(raw.get("connector_type") or "CCS2").strip(),
                depot_name=str(raw["depot_name"]).strip() if raw.get("depot_name") else None,
                status=str(raw.get("status") or "available").strip().lower(),  # type: ignore[arg-type]
                current_location=location,
            )
            valid_payloads.append(payload)
            if len(preview) < 10:
                preview.append(payload.model_dump(mode="json"))
        except (ValidationError, ValueError, TypeError) as exc:
            if isinstance(exc, ValidationError):
                for err in exc.errors():
                    field = ".".join(str(p) for p in err.get("loc", ()))
                    errors.append(
                        CsvRowError(
                            row_number=row_num,
                            field=field,
                            message=str(err.get("msg", "Invalid value")),
                        )
                    )
            else:
                errors.append(CsvRowError(row_number=row_num, message=str(exc)))

    return valid_payloads, errors, duplicate_keys, len(df), preview


def preview_vehicles_csv(session: Session, content: bytes, filename: str) -> CsvPreviewResponse:
    valid, errors, duplicates, total, preview = _parse_vehicle_csv(session, content, filename)
    invalid_row_numbers = {e.row_number for e in errors}
    return CsvPreviewResponse(
        filename=filename,
        total_rows=total,
        valid_rows=len(valid),
        duplicate_rows=len(duplicates),
        invalid_rows=len(invalid_row_numbers),
        errors=errors,
        preview=preview,
        duplicate_keys=duplicates,
    )


def commit_vehicles_csv(session: Session, content: bytes, filename: str) -> CsvCommitResponse:
    valid, errors, duplicates, total, _ = _parse_vehicle_csv(session, content, filename)
    imported = 0
    for payload in valid:
        try:
            create_vehicle(session, payload)
            imported += 1
        except AppError as exc:
            errors.append(CsvRowError(row_number=0, field="registration", message=exc.message))
    invalid_row_numbers = {e.row_number for e in errors if e.row_number > 0}
    return CsvCommitResponse(
        filename=filename,
        total_rows=total,
        imported_count=imported,
        skipped_duplicates=len(duplicates),
        skipped_invalid=len(invalid_row_numbers),
        errors=errors,
    )
