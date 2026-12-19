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
def analytics_client() -> Generator[TestClient, None, None]:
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


def test_analytics_empty_state_has_no_fabricated_data(analytics_client: TestClient) -> None:
    res = analytics_client.get("/api/v1/analytics/overview")
    assert res.status_code == 200
    body = res.json()
    assert body["has_data"] is False
    assert body["kpis"]["fleet_utilization_pct"] is None
    assert body["kpis"]["delivery_punctuality_pct"] is None
    assert body["comparison"] is None
    assert len(body["metric_definitions"]) >= 5


def test_analytics_comparison_exports_and_access_control(analytics_client: TestClient) -> None:
    # Persist a reproducible simulation run first
    sim = analytics_client.post(
        "/api/v1/simulation/run",
        json={
            "scenario_type": "traffic_delay",
            "scenario_name": "Analytics Comparison Test",
            "random_seed": 7,
            "horizon_minutes": 360,
        },
    ).json()

    overview = analytics_client.get(f"/api/v1/analytics/overview?run_id={sim['run_id']}")
    assert overview.status_code == 200
    body = overview.json()
    assert body["has_data"] is True
    assert body["comparison"]["source_run_code"] == sim["run_code"]
    assert body["comparison"]["is_simulated"] is True
    assert len(body["comparison"]["items"]) == 5

    # CSV export allowed for analyst
    csv_res = analytics_client.get(
        f"/api/v1/analytics/export/csv?run_id={sim['run_id']}",
        headers={"X-User-Role": "analyst"},
    )
    assert csv_res.status_code == 200
    assert "text/csv" in csv_res.headers["content-type"]
    assert sim["run_code"] in csv_res.text

    # PDF export generates valid PDF bytes
    pdf_res = analytics_client.get(
        f"/api/v1/analytics/export/pdf?run_id={sim['run_id']}",
        headers={"X-User-Role": "admin"},
    )
    assert pdf_res.status_code == 200
    assert "application/pdf" in pdf_res.headers["content-type"]
    assert pdf_res.content.startswith(b"%PDF-")

    # Unauthorized viewer role rejected on exports
    denied = analytics_client.get(
        "/api/v1/analytics/export/pdf",
        headers={"X-User-Role": "viewer"},
    )
    assert denied.status_code == 403
    assert denied.json()["error"]["code"] == "FORBIDDEN_EXPORT"
