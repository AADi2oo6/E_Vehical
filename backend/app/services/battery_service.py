"""Battery Intelligence service (Section 6).

Provides:
- Deterministic baseline energy/range estimator (always active by default).
- Optional supervised XGBoost model trained strictly on chronological splits
  when >= MIN_ML_TRAINING_SAMPLES labeled records exist.
- Strict separation between directly measured SoH (`measured_soh_pct`) and
  vehicle profile/estimated SoH.
"""

from __future__ import annotations

import json
import math
import uuid
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, root_mean_squared_error
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session, joinedload
from xgboost import XGBRegressor

from app.core.errors import AppError
from app.models import BatteryTelemetry, Vehicle
from app.schemas.battery import (
    ActiveModelInfo,
    BatteryAlert,
    BatteryOverviewResponse,
    BatteryPredictRequest,
    BatteryPredictResponse,
    BatteryTelemetryCreate,
    BatteryTelemetryListResponse,
    BatteryTelemetryRead,
    BatteryTrainResponse,
    BatteryTrendPoint,
    BatteryTrendsResponse,
    BatteryVehicleSummary,
)

MIN_ML_TRAINING_SAMPLES = 30
LOW_RANGE_WARNING_KM = 60.0
LOW_RANGE_CRITICAL_KM = 30.0
LOW_SOC_WARNING_PCT = 25.0
LOW_SOC_CRITICAL_PCT = 15.0

ARTIFACTS_DIR = Path(__file__).resolve().parent.parent.parent / "artifacts"
MODEL_PATH = ARTIFACTS_DIR / "battery_energy_model.joblib"
METADATA_PATH = ARTIFACTS_DIR / "battery_energy_model.meta.json"

FEATURE_COLUMNS = [
    "distance_km",
    "payload_kg",
    "temperature_c",
    "avg_speed_kmh",
    "soc_pct",
]


def _temp_derating_factor(temp_c: float) -> float:
    """Simple ambient temperature efficiency factor (optimal ~20–25°C)."""
    if temp_c < 10.0:
        return 1.0 + min((10.0 - temp_c) * 0.012, 0.30)
    if temp_c > 30.0:
        return 1.0 + min((temp_c - 30.0) * 0.008, 0.16)
    return 1.0


def _baseline_energy_kwh(
    *,
    distance_km: float,
    efficiency_kwh_per_km: float,
    payload_kg: float,
    payload_capacity_kg: float,
    temperature_c: float,
) -> float:
    payload_ratio = (
        min(payload_kg / max(payload_capacity_kg, 1.0), 1.0) if payload_capacity_kg > 0 else 0.0
    )
    load_factor = 1.0 + 0.15 * payload_ratio
    temp_factor = _temp_derating_factor(temperature_c)
    return round(distance_km * efficiency_kwh_per_km * load_factor * temp_factor, 2)


def _count_labeled_samples(session: Session) -> int:
    stmt = select(func.count(BatteryTelemetry.id)).where(
        BatteryTelemetry.energy_consumed_kwh.is_not(None),
        BatteryTelemetry.distance_km.is_not(None),
        BatteryTelemetry.distance_km > 0,
    )
    return int(session.scalar(stmt) or 0)


def _load_model_metadata() -> dict[str, Any] | None:
    if not MODEL_PATH.exists() or not METADATA_PATH.exists():
        return None
    try:
        return json.loads(METADATA_PATH.read_text(encoding="utf-8"))
    except Exception:
        return None


