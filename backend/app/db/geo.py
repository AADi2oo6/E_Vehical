"""Consistent WGS84 (EPSG:4326) geographic coordinate helpers for PostGIS & SQLite."""

import re
from typing import Any

from sqlalchemy.orm import Session

from app.schemas.common import GeoPoint

_WKT_POINT_RE = re.compile(
    r"(?:SRID=\d+;)?POINT\s*\(\s*([-+]?\d+(?:\.\d+)?)\s+([-+]?\d+(?:\.\d+)?)\s*\)",
    re.IGNORECASE,
)


def format_point(session: Session, point: GeoPoint | None) -> str | None:
    """Format a GeoPoint as PostGIS EWKT (PostgreSQL) or WKT text (SQLite fallback)."""
    if point is None:
        return None
    bind = session.get_bind()
    if bind is not None and bind.dialect.name == "postgresql":
        return f"SRID=4326;POINT({point.longitude} {point.latitude})"
    return f"POINT({point.longitude} {point.latitude})"


def parse_point(value: Any) -> GeoPoint | None:
    """Parse WKT/EWKT text or GeoAlchemy2 WKBElement into a WGS84 GeoPoint."""
    if value is None:
        return None
    if isinstance(value, GeoPoint):
        return value
    if isinstance(value, str):
        match = _WKT_POINT_RE.search(value.strip())
        if match:
            lon = float(match.group(1))
            lat = float(match.group(2))
            return GeoPoint(latitude=lat, longitude=lon)
        return None
    # GeoAlchemy2 WKBElement support when running on live PostGIS
    try:
        from geoalchemy2.shape import to_shape

        geom = to_shape(value)
        return GeoPoint(latitude=float(geom.y), longitude=float(geom.x))
    except Exception:
        return None
