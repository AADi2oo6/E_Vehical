from collections.abc import Generator

import pytest
from app.db.base import Base
from app.db.session import get_db
from app.main import create_app
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool


@pytest.fixture
def sim_client() -> Generator[TestClient, None, None]:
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


def test_simulation_reproducibility_energy_conservation_and_ordering(
    sim_client: TestClient,
) -> None:
    payload = {
        "scenario_type": "traffic_delay",
        "scenario_name": "Repro Test",
        "random_seed": 123,
        "horizon_minutes": 360,
        "traffic_delay_multiplier": 1.5,
    }
    r1 = sim_client.post("/api/v1/simulation/run", json=payload)
    r2 = sim_client.post("/api/v1/simulation/run", json=payload)
    assert r1.status_code == 200 and r2.status_code == 200
    b1, b2 = r1.json(), r2.json()

    # Exact reproducibility for same random seed
    assert b1["baseline_kpis"] == b2["baseline_kpis"]
    assert b1["optimized_kpis"] == b2["optimized_kpis"]
    assert b1["is_simulated"] is True

    # Energy conservation check
    assert b1["baseline_kpis"]["energy_balance_error_kwh"] < 0.05
    assert b1["optimized_kpis"]["energy_balance_error_kwh"] < 0.05

    # Strict chronological event ordering & simulated label
    mins = [e["sim_minute"] for e in b1["events"]]
    assert mins == sorted(mins)
    assert all(e["is_simulated"] is True for e in b1["events"])
    assert all(f["is_simulated"] is True for f in b1["frames"])


@pytest.mark.parametrize(
    "scenario",
    [
        "traffic_delay",
        "urgent_delivery",
        "charger_outage",
        "low_battery",
        "peak_charging_demand",
        "fleet_size_change",
    ],
)
def test_all_simulation_scenarios_execute_and_persist(
    sim_client: TestClient,
    scenario: str,
) -> None:
    res = sim_client.post(
        "/api/v1/simulation/run",
        json={
            "scenario_type": scenario,
            "scenario_name": f"Test {scenario}",
            "random_seed": 42,
            "horizon_minutes": 300,
            "fleet_size_delta": 1 if scenario == "fleet_size_change" else 0,
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["scenario_type"] == scenario
    assert body["is_simulated"] is True

    listed = sim_client.get("/api/v1/simulation/runs")
    assert listed.status_code == 200
    assert listed.json()["total"] >= 1
