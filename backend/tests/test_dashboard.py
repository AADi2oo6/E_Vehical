from collections.abc import Generator

import pytest
from app.core.errors import AppError
from app.db.base import Base
from app.db.session import get_db
from app.main import create_app
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool


@pytest.fixture
def db_session() -> Generator[Session, None, None]:
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    testing_session = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    session = testing_session()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


@pytest.fixture
def dashboard_client(db_session: Session) -> TestClient:
    app = create_app()

    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    @app.get("/api/v1/_test-error")
    def trigger_app_error() -> None:
        raise AppError(code="SAMPLE_ERROR", message="Sample domain error", status_code=400)

    return TestClient(app)


def test_dashboard_empty_database_returns_clean_zeros(dashboard_client: TestClient) -> None:
    res = dashboard_client.get("/api/v1/dashboard/summary")
    assert res.status_code == 200
    body = res.json()
    assert body["has_data"] is False
    assert body["kpis"]["total_vehicles"] == 0
    assert body["kpis"]["charger_utilization_pct"] == 0.0
    assert body["is_simulated"] is False

    trends = dashboard_client.get("/api/v1/dashboard/energy-trends")
    assert trends.status_code == 200
    assert trends.json()["has_data"] is False
    assert trends.json()["points"] == []

    alerts = dashboard_client.get("/api/v1/dashboard/alerts")
    assert alerts.status_code == 200
    assert alerts.json()["total"] == 0


def test_dashboard_seed_demo_and_aggregations(dashboard_client: TestClient) -> None:
    seed = dashboard_client.post("/api/v1/dashboard/seed-demo")
    assert seed.status_code == 200
    seed_body = seed.json()
    assert seed_body["status"] == "seeded"
    assert seed_body["is_demo_data"] is True
    assert seed_body["vehicles_created"] == 6
    assert seed_body["deliveries_created"] == 6

    # Idempotency check
    seed_again = dashboard_client.post("/api/v1/dashboard/seed-demo")
    assert seed_again.status_code == 200
    assert seed_again.json()["status"] == "already_populated"

    # Summary KPIs
    summary = dashboard_client.get("/api/v1/dashboard/summary").json()
    assert summary["has_data"] is True
    kpis = summary["kpis"]
    assert kpis["total_vehicles"] == 6
    assert kpis["available_vehicles"] == 2
    assert kpis["charging_vehicles"] == 2
    assert kpis["active_deliveries"] == 2
    assert kpis["completed_deliveries"] == 3
    assert kpis["low_battery_alerts"] == 2
    assert kpis["total_energy_kwh"] > 0
    assert kpis["charger_utilization_pct"] == 50.0  # 7 occupied / 14 total ports

    # Depot filter
    north = dashboard_client.get("/api/v1/dashboard/summary?depot=North+Hub+Depot").json()
    assert north["kpis"]["total_vehicles"] == 3

    # Energy trends
    trends = dashboard_client.get("/api/v1/dashboard/energy-trends").json()
    assert trends["has_data"] is True
    assert len(trends["points"]) >= 1
    assert all(p["is_estimated"] is True for p in trends["points"])

    # Battery distribution
    dist = dashboard_client.get("/api/v1/dashboard/battery-distribution").json()
    assert dist["total_vehicles"] == 6
    assert sum(b["count"] for b in dist["buckets"]) == 6
    assert dist["average_soc_pct"] is not None

    # Delivery status breakdown
    deliv = dashboard_client.get("/api/v1/dashboard/delivery-status").json()
    assert deliv["total_deliveries"] == 6

    # Vehicle activity table
    activity = dashboard_client.get("/api/v1/dashboard/activity?limit=3&offset=0").json()
    assert activity["total"] == 6
    assert len(activity["items"]) == 3

    # Alerts
    alerts = dashboard_client.get("/api/v1/dashboard/alerts").json()
    assert alerts["total"] >= 3
    assert any(a["severity"] == "critical" for a in alerts["items"])
