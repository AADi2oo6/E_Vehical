from collections.abc import Generator
from datetime import UTC, datetime, timedelta

import pytest
from app.db.base import Base
from app.db.session import get_db
from app.main import create_app
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool


@pytest.fixture
def alloc_client() -> Generator[TestClient, None, None]:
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


def _create_vehicle(
    client: TestClient,
    reg: str,
    *,
    soc_pct: float = 90.0,
    soh_pct: float = 98.0,
    payload_kg: float = 1200.0,
    battery_kwh: float = 75.0,
    consumption: float = 0.28,
    status: str = "available",
) -> dict:
    resp = client.post(
        "/api/v1/vehicles",
        json={
            "registration": reg,
            "model": "EDV-500",
            "battery_capacity_kwh": battery_kwh,
            "consumption_kwh_per_km": consumption,
            "soc_pct": soc_pct,
            "soh_pct": soh_pct,
            "payload_capacity_kg": payload_kg,
            "connector_type": "CCS2",
            "status": status,
            "current_location": {"latitude": 12.9716, "longitude": 77.5946},
        },
    )
    assert resp.status_code == 201
    return resp.json()


def _create_delivery(
    client: TestClient,
    ref: str,
    *,
    weight_kg: float = 200.0,
    dropoff_lat: float = 12.9900,
    dropoff_lon: float = 77.6400,
    earliest: datetime,
    latest: datetime,
    priority: str = "normal",
    service_time: int = 15,
) -> dict:
    resp = client.post(
        "/api/v1/deliveries",
        json={
            "reference_code": ref,
            "customer_name": f"Customer {ref}",
            "pickup_coordinates": {"latitude": 12.9716, "longitude": 77.5946},
            "dropoff_coordinates": {"latitude": dropoff_lat, "longitude": dropoff_lon},
            "package_weight_kg": weight_kg,
            "service_time_minutes": service_time,
            "earliest_delivery": earliest.isoformat(),
            "latest_delivery": latest.isoformat(),
            "priority": priority,
            "status": "pending",
        },
    )
    assert resp.status_code == 201
    return resp.json()


def test_allocation_excludes_infeasible_and_explains_reasons(alloc_client: TestClient) -> None:
    ref_time = datetime(2026, 12, 20, 8, 0, tzinfo=UTC)

    # Low battery vehicle (16% SoC with 15% reserve cannot complete trip)
    _create_vehicle(alloc_client, "EV-LOW-BATT", soc_pct=16.0, consumption=0.8)
    # Unavailable vehicle
    _create_vehicle(alloc_client, "EV-CHARGING", soc_pct=95.0, status="charging")
    # Healthy available vehicle with 500 kg payload cap
    good_veh = _create_vehicle(alloc_client, "EV-GOOD", soc_pct=90.0, payload_kg=500.0)

    # Feasible delivery
    d_ok = _create_delivery(
        alloc_client,
        "DEL-OK",
        weight_kg=250.0,
        earliest=ref_time,
        latest=ref_time + timedelta(hours=3),
    )
    # Overweight delivery (1000 kg > 500 kg on EV-GOOD)
    d_heavy = _create_delivery(
        alloc_client,
        "DEL-HEAVY",
        weight_kg=1000.0,
        earliest=ref_time,
        latest=ref_time + timedelta(hours=3),
    )
    # Impossible deadline (15 min service + travel > 5 min window)
    d_late = _create_delivery(
        alloc_client,
        "DEL-IMPOSSIBLE-DL",
        weight_kg=100.0,
        earliest=ref_time,
        latest=ref_time + timedelta(minutes=5),
        service_time=15,
    )

    resp = alloc_client.post(
        "/api/v1/allocation/optimize",
        json={
            "reference_time": ref_time.isoformat(),
            "weights": {
                "energy_weight": 1.0,
                "distance_weight": 1.0,
                "cost_weight": 1.0,
                "battery_reserve_pct": 15.0,
            },
        },
    )
    assert resp.status_code == 200
    run = resp.json()
    assert run["solver_status"] == "OPTIMAL"
    assert run["approval_status"] == "pending_review"
    assert run["assigned_count"] == 1
    assert run["unassigned_count"] == 2
    assert run["assignments"][0]["delivery_id"] == d_ok["id"]
    assert run["assignments"][0]["vehicle_id"] == good_veh["id"]
    assert run["assignments"][0]["estimated_energy_kwh"] > 0

    unassigned_by_id = {u["delivery_id"]: u for u in run["unassigned"]}
    assert any("Overweight" in r for r in unassigned_by_id[d_heavy["id"]]["reasons"])
    assert any("Insufficient battery" in r for r in unassigned_by_id[d_heavy["id"]]["reasons"])
    assert any("unavailable" in r.lower() for r in unassigned_by_id[d_heavy["id"]]["reasons"])
    assert any("Impossible deadline" in r for r in unassigned_by_id[d_late["id"]]["reasons"])

    # Delivery must remain pending until manager approves
    before_approve = alloc_client.get(f"/api/v1/deliveries/{d_ok['id']}").json()
    assert before_approve["status"] == "pending"

    # Manager approves run -> activates assignment
    approved = alloc_client.post(
        f"/api/v1/allocation/runs/{run['run_id']}/approve",
        json={"reviewer_note": "Verified by dispatcher"},
    )
    assert approved.status_code == 200
    assert approved.json()["approval_status"] == "approved"

    after_approve = alloc_client.get(f"/api/v1/deliveries/{d_ok['id']}").json()
    assert after_approve["status"] == "assigned"
    assert after_approve["assigned_vehicle_id"] == good_veh["id"]

    # Double approval rejected
    dup = alloc_client.post(f"/api/v1/allocation/runs/{run['run_id']}/approve", json={})
    assert dup.status_code == 409


def test_allocation_reject_leaves_deliveries_pending(alloc_client: TestClient) -> None:
    ref_time = datetime(2026, 12, 20, 8, 0, tzinfo=UTC)
    _create_vehicle(alloc_client, "EV-REJ-1", soc_pct=90.0)
    d1 = _create_delivery(
        alloc_client,
        "DEL-REJ-1",
        earliest=ref_time,
        latest=ref_time + timedelta(hours=4),
    )
    run = alloc_client.post(
        "/api/v1/allocation/optimize",
        json={"reference_time": ref_time.isoformat()},
    ).json()
    assert run["assigned_count"] == 1

    rej = alloc_client.post(
        f"/api/v1/allocation/runs/{run['run_id']}/reject",
        json={"reviewer_note": "Waiting for higher SoC vehicle"},
    )
    assert rej.status_code == 200
    assert rej.json()["approval_status"] == "rejected"

    after = alloc_client.get(f"/api/v1/deliveries/{d1['id']}").json()
    assert after["status"] == "pending"
    assert after["assigned_vehicle_id"] is None
