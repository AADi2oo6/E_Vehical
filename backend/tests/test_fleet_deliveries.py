from collections.abc import Generator
from pathlib import Path

import pytest
from app.db.base import Base
from app.db.session import get_db
from app.main import create_app
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

DATA_DIR = Path(__file__).resolve().parent.parent.parent / "data"


@pytest.fixture
def api_client() -> Generator[TestClient, None, None]:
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


def test_vehicle_crud_and_validation(api_client: TestClient) -> None:
    # Reject SoC > 100
    bad = api_client.post(
        "/api/v1/vehicles",
        json={
            "registration": "BAD-001",
            "model": "EDV-500",
            "battery_capacity_kwh": 75.0,
            "consumption_kwh_per_km": 0.28,
            "soc_pct": 120.0,
            "soh_pct": 98.0,
            "payload_capacity_kg": 1200.0,
            "connector_type": "CCS2",
            "status": "available",
        },
    )
    assert bad.status_code == 422

    # Create valid vehicle with WGS84 coordinates
    created = api_client.post(
        "/api/v1/vehicles",
        json={
            "registration": "ka-01-ev-9001",
            "make": "Rivian",
            "model": "EDV-500",
            "battery_capacity_kwh": 75.0,
            "consumption_kwh_per_km": 0.28,
            "soc_pct": 85.0,
            "soh_pct": 98.5,
            "payload_capacity_kg": 1200.0,
            "connector_type": "CCS2",
            "depot_name": "North Hub",
            "status": "available",
            "current_location": {"latitude": 12.9716, "longitude": 77.5946},
        },
    )
    assert created.status_code == 201
    veh = created.json()
    assert veh["registration"] == "KA-01-EV-9001"
    assert veh["current_location"]["latitude"] == 12.9716

    # Update vehicle
    patched = api_client.patch(
        f"/api/v1/vehicles/{veh['id']}",
        json={"soc_pct": 72.5, "status": "charging"},
    )
    assert patched.status_code == 200
    assert patched.json()["soc_pct"] == 72.5
    assert patched.json()["status"] == "charging"

    # Search, sort, paginate
    listed = api_client.get("/api/v1/vehicles?search=9001&sort_by=soc_pct&sort_order=asc")
    assert listed.status_code == 200
    assert listed.json()["total"] == 1


def test_delivery_validation_and_active_assignment_protection(api_client: TestClient) -> None:
    veh = api_client.post(
        "/api/v1/vehicles",
        json={
            "registration": "KA-01-EV-9002",
            "model": "E-Transit",
            "battery_capacity_kwh": 110.0,
            "consumption_kwh_per_km": 0.34,
            "soc_pct": 80.0,
            "soh_pct": 99.0,
            "payload_capacity_kg": 1500.0,
            "connector_type": "CCS2",
            "status": "available",
        },
    ).json()

    # Reject naive (non-timezone-aware) timestamps
    naive = api_client.post(
        "/api/v1/deliveries",
        json={
            "reference_code": "DEL-NAIVE",
            "customer_name": "Test",
            "pickup_coordinates": {"latitude": 12.97, "longitude": 77.59},
            "dropoff_coordinates": {"latitude": 12.98, "longitude": 77.64},
            "package_weight_kg": 100.0,
            "service_time_minutes": 15,
            "earliest_delivery": "2026-12-21T09:00:00",
            "latest_delivery": "2026-12-21T12:00:00",
            "priority": "normal",
            "status": "pending",
        },
    )
    assert naive.status_code == 422

    # Create active assigned delivery
    deliv = api_client.post(
        "/api/v1/deliveries",
        json={
            "reference_code": "DEL-ACT-1",
            "customer_name": "AeroMed",
            "pickup_coordinates": {"latitude": 12.97, "longitude": 77.59},
            "dropoff_coordinates": {"latitude": 12.98, "longitude": 77.64},
            "package_weight_kg": 220.0,
            "service_time_minutes": 20,
            "earliest_delivery": "2026-12-21T09:00:00Z",
            "latest_delivery": "2026-12-21T12:00:00Z",
            "priority": "high",
            "status": "assigned",
            "assigned_vehicle_id": veh["id"],
        },
    )
    assert deliv.status_code == 201
    deliv_id = deliv.json()["id"]

    # Deleting vehicle with active delivery must be blocked (409)
    del_veh = api_client.delete(f"/api/v1/vehicles/{veh['id']}")
    assert del_veh.status_code == 409
    assert del_veh.json()["error"]["code"] == "ACTIVE_ASSIGNMENT_CONFLICT"

    # Deleting active delivery must be blocked (409)
    del_active = api_client.delete(f"/api/v1/deliveries/{deliv_id}")
    assert del_active.status_code == 409
    assert del_active.json()["error"]["code"] == "ACTIVE_ASSIGNMENT_CONFLICT"

    # Completing delivery allows safe deletion afterwards
    api_client.patch(f"/api/v1/deliveries/{deliv_id}", json={"status": "delivered"})
    assert api_client.delete(f"/api/v1/deliveries/{deliv_id}").status_code == 204
    assert api_client.delete(f"/api/v1/vehicles/{veh['id']}").status_code == 204


def test_csv_import_preview_commit_and_deduplication(api_client: TestClient) -> None:
    vehicles_csv = (DATA_DIR / "sample_vehicles.csv").read_bytes()
    preview = api_client.post(
        "/api/v1/vehicles/import/preview",
        files={"file": ("sample_vehicles.csv", vehicles_csv, "text/csv")},
    )
    assert preview.status_code == 200
    assert preview.json()["valid_rows"] == 4
    assert preview.json()["invalid_rows"] == 0

    commit = api_client.post(
        "/api/v1/vehicles/import/commit",
        files={"file": ("sample_vehicles.csv", vehicles_csv, "text/csv")},
    )
    assert commit.status_code == 200
    assert commit.json()["imported_count"] == 4

    # Second commit deduplicates all 4 rows
    recommit = api_client.post(
        "/api/v1/vehicles/import/commit",
        files={"file": ("sample_vehicles.csv", vehicles_csv, "text/csv")},
    )
    assert recommit.status_code == 200
    assert recommit.json()["imported_count"] == 0
    assert recommit.json()["skipped_duplicates"] == 4

    deliveries_csv = (DATA_DIR / "sample_deliveries.csv").read_bytes()
    d_commit = api_client.post(
        "/api/v1/deliveries/import/commit",
        files={"file": ("sample_deliveries.csv", deliveries_csv, "text/csv")},
    )
    assert d_commit.status_code == 200
    assert d_commit.json()["imported_count"] == 3
