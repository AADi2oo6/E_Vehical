import io
import uuid
from datetime import UTC, datetime
from typing import Any

import pandas as pd
from pydantic import ValidationError
from sqlalchemy import asc, desc, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.core.errors import AppError
from app.db.geo import format_point, parse_point
from app.models import Delivery, Vehicle
from app.models.delivery import DeliveryPriority, DeliveryStatus
from app.schemas.common import GeoPoint
from app.schemas.csv_import import CsvCommitResponse, CsvPreviewResponse, CsvRowError
from app.schemas.delivery import (
    DeliveryCreateRequest,
    DeliveryDetailResponse,
    DeliveryListResponse,
    DeliveryUpdateRequest,
)

ACTIVE_DELIVERY_STATUSES = (DeliveryStatus.ASSIGNED, DeliveryStatus.IN_TRANSIT)

REQUIRED_DELIVERY_CSV_COLUMNS = {
    "reference_code",
    "customer_name",
    "pickup_latitude",
    "pickup_longitude",
    "dropoff_latitude",
    "dropoff_longitude",
    "package_weight_kg",
    "service_time_minutes",
    "earliest_delivery",
    "latest_delivery",
    "priority",
    "status",
}

SORTABLE_DELIVERY_COLUMNS = {
    "reference_code": Delivery.reference_code,
    "customer_name": Delivery.customer_name,
    "package_weight_kg": Delivery.weight_kg,
    "earliest_delivery": Delivery.window_start,
    "latest_delivery": Delivery.window_end,
    "priority": Delivery.priority,
    "status": Delivery.status,
    "updated_at": Delivery.updated_at,
}


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def _to_delivery_response(delivery: Delivery) -> DeliveryDetailResponse:
    return DeliveryDetailResponse(
        id=delivery.id,
        reference_code=delivery.reference_code,
        customer_name=delivery.customer_name,
        pickup_address=delivery.pickup_address,
        dropoff_address=delivery.dropoff_address,
        pickup_coordinates=parse_point(delivery.pickup_location),
        dropoff_coordinates=parse_point(delivery.dropoff_location),
        package_weight_kg=delivery.weight_kg,
        volume_m3=delivery.volume_m3,
        service_time_minutes=delivery.service_time_minutes,
        earliest_delivery=_ensure_utc(delivery.window_start),
        latest_delivery=_ensure_utc(delivery.window_end),
        priority=delivery.priority,
        status=delivery.status,
        notes=delivery.notes,
        assigned_vehicle_id=delivery.assigned_vehicle_id,
        assigned_vehicle_code=(
            delivery.assigned_vehicle.fleet_code if delivery.assigned_vehicle else None
        ),
        created_at=delivery.created_at,
        updated_at=delivery.updated_at,
    )


def list_deliveries(
    session: Session,
    search: str | None = None,
    status: DeliveryStatus | None = None,
    priority: DeliveryPriority | None = None,
    sort_by: str = "earliest_delivery",
    sort_order: str = "asc",
    limit: int = 20,
    offset: int = 0,
) -> DeliveryListResponse:
    stmt = select(Delivery).options(joinedload(Delivery.assigned_vehicle))
    if search:
        term = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                Delivery.reference_code.ilike(term),
                Delivery.customer_name.ilike(term),
                Delivery.pickup_address.ilike(term),
                Delivery.dropoff_address.ilike(term),
            )
        )
    if status:
        stmt = stmt.where(Delivery.status == status)
    if priority:
        stmt = stmt.where(Delivery.priority == priority)

    col = SORTABLE_DELIVERY_COLUMNS.get(sort_by, Delivery.window_start)
    order_fn = asc if sort_order.lower() == "asc" else desc
    stmt = stmt.order_by(order_fn(col), Delivery.reference_code)

    all_rows = list(session.scalars(stmt).unique().all())
    total = len(all_rows)
    sliced = all_rows[offset : offset + limit]
    return DeliveryListResponse(
        items=[_to_delivery_response(d) for d in sliced],
        total=total,
        limit=limit,
        offset=offset,
    )


def get_delivery_by_id(session: Session, delivery_id: uuid.UUID) -> DeliveryDetailResponse:
    delivery = session.scalar(
        select(Delivery)
        .options(joinedload(Delivery.assigned_vehicle))
        .where(Delivery.id == delivery_id)
    )
    if not delivery:
        raise AppError(code="DELIVERY_NOT_FOUND", message="Delivery not found.", status_code=404)
    return _to_delivery_response(delivery)


