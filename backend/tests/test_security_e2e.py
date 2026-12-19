import secrets
from collections.abc import Generator
from datetime import UTC, datetime
from pathlib import Path

import pytest
from app.core.config import Settings, get_settings
from app.core.security import hash_password, verify_password
from app.db.base import Base
from app.db.session import get_db
from app.main import create_app
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

DATA_DIR = Path(__file__).resolve().parent.parent.parent / "data"


@pytest.fixture
def e2e_client() -> Generator[TestClient, None, None]:
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    testing_session = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    app = create_app()

    test_secret = secrets.token_urlsafe(32)

    def override_get_db() -> Generator[Session, None, None]:
        session = testing_session()
        try:
            yield session
        finally:
            session.close()

    def override_settings() -> Settings:
        return Settings(
            jwt_secret_key=test_secret,
            rate_limit_per_minute=200,
        )

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_settings] = override_settings
    with TestClient(app) as client:
        yield client
    engine.dispose()


def test_argon2_hashing_and_jwt_auth_flow(e2e_client: TestClient) -> None:
    pw = "StrongPass!2026"
    hashed = hash_password(pw)
    assert hashed.startswith("$argon2")
    assert verify_password(pw, hashed) is True
    assert verify_password("wrong", hashed) is False

    # Unauthenticated /me rejected
    unauth = e2e_client.get("/api/v1/auth/me")
    assert unauth.status_code == 401
    assert unauth.headers["x-content-type-options"] == "nosniff"
    assert unauth.headers["x-frame-options"] == "DENY"
    assert unauth.headers["cache-control"] == "no-store"

    # Register & login
    reg = e2e_client.post(
        "/api/v1/auth/register",
        json={
            "email": "admin@voltroute-app.com",
            "full_name": "Fleet Admin",
            "password": pw,
            "role": "admin",
        },
    )
    assert reg.status_code == 201

    login = e2e_client.post(
        "/api/v1/auth/login",
        json={"email": "admin@voltroute-app.com", "password": pw},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]

    me = e2e_client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["role"] == "admin"

    # Bad password rejected
    bad = e2e_client.post(
        "/api/v1/auth/login",
        json={"email": "admin@voltroute-app.com", "password": "wrong-password"},
    )
    assert bad.status_code == 401


def test_full_end_to_end_voltroute_workflow(e2e_client: TestClient) -> None:
    # 1. Import vehicles & deliveries CSV
    v_csv = (DATA_DIR / "sample_vehicles.csv").read_bytes()
    d_csv = (DATA_DIR / "sample_deliveries.csv").read_bytes()
    assert (
        e2e_client.post(
            "/api/v1/vehicles/import/commit",
            files={"file": ("sample_vehicles.csv", v_csv, "text/csv")},
        ).json()["imported_count"]
        == 4
    )
    assert (
        e2e_client.post(
            "/api/v1/deliveries/import/commit",
            files={"file": ("sample_deliveries.csv", d_csv, "text/csv")},
        ).json()["imported_count"]
        == 3
    )

    vehicles = e2e_client.get("/api/v1/vehicles").json()["items"]
    v0 = vehicles[0]

    # 2. Estimate battery energy
    pred = e2e_client.post(
        "/api/v1/battery/predict",
        json={"vehicle_id": v0["id"], "route_distance_km": 25.0, "payload_kg": 300.0},
    )
    assert pred.status_code == 200
    assert pred.json()["predicted_energy_kwh"] > 0

    # 3. Allocate via OR-Tools CP-SAT & approve
    ref_time = datetime(2026, 12, 21, 7, 30, tzinfo=UTC)
    alloc = e2e_client.post(
        "/api/v1/allocation/optimize",
        json={"reference_time": ref_time.isoformat()},
    ).json()
    assert alloc["solver_status"] == "OPTIMAL"
    assert alloc["assigned_count"] >= 1

    approved = e2e_client.post(
        f"/api/v1/allocation/runs/{alloc['run_id']}/approve",
        json={"reviewer_note": "E2E approved"},
    )
    assert approved.status_code == 200
    assert approved.json()["approval_status"] == "approved"

    # 4. Route optimization (explicit fallback so test has zero external internet dependency)
    route_plan = e2e_client.post(
        "/api/v1/routing/optimize",
        json={"reference_time": ref_time.isoformat(), "allow_fallback_estimate": True},
    )
    assert route_plan.status_code == 200
    assert route_plan.json()["distance_source"] in ("osrm", "fallback_estimated_not_road")

    # 5. Add station & charger, then schedule charging
    st = e2e_client.post(
        "/api/v1/charging-stations",
        json={
            "station_code": "E2E-CHG-1",
            "name": "E2E Hub",
            "address": "Depot",
            "location": {"latitude": 12.9716, "longitude": 77.5946},
            "connector_types": "CCS2",
            "total_ports": 2,
            "available_ports": 2,
            "max_power_kw": 120.0,
            "station_power_capacity_kw": 240.0,
            "cost_per_kwh": 0.18,
        },
    ).json()
    e2e_client.post(
        f"/api/v1/charging-stations/{st['id']}/chargers",
        json={"charger_code": "E2E-P1", "connector_type": "CCS2", "max_power_kw": 120.0},
    )
    sched = e2e_client.post(
        "/api/v1/charging/schedule",
        json={"target_soc_pct": 85.0, "horizon_minutes": 240},
    )
    assert sched.status_code == 200

    # 6. SimPy simulation
    sim = e2e_client.post(
        "/api/v1/simulation/run",
        json={"scenario_type": "traffic_delay", "random_seed": 42, "horizon_minutes": 360},
    )
    assert sim.status_code == 200
    sim_id = sim.json()["run_id"]

    # 7. Analytics overview + CSV & PDF export
    analytics = e2e_client.get(f"/api/v1/analytics/overview?run_id={sim_id}")
    assert analytics.status_code == 200
    assert analytics.json()["has_data"] is True
    assert analytics.json()["comparison"] is not None

    pdf = e2e_client.get(f"/api/v1/analytics/export/pdf?run_id={sim_id}")
    assert pdf.status_code == 200
    assert pdf.content.startswith(b"%PDF-")
