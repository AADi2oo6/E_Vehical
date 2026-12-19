from fastapi import APIRouter, Depends, Query

from app.core.config import Settings, get_settings
from app.schemas.common import HealthResponse
from app.services.health_service import get_health_status

router = APIRouter(tags=["Health"])


@router.get("/health", response_model=HealthResponse, summary="Service health check")
def health_check(
    deep: bool = Query(default=False, description="When true, actively ping PostgreSQL and Redis"),
    settings: Settings = Depends(get_settings),
) -> HealthResponse:
    """Return service health and dependency configuration status."""
    return get_health_status(settings=settings, check_dependencies=deep)