def create_delivery(session: Session, payload: DeliveryCreateRequest) -> DeliveryDetailResponse:
    ref_code = (payload.reference_code or f"DEL-{uuid.uuid4().hex[:8].upper()}").strip().upper()

    if payload.assigned_vehicle_id is not None:
        vehicle = session.get(Vehicle, payload.assigned_vehicle_id)
        if not vehicle:
            raise AppError(
                code="VEHICLE_NOT_FOUND",
                message=f"Assigned vehicle {payload.assigned_vehicle_id} does not exist.",
                status_code=404,
            )

    delivery = Delivery(
        reference_code=ref_code,
        customer_name=payload.customer_name.strip(),
        pickup_address=payload.pickup_address.strip(),
        dropoff_address=payload.dropoff_address.strip(),
        pickup_location=format_point(session, payload.pickup_coordinates),
        dropoff_location=format_point(session, payload.dropoff_coordinates),
        weight_kg=payload.package_weight_kg,
        volume_m3=payload.volume_m3,
        service_time_minutes=payload.service_time_minutes,
        window_start=payload.earliest_delivery,
        window_end=payload.latest_delivery,
        priority=payload.priority,
        status=payload.status,
        notes=payload.notes,
        assigned_vehicle_id=payload.assigned_vehicle_id,
    )
    try:
        session.add(delivery)
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise AppError(
            code="DELIVERY_CONFLICT",
            message=f"Delivery reference_code '{ref_code}' already exists.",
            status_code=409,
        ) from exc

    return get_delivery_by_id(session, delivery.id)


def update_delivery(
    session: Session,
    delivery_id: uuid.UUID,
    payload: DeliveryUpdateRequest,
) -> DeliveryDetailResponse:
    delivery = session.scalar(
        select(Delivery)
        .options(joinedload(Delivery.assigned_vehicle))
        .where(Delivery.id == delivery_id)
    )
    if not delivery:
        raise AppError(code="DELIVERY_NOT_FOUND", message="Delivery not found.", status_code=404)

    data = payload.model_dump(exclude_unset=True)

    new_start = data.get("earliest_delivery", _ensure_utc(delivery.window_start))
    new_end = data.get("latest_delivery", _ensure_utc(delivery.window_end))
    if new_end <= new_start:
        raise AppError(
            code="INVALID_TIME_WINDOW",
            message="latest_delivery must be after earliest_delivery.",
            status_code=422,
        )

    if "assigned_vehicle_id" in data and data["assigned_vehicle_id"] is not None:
        vehicle = session.get(Vehicle, data["assigned_vehicle_id"])
        if not vehicle:
            raise AppError(
                code="VEHICLE_NOT_FOUND",
                message=f"Assigned vehicle {data['assigned_vehicle_id']} does not exist.",
                status_code=404,
            )

    if "customer_name" in data and data["customer_name"] is not None:
        delivery.customer_name = data["customer_name"].strip()
    if "pickup_address" in data and data["pickup_address"] is not None:
        delivery.pickup_address = data["pickup_address"].strip()
    if "dropoff_address" in data and data["dropoff_address"] is not None:
        delivery.dropoff_address = data["dropoff_address"].strip()
    if "pickup_coordinates" in data and data["pickup_coordinates"] is not None:
        pt = (
            GeoPoint(**data["pickup_coordinates"])
            if isinstance(data["pickup_coordinates"], dict)
            else data["pickup_coordinates"]
        )
        delivery.pickup_location = format_point(session, pt)
    if "dropoff_coordinates" in data and data["dropoff_coordinates"] is not None:
        pt = (
            GeoPoint(**data["dropoff_coordinates"])
            if isinstance(data["dropoff_coordinates"], dict)
            else data["dropoff_coordinates"]
        )
        delivery.dropoff_location = format_point(session, pt)
    if "package_weight_kg" in data and data["package_weight_kg"] is not None:
        delivery.weight_kg = data["package_weight_kg"]
    if "volume_m3" in data and data["volume_m3"] is not None:
        delivery.volume_m3 = data["volume_m3"]
    if "service_time_minutes" in data and data["service_time_minutes"] is not None:
        delivery.service_time_minutes = data["service_time_minutes"]
    if "earliest_delivery" in data and data["earliest_delivery"] is not None:
        delivery.window_start = data["earliest_delivery"]
    if "latest_delivery" in data and data["latest_delivery"] is not None:
        delivery.window_end = data["latest_delivery"]
    if "priority" in data and data["priority"] is not None:
        delivery.priority = data["priority"]
    if "status" in data and data["status"] is not None:
        delivery.status = data["status"]
    if "notes" in data:
        delivery.notes = data["notes"]
    if "assigned_vehicle_id" in data:
        delivery.assigned_vehicle_id = data["assigned_vehicle_id"]

    session.commit()
    return get_delivery_by_id(session, delivery.id)


