from datetime import UTC, datetime

from redis import Redis
from sqlalchemy import text

from app.core.config import Settings
from app.db.session import get_engine
from app.schemas.common import HealthResponse, ServiceCheck


def _check_database(settings: Settings) -> ServiceCheck:
    if not settings.database_url:
        return ServiceCheck(status="not_configured", detail="DATABASE_URL is not set")
    try:
        engine = get_engine()
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return ServiceCheck(status="ok")
    except Exception:
        return ServiceCheck(status="unavailable", detail="Database connection failed")


def _check_redis(settings: Settings) -> ServiceCheck:
    if not settings.redis_url:
        return ServiceCheck(status="not_configured", detail="REDIS_URL is not set")
    try:
        client = Redis.from_url(settings.redis_url, socket_connect_timeout=1.5, socket_timeout=1.5)
        client.ping()
        return ServiceCheck(status="ok")
    except Exception:
        return ServiceCheck(status="unavailable", detail="Redis connection failed")


def get_health_status(settings: Settings, check_dependencies: bool = False) -> HealthResponse:
    """Build a structured health payload. Dependency pings are opt-in."""
    checks: dict[str, ServiceCheck] = {"api": ServiceCheck(status="ok")}
    if check_dependencies:
        checks["database"] = _check_database(settings)
        checks["redis"] = _check_redis(settings)
    else:
        checks["database"] = ServiceCheck(
            status="ok" if settings.database_url else "not_configured",
            detail="Configured (not pinged)"
            if settings.database_url
            else "DATABASE_URL is not set",
        )
        checks["redis"] = ServiceCheck(
            status="ok" if settings.redis_url else "not_configured",
            detail="Configured (not pinged)" if settings.redis_url else "REDIS_URL is not set",
        )

    overall = (
        "ok"
        if all(check.status in {"ok", "not_configured"} for check in checks.values())
        else "degraded"
    )
    return HealthResponse(
        status=overall,
        service=settings.app_name,
        environment=settings.app_env,
        version="0.1.0",
        timestamp=datetime.now(UTC),
        checks=checks,
    )
