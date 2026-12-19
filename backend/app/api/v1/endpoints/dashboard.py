from datetime import datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.vehicle import VehicleStatus
from app.schemas.dashboard import (
    BatteryDistributionResponse,
    DashboardAlertsResponse,
    DashboardSummaryResponse,
    DeliveryStatusResponse,
    DemoSeedResponse,
    EnergyTrendsResponse,
    VehicleActivityResponse,
)
from app.services.dashboard_service import (
    get_battery_distribution,
    get_dashboard_alerts,
    get_dashboard_summary,
    get_delivery_status_breakdown,
    get_energy_trends,
    get_vehicle_activity,
    seed_demo_data,
)

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/summary", response_model=DashboardSummaryResponse, summary="Dashboard KPI summary")
def dashboard_summary(
    date_from: datetime | None = Query(default=None),
    date_to: datetime | None = Query(default=None),
    depot: str | None = Query(default=None),
    status: VehicleStatus | None = Query(default=None),
    db: Session = Depends(get_db),
) -> DashboardSummaryResponse:
    return get_dashboard_summary(
        session=db,
        date_from=date_from,
        date_to=date_to,
        depot=depot,
        status=status,
    )


@router.get(
    "/energy-trends",
    response_model=EnergyTrendsResponse,
    summary="Daily estimated energy consumption trend",
)
def dashboard_energy_trends(
    date_from: datetime | None = Query(default=None),
    date_to: datetime | None = Query(default=None),
    depot: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> EnergyTrendsResponse:
    return get_energy_trends(session=db, date_from=date_from, date_to=date_to, depot=depot)


@router.get(
    "/battery-distribution",
    response_model=BatteryDistributionResponse,
    summary="Fleet SoC distribution buckets",
)
def dashboard_battery_distribution(
    depot: str | None = Query(default=None),
    status: VehicleStatus | None = Query(default=None),
    db: Session = Depends(get_db),
) -> BatteryDistributionResponse:
    return get_battery_distribution(session=db, depot=depot, status=status)


@router.get(
    "/delivery-status",
    response_model=DeliveryStatusResponse,
    summary="Delivery count breakdown by status",
)
def dashboard_delivery_status(
    date_from: datetime | None = Query(default=None),
    date_to: datetime | None = Query(default=None),
    depot: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> DeliveryStatusResponse:
    return get_delivery_status_breakdown(
        session=db,
        date_from=date_from,
        date_to=date_to,
        depot=depot,
    )


@router.get(
    "/activity",
    response_model=VehicleActivityResponse,
    summary="Paginated vehicle activity table",
)
def dashboard_activity(
    depot: str | None = Query(default=None),
    status: VehicleStatus | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> VehicleActivityResponse:
    return get_vehicle_activity(
        session=db,
        depot=depot,
        status=status,
        limit=limit,
        offset=offset,
    )


@router.get("/alerts", response_model=DashboardAlertsResponse, summary="Recent operational alerts")
def dashboard_alerts(
    depot: str | None = Query(default=None),
    limit: int = Query(default=12, ge=1, le=50),
    db: Session = Depends(get_db),
) -> DashboardAlertsResponse:
    return get_dashboard_alerts(session=db, depot=depot, limit=limit)


@router.post(
    "/seed-demo",
    response_model=DemoSeedResponse,
    summary="Seed explicitly labeled DEMO dataset into an empty database",
)
def dashboard_seed_demo(db: Session = Depends(get_db)) -> DemoSeedResponse:
    return seed_demo_data(session=db)
