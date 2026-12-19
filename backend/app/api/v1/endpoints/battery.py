import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.battery import (
    BatteryOverviewResponse,
    BatteryPredictRequest,
    BatteryPredictResponse,
    BatteryTelemetryCreate,
    BatteryTelemetryListResponse,
    BatteryTelemetryRead,
    BatteryTrainResponse,
    BatteryTrendsResponse,
)
from app.services.battery_service import (
    get_battery_overview,
    get_battery_trends,
    list_telemetry,
    predict_trip_energy,
    record_telemetry,
    train_energy_model,
)

router = APIRouter(prefix="/battery", tags=["Battery Intelligence"])


@router.get(
    "/overview",
    response_model=BatteryOverviewResponse,
    summary="Fleet battery health, range, alerts, and active model status",
)
def battery_overview(db: Session = Depends(get_db)) -> BatteryOverviewResponse:
    return get_battery_overview(session=db)


@router.get(
    "/telemetry",
    response_model=BatteryTelemetryListResponse,
    summary="List persisted battery telemetry records",
)
def get_telemetry(
    vehicle_id: uuid.UUID | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> BatteryTelemetryListResponse:
    return list_telemetry(session=db, vehicle_id=vehicle_id, limit=limit, offset=offset)


@router.post(
    "/telemetry",
    response_model=BatteryTelemetryRead,
    status_code=status.HTTP_201_CREATED,
    summary="Ingest a battery telemetry record",
)
def post_telemetry(
    payload: BatteryTelemetryCreate,
    db: Session = Depends(get_db),
) -> BatteryTelemetryRead:
    return record_telemetry(session=db, payload=payload)


@router.get(
    "/trends",
    response_model=BatteryTrendsResponse,
    summary="Historical daily energy consumption trends from telemetry",
)
def battery_trends(
    vehicle_id: uuid.UUID | None = Query(default=None),
    db: Session = Depends(get_db),
) -> BatteryTrendsResponse:
    return get_battery_trends(session=db, vehicle_id=vehicle_id)


@router.post(
    "/predict",
    response_model=BatteryPredictResponse,
    summary="Predict trip energy consumption and remaining range for a vehicle",
)
def battery_predict(
    payload: BatteryPredictRequest,
    db: Session = Depends(get_db),
) -> BatteryPredictResponse:
    return predict_trip_energy(session=db, payload=payload)


@router.post(
    "/train",
    response_model=BatteryTrainResponse,
    summary="Train optional XGBoost energy model using chronological splits",
)
def battery_train(db: Session = Depends(get_db)) -> BatteryTrainResponse:
    return train_energy_model(session=db)