def get_active_model_info(session: Session) -> ActiveModelInfo:
    labeled_count = _count_labeled_samples(session)
    meta = _load_model_metadata()
    if meta:
        return ActiveModelInfo(
            model_version=meta["model_version"],
            model_type="xgboost_ml",
            labeled_sample_count=labeled_count,
            min_samples_for_ml=MIN_ML_TRAINING_SAMPLES,
            validation_mae_kwh=meta.get("validation_mae_kwh"),
            validation_rmse_kwh=meta.get("validation_rmse_kwh"),
            test_mae_kwh=meta.get("test_mae_kwh"),
            test_rmse_kwh=meta.get("test_rmse_kwh"),
            trained_at=meta.get("trained_at"),
            limitations=(
                "Trained chronologically on persisted telemetry. Accuracy degrades outside "
                "observed temperature, speed, and payload ranges."
            ),
        )

    return ActiveModelInfo(
        model_version="baseline-v1.0",
        model_type="deterministic_baseline",
        labeled_sample_count=labeled_count,
        min_samples_for_ml=MIN_ML_TRAINING_SAMPLES,
        limitations=(
            f"ML model requires at least {MIN_ML_TRAINING_SAMPLES} labeled telemetry records "
            "(currently using deterministic capacity/efficiency baseline)."
        ),
    )


def _recommendation_for_vehicle(
    soc_pct: float,
    est_range_km: float,
    usable_kwh: float,
) -> tuple[str, str | None]:
    if soc_pct <= LOW_SOC_CRITICAL_PCT or est_range_km <= LOW_RANGE_CRITICAL_KM:
        kwh_to_80 = max(round(usable_kwh * (0.80 - soc_pct / 100.0), 1), 0.0)
        return (
            "critical",
            f"Charge immediately to 80% SoC (~{kwh_to_80} kWh required).",
        )
    if soc_pct <= LOW_SOC_WARNING_PCT or est_range_km <= LOW_RANGE_WARNING_KM:
        kwh_to_80 = max(round(usable_kwh * (0.80 - soc_pct / 100.0), 1), 0.0)
        return (
            "warning",
            f"Schedule top-up charging before next dispatch (~{kwh_to_80} kWh to 80% SoC).",
        )
    return ("ok", None)


def record_telemetry(session: Session, payload: BatteryTelemetryCreate) -> BatteryTelemetryRead:
    vehicle = session.get(Vehicle, payload.vehicle_id)
    if not vehicle:
        raise AppError(code="VEHICLE_NOT_FOUND", message="Vehicle not found.", status_code=404)

    record = BatteryTelemetry(**payload.model_dump())
    session.add(record)
    session.commit()
    session.refresh(record)
    return BatteryTelemetryRead.model_validate(record)


