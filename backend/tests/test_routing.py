from collections.abc import Generator
from datetime import UTC, datetime, timedelta
from unittest.mock import patch

import pytest
from app.core.errors import AppError
from app.db.base import Base
from app.db.session import get_db
from app.main import create_app
from app.services.osrm_client import MatrixResult, RouteGeometryResult, clear_osrm_cache
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool


@pytest.fixture
def route_client() -> Generator[TestClient, None, None]:
    clear_osrm_cache()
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


def _seed_vehicle(
    client: TestClient,
    reg: str,
    *,
    soc_pct: float = 90.0,
    payload_kg: float = 1000.0,
    consumption: float = 0.25,
) -> dict:
    return client.post(
        "/api/v1/vehicles",
        json={
            "registration": reg,
            "model": "EDV-500",
            "battery_capacity_kwh": 80.0,
            "consumption_kwh_per_km": consumption,
            "soc_pct": soc_pct,
            "soh_pct": 100.0,
            "payload_capacity_kg": payload_kg,
            "connector_type": "CCS2",
            "status": "available",
            "current_location": {"latitude": 12.9716, "longitude": 77.5946},
        },
    ).json()


def _seed_delivery(
    client: TestClient,
    ref: str,
    *,
    weight_kg: float = 200.0,
    earliest: datetime,
    latest: datetime,
    status: str = "pending",
    assigned_vehicle_id: str | None = None,
) -> dict:
    return client.post(
        "/api/v1/deliveries",
        json={
            "reference_code": ref,
            "customer_name": f"Cust {ref}",
            "pickup_coordinates": {"latitude": 12.9750, "longitude": 77.6000},
            "dropoff_coordinates": {"latitude": 12.9900, "longitude": 77.6300},
            "package_weight_kg": weight_kg,
            "service_time_minutes": 10,
            "earliest_delivery": earliest.isoformat(),
            "latest_delivery": latest.isoformat(),
            "priority": "normal",
            "status": status,
            "assigned_vehicle_id": assigned_vehicle_id,
        },
    ).json()


def test_routing_osrm_success_and_pickup_before_dropoff(route_client: TestClient) -> None:
    ref_time = datetime(2026, 12, 20, 8, 0, tzinfo=UTC)
    v1 = _seed_vehicle(route_client, "EV-RTE-1", soc_pct=90.0)
    d1 = _seed_delivery(
        route_client,
        "DEL-RTE-1",
        earliest=ref_time,
        latest=ref_time + timedelta(hours=3),
    )

    mock_matrix = MatrixResult(
        distances_m=[
            [0.0, 2000.0, 5000.0],
            [2000.0, 0.0, 3500.0],
            [5000.0, 3500.0, 0.0],
        ],
        durations_s=[
            [0.0, 240.0, 600.0],
            [240.0, 0.0, 420.0],
            [600.0, 420.0, 0.0],
        ],
        source="osrm",
    )
    mock_geom = RouteGeometryResult(
        coordinates=[
            [77.5946, 12.9716],
            [77.6000, 12.9750],
            [77.6300, 12.9900],
            [77.5946, 12.9716],
        ],
        distance_m=10500.0,
        duration_s=1260.0,
        source="osrm",
    )

    with (
        patch("app.services.routing_service.fetch_osrm_matrix", return_value=mock_matrix),
        patch("app.services.routing_service.fetch_osrm_route_geometry", return_value=mock_geom),
    ):
        resp = route_client.post(
            "/api/v1/routing/optimize",
            json={"reference_time": ref_time.isoformat(), "battery_reserve_pct": 15.0},
        )

    assert resp.status_code == 200
    plan = resp.json()
    assert plan["distance_source"] == "osrm"
    assert plan["served_deliveries_count"] == 1
    assert plan["unserved_deliveries_count"] == 0
    assert plan["routes"][0]["vehicle_id"] == v1["id"]
    stop_types = [s["stop_type"] for s in plan["routes"][0]["stops"]]
    assert stop_types == ["depot_start", "pickup", "dropoff", "depot_end"]
    assert plan["routes"][0]["stops"][1]["delivery_id"] == d1["id"]
    assert plan["routes"][0]["geometry_source"] == "osrm"

    # Detail retrieval
    detail = route_client.get(f"/api/v1/routing/plans/{plan['plan_id']}")
    assert detail.status_code == 200
    assert detail.json()["plan_code"] == plan["plan_code"]


def test_routing_osrm_failure_strict_vs_explicit_fallback(route_client: TestClient) -> None:
    ref_time = datetime(2026, 12, 20, 8, 0, tzinfo=UTC)
    _seed_vehicle(route_client, "EV-FB-1", soc_pct=90.0)
    _seed_delivery(
        route_client,
        "DEL-FB-1",
        earliest=ref_time,
        latest=ref_time + timedelta(hours=3),
    )

    with patch(
        "app.services.routing_service.fetch_osrm_matrix",
        side_effect=AppError("ROUTING_SERVICE_UNAVAILABLE", "OSRM down", 503),
    ):
        strict = route_client.post(
            "/api/v1/routing/optimize",
            json={"reference_time": ref_time.isoformat(), "allow_fallback_estimate": False},
        )
        assert strict.status_code == 503

        fallback = route_client.post(
            "/api/v1/routing/optimize",
            json={"reference_time": ref_time.isoformat(), "allow_fallback_estimate": True},
        )
        assert fallback.status_code == 200
        body = fallback.json()
        assert body["distance_source"] == "fallback_estimated_not_road"
        assert body["fallback_warning"] is not None


def test_routing_handles_disconnected_capacity_low_batt_and_conflicts(
    route_client: TestClient,
) -> None:
    ref_time = datetime(2026, 12, 20, 8, 0, tzinfo=UTC)
    v_low = _seed_vehicle(route_client, "EV-TINY", soc_pct=16.0, payload_kg=100.0, consumption=1.0)
    _seed_delivery(
        route_client,
        "DEL-OVER-CAP",
        weight_kg=500.0,
        earliest=ref_time,
        latest=ref_time + timedelta(hours=3),
        status="assigned",
        assigned_vehicle_id=v_low["id"],
    )
    _seed_delivery(
        route_client,
        "DEL-EXPIRED",
        weight_kg=50.0,
        earliest=ref_time - timedelta(hours=3),
        latest=ref_time - timedelta(hours=1),
    )

    # Disconnected matrix entries (None)
    disconnected = MatrixResult(
        distances_m=[[None] * 5 for _ in range(5)],
        durations_s=[[None] * 5 for _ in range(5)],
        source="osrm",
    )
    for i in range(5):
        disconnected.distances_m[i][i] = 0.0
        disconnected.durations_s[i][i] = 0.0

    with patch("app.services.routing_service.fetch_osrm_matrix", return_value=disconnected):
        resp = route_client.post(
            "/api/v1/routing/optimize",
            json={"reference_time": ref_time.isoformat(), "battery_reserve_pct": 15.0},
        )

    assert resp.status_code == 200
    plan = resp.json()
    assert plan["served_deliveries_count"] == 0
    assert plan["unserved_deliveries_count"] == 2
    assert len(plan["revalidation_conflicts"]) == 1
    by_ref = {u["delivery_reference"]: u["reasons"] for u in plan["unserved"]}
    assert any("Disconnected" in r for r in by_ref["DEL-OVER-CAP"])
    assert any("Capacity violation" in r for r in by_ref["DEL-OVER-CAP"])
    assert any("deadline passed" in r for r in by_ref["DEL-EXPIRED"])