def delete_delivery(session: Session, delivery_id: uuid.UUID) -> None:
    delivery = session.get(Delivery, delivery_id)
    if not delivery:
        raise AppError(code="DELIVERY_NOT_FOUND", message="Delivery not found.", status_code=404)

    if delivery.status in ACTIVE_DELIVERY_STATUSES:
        raise AppError(
            code="ACTIVE_ASSIGNMENT_CONFLICT",
            message=(
                f"Cannot delete active delivery {delivery.reference_code} "
                f"(status: {delivery.status.value}). Cancel or complete it first."
            ),
            status_code=409,
        )

    session.delete(delivery)
    session.commit()


def _parse_delivery_csv(
    session: Session,
    content: bytes,
) -> tuple[list[DeliveryCreateRequest], list[CsvRowError], list[str], int, list[dict[str, Any]]]:
    try:
        df = pd.read_csv(io.BytesIO(content))
    except Exception as exc:
        raise AppError(
            code="INVALID_CSV",
            message=f"Could not parse CSV file: {exc}",
            status_code=400,
        ) from exc

    df.columns = [str(c).strip().lower() for c in df.columns]
    missing = sorted(REQUIRED_DELIVERY_CSV_COLUMNS - set(df.columns))
    if missing:
        raise AppError(
            code="MISSING_CSV_COLUMNS",
            message=f"CSV is missing required columns: {', '.join(missing)}",
            status_code=400,
        )

    existing_refs = {r.upper() for r in session.scalars(select(Delivery.reference_code)).all()}
    seen_in_file: set[str] = set()
    valid_payloads: list[DeliveryCreateRequest] = []
    errors: list[CsvRowError] = []
    duplicate_keys: list[str] = []
    preview: list[dict[str, Any]] = []

    for idx, row in df.iterrows():
        row_num = int(idx) + 1
        raw = {k: (None if pd.isna(v) else v) for k, v in row.to_dict().items()}
        ref = str(raw.get("reference_code") or "").strip().upper()
        if not ref:
            errors.append(
                CsvRowError(row_number=row_num, field="reference_code", message="Required value.")
            )
            continue

        if ref in existing_refs or ref in seen_in_file:
            duplicate_keys.append(ref)
            continue
        seen_in_file.add(ref)

        try:
            payload = DeliveryCreateRequest(
                reference_code=ref,
                customer_name=str(raw.get("customer_name") or "").strip(),
                pickup_address=str(raw.get("pickup_address") or "Pickup location").strip(),
                dropoff_address=str(raw.get("dropoff_address") or "Dropoff location").strip(),
                pickup_coordinates=GeoPoint(
                    latitude=float(raw.get("pickup_latitude")),
                    longitude=float(raw.get("pickup_longitude")),
                ),
                dropoff_coordinates=GeoPoint(
                    latitude=float(raw.get("dropoff_latitude")),
                    longitude=float(raw.get("dropoff_longitude")),
                ),
                package_weight_kg=float(raw.get("package_weight_kg")),
                volume_m3=float(raw.get("volume_m3") or 1.0),
                service_time_minutes=int(raw.get("service_time_minutes")),
                earliest_delivery=datetime.fromisoformat(str(raw.get("earliest_delivery")).strip()),
                latest_delivery=datetime.fromisoformat(str(raw.get("latest_delivery")).strip()),
                priority=str(raw.get("priority") or "normal").strip().lower(),  # type: ignore[arg-type]
                status=str(raw.get("status") or "pending").strip().lower(),  # type: ignore[arg-type]
                notes=str(raw["notes"]).strip() if raw.get("notes") else None,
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


def preview_deliveries_csv(session: Session, content: bytes, filename: str) -> CsvPreviewResponse:
    valid, errors, duplicates, total, preview = _parse_delivery_csv(session, content)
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


def commit_deliveries_csv(session: Session, content: bytes, filename: str) -> CsvCommitResponse:
    valid, errors, duplicates, total, _ = _parse_delivery_csv(session, content)
    imported = 0
    for payload in valid:
        try:
            create_delivery(session, payload)
            imported += 1
        except AppError as exc:
            errors.append(CsvRowError(row_number=0, field="reference_code", message=exc.message))
    invalid_row_numbers = {e.row_number for e in errors if e.row_number > 0}
    return CsvCommitResponse(
        filename=filename,
        total_rows=total,
        imported_count=imported,
        skipped_duplicates=len(duplicates),
        skipped_invalid=len(invalid_row_numbers),
        errors=errors,
    )