def list_telemetry(
    session: Session,
    vehicle_id: uuid.UUID | None = None,
    limit: int = 50,
    offset: int = 0,
) -> BatteryTelemetryListResponse:
    stmt = select(BatteryTelemetry)
    if vehicle_id:
        stmt = stmt.where(BatteryTelemetry.vehicle_id == vehicle_id)
    total = len(list(session.scalars(stmt).all()))
    rows = list(
        session.scalars(
            stmt.order_by(desc(BatteryTelemetry.recorded_at)).limit(limit).offset(offset)
        ).all()
    )
    return BatteryTelemetryListResponse(
        items=[BatteryTelemetryRead.model_validate(r) for r in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


def get_battery_overview(session: Session) -> BatteryOverviewResponse:
    vehicles = list(
        session.scalars(
            select(Vehicle).options(joinedload(Vehicle.battery_spec)).order_by(Vehicle.fleet_code)
        )
        .unique()
        .all()
    )
    total_telemetry = int(session.scalar(select(func.count(BatteryTelemetry.id))) or 0)

    summaries: list[BatteryVehicleSummary] = []
    alerts: list[BatteryAlert] = []
    total_usable = 0.0
    measured_count = 0

    for v in vehicles:
        latest_t = session.scalar(
            select(BatteryTelemetry)
            .where(BatteryTelemetry.vehicle_id == v.id)
            .order_by(desc(BatteryTelemetry.recorded_at))
            .limit(1)
        )
        latest_measured = session.scalar(
            select(BatteryTelemetry)
            .where(
                BatteryTelemetry.vehicle_id == v.id,
                BatteryTelemetry.measured_soh_pct.is_not(None),
            )
            .order_by(desc(BatteryTelemetry.recorded_at))
            .limit(1)
        )

        is_measured = latest_measured is not None
        measured_soh = latest_measured.measured_soh_pct if latest_measured else None
        if is_measured:
            measured_count += 1

        effective_soh = measured_soh if measured_soh is not None else v.soh_pct
        usable_kwh = v.battery_spec.usable_capacity_kwh * (effective_soh / 100.0)
        available_kwh = usable_kwh * (v.current_soc_pct / 100.0)
        est_range_km = available_kwh / max(v.battery_spec.efficiency_kwh_per_km, 0.05)
        total_usable += usable_kwh

        level, rec = _recommendation_for_vehicle(v.current_soc_pct, est_range_km, usable_kwh)
        reg = v.registration or v.fleet_code
        if level in ("warning", "critical"):
            alerts.append(
                BatteryAlert(
                    vehicle_id=v.id,
                    registration=reg,
                    severity="critical" if level == "critical" else "warning",
                    title="Low range / battery alert",
                    message=(
                        f"{reg} at {v.current_soc_pct:.0f}% SoC "
                        f"(est. {est_range_km:.0f} km remaining). {rec or ''}"
                    ).strip(),
                )
            )

        summaries.append(
            BatteryVehicleSummary(
                vehicle_id=v.id,
                registration=reg,
                model=f"{v.make} {v.model}",
                soc_pct=round(v.current_soc_pct, 1),
                vehicle_soh_pct=round(v.soh_pct, 1),
                measured_soh_pct=round(measured_soh, 1) if measured_soh is not None else None,
                is_soh_measured=is_measured,
                usable_capacity_kwh=round(usable_kwh, 2),
                available_energy_kwh=round(available_kwh, 2),
                estimated_range_km=round(est_range_km, 1),
                latest_temperature_c=latest_t.temperature_c if latest_t else None,
                charging_cycles=latest_t.charging_cycles if latest_t else None,
                alert_level=level,  # type: ignore[arg-type]
                charging_recommendation=rec,
            )
        )

    avg_soc = (
        round(sum(v.current_soc_pct for v in vehicles) / len(vehicles), 1) if vehicles else None
    )

    return BatteryOverviewResponse(
        total_vehicles=len(vehicles),
        average_soc_pct=avg_soc,
        measured_soh_vehicle_count=measured_count,
        total_usable_energy_kwh=round(total_usable, 2),
        low_range_alerts_count=len(alerts),
        telemetry_record_count=total_telemetry,
        active_model=get_active_model_info(session),
        vehicles=summaries,
        alerts=alerts,
        generated_at=datetime.now(UTC),
    )


def get_battery_trends(
    session: Session,
    vehicle_id: uuid.UUID | None = None,
) -> BatteryTrendsResponse:
    stmt = select(BatteryTelemetry).order_by(BatteryTelemetry.recorded_at)
    if vehicle_id:
        stmt = stmt.where(BatteryTelemetry.vehicle_id == vehicle_id)
    rows = list(session.scalars(stmt).all())

    buckets: dict[str, dict[str, float | int]] = defaultdict(
        lambda: {"energy": 0.0, "soc_sum": 0.0, "count": 0}
    )
    for r in rows:
        day = r.recorded_at.astimezone(UTC).strftime("%Y-%m-%d")
        buckets[day]["energy"] = float(buckets[day]["energy"]) + float(r.energy_consumed_kwh or 0.0)
        buckets[day]["soc_sum"] = float(buckets[day]["soc_sum"]) + float(r.soc_pct)
        buckets[day]["count"] = int(buckets[day]["count"]) + 1

    points = [
        BatteryTrendPoint(
            date=day,
            energy_consumed_kwh=round(float(val["energy"]), 2),
            avg_soc_pct=round(float(val["soc_sum"]) / max(int(val["count"]), 1), 1),
            sample_count=int(val["count"]),
        )
        for day, val in sorted(buckets.items())
    ]
    return BatteryTrendsResponse(
        points=points,
        has_data=len(points) > 0,
        generated_at=datetime.now(UTC),
    )


def predict_trip_energy(
    session: Session,
    payload: BatteryPredictRequest,
) -> BatteryPredictResponse:
    vehicle = session.scalar(
        select(Vehicle)
        .options(joinedload(Vehicle.battery_spec))
        .where(Vehicle.id == payload.vehicle_id)
    )
    if not vehicle:
        raise AppError(code="VEHICLE_NOT_FOUND", message="Vehicle not found.", status_code=404)

    latest_measured = session.scalar(
        select(BatteryTelemetry)
        .where(
            BatteryTelemetry.vehicle_id == vehicle.id,
            BatteryTelemetry.measured_soh_pct.is_not(None),
        )
        .order_by(desc(BatteryTelemetry.recorded_at))
        .limit(1)
    )
    is_measured = latest_measured is not None
    measured_soh = latest_measured.measured_soh_pct if latest_measured else None
    effective_soh = measured_soh if measured_soh is not None else vehicle.soh_pct

    usable_kwh = vehicle.battery_spec.usable_capacity_kwh * (effective_soh / 100.0)
    available_kwh = usable_kwh * (vehicle.current_soc_pct / 100.0)

    meta = _load_model_metadata()
    if meta and MODEL_PATH.exists():
        model = joblib.load(MODEL_PATH)
        features = np.array(
            [
                [
                    payload.route_distance_km,
                    payload.payload_kg,
                    payload.temperature_c,
                    payload.avg_speed_kmh,
                    vehicle.current_soc_pct,
                ]
            ],
            dtype=float,
        )
        predicted_kwh = round(max(float(model.predict(features)[0]), 0.1), 2)
        model_version = meta["model_version"]
        data_source = "telemetry_ml_model"
        confidence = "medium" if (meta.get("test_mae_kwh") or 99) < 3.0 else "baseline"
        limitations = (
            "ML forecast based on chronological telemetry history; validate extreme routes "
            "against physical pack limits."
        )
    else:
        predicted_kwh = _baseline_energy_kwh(
            distance_km=payload.route_distance_km,
            efficiency_kwh_per_km=vehicle.battery_spec.efficiency_kwh_per_km,
            payload_kg=payload.payload_kg,
            payload_capacity_kg=vehicle.payload_capacity_kg,
            temperature_c=payload.temperature_c,
        )
        model_version = "baseline-v1.0"
        data_source = "deterministic_baseline"
        confidence = "baseline"
        limitations = (
            "Deterministic baseline using pack efficiency, payload factor, and temperature "
            "derating (no ML model trained yet)."
        )

    kwh_per_km_eff = predicted_kwh / max(payload.route_distance_km, 0.1)
    est_range_km = round(available_kwh / max(kwh_per_km_eff, 0.05), 1)
    post_trip_soc = (
        round(max(((available_kwh - predicted_kwh) / usable_kwh) * 100.0, 0.0), 1)
        if usable_kwh > 0
        else 0.0
    )
    feasible = post_trip_soc >= payload.reserve_soc_pct
    _, rec = _recommendation_for_vehicle(post_trip_soc, est_range_km, usable_kwh)
    if not feasible and not rec:
        rec = (
            f"Projected ending SoC ({post_trip_soc}%) breaches {payload.reserve_soc_pct}% reserve. "
            "Charge prior to departure."
        )

    return BatteryPredictResponse(
        vehicle_id=vehicle.id,
        registration=vehicle.registration or vehicle.fleet_code,
        model_version=model_version,
        data_source=data_source,
        confidence=confidence,  # type: ignore[arg-type]
        predicted_energy_kwh=predicted_kwh,
        estimated_range_km=est_range_km,
        starting_soc_pct=round(vehicle.current_soc_pct, 1),
        post_trip_soc_pct=post_trip_soc,
        is_soh_measured=is_measured,
        measured_soh_pct=round(measured_soh, 1) if measured_soh is not None else None,
        feasible_with_reserve=feasible,
        charging_recommendation=rec,
        limitations=limitations,
    )


def train_energy_model(session: Session) -> BatteryTrainResponse:
    rows = list(
        session.scalars(
            select(BatteryTelemetry)
            .where(
                BatteryTelemetry.energy_consumed_kwh.is_not(None),
                BatteryTelemetry.distance_km.is_not(None),
                BatteryTelemetry.distance_km > 0,
            )
            .order_by(BatteryTelemetry.recorded_at)
        ).all()
    )

    if len(rows) < MIN_ML_TRAINING_SAMPLES:
        return BatteryTrainResponse(
            status="insufficient_data",
            message=(
                f"Need at least {MIN_ML_TRAINING_SAMPLES} labeled telemetry records to train "
                f"XGBoost (found {len(rows)}). Keeping deterministic baseline active."
            ),
            model_info=get_active_model_info(session),
        )

    df = pd.DataFrame(
        [
            {
                "distance_km": float(r.distance_km or 0.0),
                "payload_kg": float(r.payload_kg or 0.0),
                "temperature_c": float(r.temperature_c if r.temperature_c is not None else 22.0),
                "avg_speed_kmh": float(r.avg_speed_kmh if r.avg_speed_kmh is not None else 35.0),
                "soc_pct": float(r.soc_pct),
                "energy_consumed_kwh": float(r.energy_consumed_kwh or 0.0),
            }
            for r in rows
        ]
    )

    # Strict chronological 70 / 15 / 15 split
    n = len(df)
    train_end = max(int(math.floor(n * 0.70)), 1)
    val_end = max(int(math.floor(n * 0.85)), train_end + 1)

    train_df = df.iloc[:train_end]
    val_df = df.iloc[train_end:val_end]
    test_df = df.iloc[val_end:]

    x_train = train_df[FEATURE_COLUMNS].to_numpy(dtype=float)
    y_train = train_df["energy_consumed_kwh"].to_numpy(dtype=float)
    x_val = val_df[FEATURE_COLUMNS].to_numpy(dtype=float)
    y_val = val_df["energy_consumed_kwh"].to_numpy(dtype=float)
    x_test = test_df[FEATURE_COLUMNS].to_numpy(dtype=float)
    y_test = test_df["energy_consumed_kwh"].to_numpy(dtype=float)

    model = XGBRegressor(
        n_estimators=80,
        max_depth=4,
        learning_rate=0.08,
        random_state=42,
        verbosity=0,
    )
    model.fit(x_train, y_train)

    val_pred = model.predict(x_val)
    test_pred = model.predict(x_test)

    val_mae = round(float(mean_absolute_error(y_val, val_pred)), 3)
    val_rmse = round(float(root_mean_squared_error(y_val, val_pred)), 3)
    test_mae = round(float(mean_absolute_error(y_test, test_pred)), 3)
    test_rmse = round(float(root_mean_squared_error(y_test, test_pred)), 3)

    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    trained_at = datetime.now(UTC).isoformat()
    model_version = f"xgboost-v1-{datetime.now(UTC).strftime('%Y%m%d%H%M')}"
    joblib.dump(model, MODEL_PATH)
    METADATA_PATH.write_text(
        json.dumps(
            {
                "model_version": model_version,
                "trained_at": trained_at,
                "sample_count": n,
                "train_count": len(train_df),
                "val_count": len(val_df),
                "test_count": len(test_df),
                "features": FEATURE_COLUMNS,
                "validation_mae_kwh": val_mae,
                "validation_rmse_kwh": val_rmse,
                "test_mae_kwh": test_mae,
                "test_rmse_kwh": test_rmse,
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    return BatteryTrainResponse(
        status="trained",
        message=(
            f"XGBoost trained on {len(train_df)} chronological rows "
            f"(val MAE={val_mae} kWh, test RMSE={test_rmse} kWh)."
        ),
        model_info=get_active_model_info(session),
    )
