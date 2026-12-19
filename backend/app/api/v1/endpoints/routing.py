import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.schemas.routing import (
    RoutePlanListResponse,
    RoutePlanResponse,
    RoutingOptimizeRequest,
    RoutingStatusResponse,
)
from app.services.osrm_client import get_cache_stats
from app.services.routing_service import get_route_plan, list_route_plans, optimize_routes

router = APIRouter(prefix="/routing", tags=["Route Optimization"])


@router.get(
    "/status",
    response_model=RoutingStatusResponse,
    summary="OSRM routing configuration and cache status",
)
def routing_status(settings: Settings = Depends(get_settings)) -> RoutingStatusResponse:
    stats = get_cache_stats()
    return RoutingStatusResponse(
        osrm_base_url=settings.osrm_base_url,
        timeout_seconds=settings.osrm_timeout_seconds,
        cache_ttl_seconds=settings.osrm_cache_ttl_seconds,
        cache_entries=stats["active_entries"],
    )


@router.post(
    "/optimize",
    response_model=RoutePlanResponse,
    summary="Run energy-aware multi-vehicle routing optimization",
)
def run_route_optimization(
    payload: RoutingOptimizeRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> RoutePlanResponse:
    return optimize_routes(session=db, payload=payload, settings=settings)


@router.get(
    "/plans",
    response_model=RoutePlanListResponse,
    summary="List persisted route plans",
)
def route_plans(
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> RoutePlanListResponse:
    return list_route_plans(session=db, limit=limit)


@router.get(
    "/plans/{plan_id}",
    response_model=RoutePlanResponse,
    summary="Get persisted route plan detail",
)
def route_plan_detail(
    plan_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> RoutePlanResponse:
    return get_route_plan(session=db, plan_id=plan_id)
