"""OSRM Table & Route API client with configurable URL, TTL caching, timeouts, and strict errors.

Important: Does NOT silently replace failed road distances with straight-line distances.
"""

from __future__ import annotations

import hashlib
import time
from dataclasses import dataclass
from typing import Any

import httpx

from app.core.config import Settings
from app.core.errors import AppError
from app.schemas.common import GeoPoint


@dataclass(frozen=True)
class MatrixResult:
    distances_m: list[list[float | None]]
    durations_s: list[list[float | None]]
    source: str  # "osrm" or "fallback_estimated_not_road"


@dataclass(frozen=True)
class RouteGeometryResult:
    coordinates: list[list[float]]  # GeoJSON [lon, lat]
    distance_m: float
    duration_s: float
    source: str


_CACHE: dict[str, tuple[float, Any]] = {}


def clear_osrm_cache() -> None:
    _CACHE.clear()


def get_cache_stats() -> dict[str, int]:
    now = time.monotonic()
    active = sum(1 for expires_at, _ in _CACHE.values() if expires_at > now)
    return {"total_entries": len(_CACHE), "active_entries": active}


def _coord_key(prefix: str, points: list[GeoPoint]) -> str:
    rounded = ";".join(f"{p.longitude:.5f},{p.latitude:.5f}" for p in points)
    digest = hashlib.sha256(f"{prefix}:{rounded}".encode()).hexdigest()
    return f"{prefix}:{digest}"


def _format_osrm_coords(points: list[GeoPoint]) -> str:
    return ";".join(f"{p.longitude:.6f},{p.latitude:.6f}" for p in points)


def fetch_osrm_matrix(points: list[GeoPoint], settings: Settings) -> MatrixResult:
    """Fetch road distance (meters) and duration (seconds) matrices from OSRM Table API."""
    if len(points) == 0:
        return MatrixResult(distances_m=[], durations_s=[], source="osrm")
    if len(points) == 1:
        return MatrixResult(distances_m=[[0.0]], durations_s=[[0.0]], source="osrm")

    cache_key = _coord_key("table", points)
    now = time.monotonic()
    cached = _CACHE.get(cache_key)
    if cached and cached[0] > now:
        return cached[1]

    base_url = settings.osrm_base_url.rstrip("/")
    coords = _format_osrm_coords(points)
    url = f"{base_url}/table/v1/driving/{coords}"
    params = {"annotations": "distance,duration"}

    try:
        with httpx.Client(timeout=settings.osrm_timeout_seconds) as client:
            response = client.get(url, params=params)
            response.raise_for_status()
            data = response.json()
    except httpx.TimeoutException as exc:
        raise AppError(
            code="ROUTING_SERVICE_TIMEOUT",
            message=f"OSRM Table API timed out after {settings.osrm_timeout_seconds}s.",
            status_code=504,
        ) from exc
    except Exception as exc:
        raise AppError(
            code="ROUTING_SERVICE_UNAVAILABLE",
            message=f"OSRM Table API unavailable at {base_url}: {exc}",
            status_code=503,
        ) from exc

    if data.get("code") != "Ok" or "distances" not in data or "durations" not in data:
        raise AppError(
            code="ROUTING_MATRIX_ERROR",
            message=f"OSRM Table API returned unexpected response: {data.get('code')}",
            status_code=502,
        )

    result = MatrixResult(
        distances_m=data["distances"],
        durations_s=data["durations"],
        source="osrm",
    )
    _CACHE[cache_key] = (now + max(settings.osrm_cache_ttl_seconds, 1), result)
    return result


def fetch_osrm_route_geometry(points: list[GeoPoint], settings: Settings) -> RouteGeometryResult:
    """Fetch GeoJSON road geometry for an ordered sequence of stops from OSRM Route API."""
    if len(points) < 2:
        coords = [[p.longitude, p.latitude] for p in points]
        return RouteGeometryResult(
            coordinates=coords, distance_m=0.0, duration_s=0.0, source="osrm"
        )

    cache_key = _coord_key("route", points)
    now = time.monotonic()
    cached = _CACHE.get(cache_key)
    if cached and cached[0] > now:
        return cached[1]

    base_url = settings.osrm_base_url.rstrip("/")
    coords = _format_osrm_coords(points)
    url = f"{base_url}/route/v1/driving/{coords}"
    params = {"overview": "full", "geometries": "geojson"}

    try:
        with httpx.Client(timeout=settings.osrm_timeout_seconds) as client:
            response = client.get(url, params=params)
            response.raise_for_status()
            data = response.json()
    except httpx.TimeoutException as exc:
        raise AppError(
            code="ROUTING_SERVICE_TIMEOUT",
            message=f"OSRM Route API timed out after {settings.osrm_timeout_seconds}s.",
            status_code=504,
        ) from exc
    except Exception as exc:
        raise AppError(
            code="ROUTING_SERVICE_UNAVAILABLE",
            message=f"OSRM Route API unavailable at {base_url}: {exc}",
            status_code=503,
        ) from exc

    routes = data.get("routes") or []
    if data.get("code") != "Ok" or not routes:
        raise AppError(
            code="ROUTING_GEOMETRY_ERROR",
            message=f"OSRM Route API returned no route: {data.get('code')}",
            status_code=502,
        )

    primary = routes[0]
    geom = primary.get("geometry", {})
    result = RouteGeometryResult(
        coordinates=geom.get("coordinates", [[p.longitude, p.latitude] for p in points]),
        distance_m=float(primary.get("distance", 0.0)),
        duration_s=float(primary.get("duration", 0.0)),
        source="osrm",
    )
    _CACHE[cache_key] = (now + max(settings.osrm_cache_ttl_seconds, 1), result)
    return result
