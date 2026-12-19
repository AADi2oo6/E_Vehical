from typing import Any

from geoalchemy2 import Geometry
from sqlalchemy import Text
from sqlalchemy.engine import Dialect
from sqlalchemy.types import TypeDecorator


class PointGeometry(TypeDecorator[Any]):
    """PostGIS POINT(4326) on PostgreSQL, WKT text fallback on non-PostGIS dialects."""

    impl = Text
    cache_ok = True

    def load_dialect_impl(self, dialect: Dialect) -> Any:
        if dialect.name == "postgresql":
            return dialect.type_descriptor(Geometry(geometry_type="POINT", srid=4326))
        return dialect.type_descriptor(Text())
