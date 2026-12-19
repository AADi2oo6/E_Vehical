from collections.abc import Generator
from datetime import UTC, datetime, timedelta

import pytest
from app.db.base import Base
from app.db.session import get_db
from app.main import create_app
from app.services import battery_service
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool


@pytest.fixture
def bat_client(tmp_path, monkeypatch) -> Generator[TestClient, None, None]:
    # Isolate model artifacts in pytest tmp_path
    monkeypatch.setattr(battery_service, "ARTIFACTS_DIR", tmp_path)
    monkeypatch.setattr(battery_service, "MODEL_PATH", tmp_path / "model.joblib")
    monkeypatch.setattr(battery_service, "METADATA_PATH", tmp_path / "model.meta.json")

    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    testing_session = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    app = create_app()

    def override_get_db() -> Generator[Session, None, None]:
        session = testing_session()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        yield client
    engine.dispose()


def _create_vehicle(client: TestClient, reg: str, soc_pct: float = 80.0) -> dict:
    resp = client.post(
        "/api/v1/vehicles",
        json={
            "registration": reg,
            "model": "EDV-500",
            "battery_capacity_kwh": 75.0,
            "consumption_kwh_per_km": 0.28,
            "soc_pct": soc_pct,
            "soh_pct": 98.0,
            "payload_capacity_kg": 1200.0,
            "connector_type": "CCS2",
            "status": "available",
        },
    )
    assert resp.status_code == 201
    return resp.json()


def test_empty_telemetry_and_baseline_forecast(bat_client: TestClient) -> None:
    overview = bat_client.get("/api/v1/battery/overview")
    assert overview.status_code == 200
    body = overview.json()
    assert body["telemetry_record_count"] == 0
    assert body["active_model"]["model_type"] == "deterministic_baseline"

    trends = bat_client.get("/api/v1/battery/trends")
    assert trends.status_code == 200
    assert trends.json()["has_data"] is False

    # Training with 0 records stays on baseline
    train = bat_client.post("/api/v1/battery/train")
    assert train.status_code == 200
    assert train.json()["status"] == "insufficient_data"
    assert train.json()["model_info"]["model_type"] == "deterministic_baseline"


def test_invalid_telemetry_and_low_battery_alerts(bat_client: TestClient) -> None:
    low_veh = _create_vehicle(bat_client, "EV-LOW-BAT", soc_pct=14.0)

    # Reject SoC > 100
    bad_soc = bat_client.post(
        "/api/v1/battery/telemetry",
        json={
            "vehicle_id": low_veh["id"],
            "recorded_at": "2026-12-20T08:00:00Z",
            "soc_pct": 110.0,
        },
    )
    assert bad_soc.status_code == 422

    # Reject naive timestamp
    bad_tz = bat_client.post(
        "/api/v1/battery/telemetry",
        json={
            "vehicle_id": low_veh["id"],
            "recorded_at": "2026-12-20T08:00:00",
            "soc_pct": 14.0,
        },
    )
    assert bad_tz.status_code == 422

    # Check low battery alert & charging recommendation
    overview = bat_client.get("/api/v1/battery/overview").json()
    assert overview["low_range_alerts_count"] == 1
    assert overview["alerts"][0]["severity"] == "critical"
    assert overview["vehicles"][0]["is_soh_measured"] is False

    # Forecast flags reserve breach
    pred = bat_client.post(
        "/api/v1/battery/predict",
        json={
            "vehicle_id": low_veh["id"],
            "route_distance_km": 20.0,
            "payload_kg": 200.0,
            "temperature_c": 5.0,
            "reserve_soc_pct": 15.0,
        },
    ).json()
    assert pred["feasible_with_reserve"] is False
    assert pred["charging_recommendation"] is not None
    assert pred["is_soh_measured"] is False


def test_chronological_ml_training_with_adequate_data(bat_client: TestClient) -> None:
    veh = _create_vehicle(bat_client, "EV-ML-1", soc_pct=85.0)
    base_ts = datetime(2026, 11, 1, 8, 0, tzinfo=UTC)

    for i in range(35):
        dist = 15.0 + (i % 10) * 3.5
        payload = 100.0 + (i % 5) * 150.0
        temp = 15.0 + (i % 7) * 3.0
        energy = round(dist * 0.28 * (1.0 + payload / 5000.0), 2)
        res = bat_client.post(
            "/api/v1/battery/telemetry",
            json={
                "vehicle_id": veh["id"],
                "recorded_at": (base_ts + timedelta(days=i)).isoformat(),
                "soc_pct": 85.0 - (i % 20),
                "measured_soh_pct": 97.5 if i == 34 else None,
                "temperature_c": temp,
                "energy_consumed_kwh": energy,
                "distance_km": dist,
                "payload_kg": payload,
                "avg_speed_kmh": 35.0,
                "charging_cycles": 100 + i,
            },
        )
        assert res.status_code == 201

    train = bat_client.post("/api/v1/battery/train")
    assert train.status_code == 200
    body = train.json()
    assert body["status"] == "trained"
    assert body["model_info"]["model_type"] == "xgboost_ml"
    assert body["model_info"]["test_mae_kwh"] is not None
    assert body["model_info"]["test_rmse_kwh"] is not None

    # Prediction now uses ML model and exposes measured SoH honestly
    pred = bat_client.post(
        "/api/v1/battery/predict",
        json={
            "vehicle_id": veh["id"],
            "route_distance_km": 30.0,
            "payload_kg": 300.0,
            "temperature_c": 22.0,
        },
    ).json()
    assert pred["data_source"] == "telemetry_ml_model"
    assert pred["is_soh_measured"] is True
    assert pred["measured_soh_pct"] == 97.5
