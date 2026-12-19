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
def chg_client() -> Generator[TestClient, None, None]:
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


def _mk_vehicle(client: TestClient, reg: str, soc: float, connector: str = "CCS2") -> dict:
    return client.post(
        "/api/v1/vehicles",
        json={
            "registration": reg,
            "model": "EDV-500",
            "battery_capacity_kwh": 75.0,
            "consumption_kwh_per_km": 0.28,
            "soc_pct": soc,
            "soh_pct": 100.0,
            "payload_capacity_kg": 1200.0,
            "connector_type": connector,
            "status": "available",
        },
    ).json()


def _mk_station_with_charger(
    client: TestClient,
    code: str,
    charger_code: str,
    *,
    connector: str = "CCS2",
    power_kw: float = 100.0,
    station_cap_kw: float = 300.0,
    status: str = "operational",
) -> tuple[dict, dict]:
    st = client.post(
        "/api/v1/charging-stations",
        json={
            "station_code": code,
            "name": f"Station {code}",
            "address": "Depot Rd",
            "location": {"latitude": 12.9716, "longitude": 77.5946},
            "connector_types": connector,
            "total_ports": 2,
            "available_ports": 2,
            "max_power_kw": power_kw,
            "station_power_capacity_kw": station_cap_kw,
            "cost_per_kwh": 0.20,
            "status": status,
        },
    ).json()
    ch = client.post(
        f"/api/v1/charging-stations/{st['id']}/chargers",
        json={
            "charger_code": charger_code,
            "connector_type": connector,
            "max_power_kw": power_kw,
            "is_available": True,
        },
    ).json()
    return st, ch


def test_reservation_conflict_connector_and_unavailable_station(chg_client: TestClient) -> None:
    v1 = _mk_vehicle(chg_client, "EV-CHG-1", soc=30.0, connector="CCS2")
    v_nacs = _mk_vehicle(chg_client, "EV-NACS", soc=30.0, connector="NACS")
    _, ch_ok = _mk_station_with_charger(chg_client, "ST-OK", "C-1", connector="CCS2")
    _, ch_off = _mk_station_with_charger(chg_client, "ST-OFF", "C-OFF", status="offline")

    start = datetime(2026, 12, 20, 10, 0, tzinfo=UTC)
    end = start + timedelta(hours=1)

    # Valid reservation succeeds
    r1 = chg_client.post(
        "/api/v1/charging/reservations",
        json={
            "charger_id": ch_ok["id"],
            "vehicle_id": v1["id"],
            "start_time": start.isoformat(),
            "end_time": end.isoformat(),
            "energy_kwh": 35.0,
        },
    )
    assert r1.status_code == 201

    # Overlapping reservation blocked (409)
    r_dup = chg_client.post(
        "/api/v1/charging/reservations",
        json={
            "charger_id": ch_ok["id"],
            "vehicle_id": v1["id"],
            "start_time": (start + timedelta(minutes=30)).isoformat(),
            "end_time": (end + timedelta(minutes=30)).isoformat(),
            "energy_kwh": 20.0,
        },
    )
    assert r_dup.status_code == 409
    assert r_dup.json()["error"]["code"] == "RESERVATION_TIME_CONFLICT"

    # Incompatible connector blocked (409)
    r_conn = chg_client.post(
        "/api/v1/charging/reservations",
        json={
            "charger_id": ch_ok["id"],
            "vehicle_id": v_nacs["id"],
            "start_time": (end + timedelta(hours=1)).isoformat(),
            "end_time": (end + timedelta(hours=2)).isoformat(),
            "energy_kwh": 25.0,
        },
    )
    assert r_conn.status_code == 409
    assert r_conn.json()["error"]["code"] == "INCOMPATIBLE_CONNECTOR"

    # Offline station blocked (409)
    r_off = chg_client.post(
        "/api/v1/charging/reservations",
        json={
            "charger_id": ch_off["id"],
            "vehicle_id": v1["id"],
            "start_time": start.isoformat(),
            "end_time": end.isoformat(),
            "energy_kwh": 25.0,
        },
    )
    assert r_off.status_code == 409
    assert r_off.json()["error"]["code"] == "STATION_UNAVAILABLE"


def test_cp_sat_scheduler_exclusivity_and_insufficient_time(chg_client: TestClient) -> None:
    v1 = _mk_vehicle(chg_client, "EV-SCHED-1", soc=40.0, connector="CCS2")
    v2 = _mk_vehicle(chg_client, "EV-SCHED-2", soc=40.0, connector="CCS2")
    _mk_station_with_charger(chg_client, "ST-S1", "CS-1", connector="CCS2", power_kw=100.0)

    ref_time = datetime(2026, 12, 20, 8, 0, tzinfo=UTC)

    # Piecewise duration check (to 100% takes longer per % above 80%)
    est80 = chg_client.post(
        "/api/v1/charging/estimate-duration",
        json={"vehicle_id": v1["id"], "target_soc_pct": 80.0, "charger_power_kw": 100.0},
    ).json()
    est100 = chg_client.post(
        "/api/v1/charging/estimate-duration",
        json={"vehicle_id": v1["id"], "target_soc_pct": 100.0, "charger_power_kw": 100.0},
    ).json()
    assert est100["estimated_minutes"] > est80["estimated_minutes"]

    # Both vehicles share 1 charger -> CP-SAT must stagger them (zero overlap!)
    sched = chg_client.post(
        "/api/v1/charging/schedule",
        json={
            "vehicle_ids": [v1["id"], v2["id"]],
            "target_soc_pct": 80.0,
            "horizon_minutes": 180,
            "slot_minutes": 15,
            "reference_time": ref_time.isoformat(),
        },
    ).json()
    assert sched["solver_status"] == "OPTIMAL"
    assert sched["scheduled_count"] == 2
    s_sorted = sorted(sched["scheduled"], key=lambda s: s["start_time"])
    assert s_sorted[0]["end_time"] <= s_sorted[1]["start_time"]

    # Insufficient horizon (30 min is too short for 40%->100%)
    short = chg_client.post(
        "/api/v1/charging/schedule",
        json={
            "vehicle_ids": [v1["id"]],
            "target_soc_pct": 100.0,
            "horizon_minutes": 30,
            "slot_minutes": 15,
            "reference_time": ref_time.isoformat(),
        },
    ).json()
    assert short["scheduled_count"] == 0
    assert short["unscheduled_count"] == 1
    assert any("Insufficient charging time" in r for r in short["unscheduled"][0]["reasons"])
