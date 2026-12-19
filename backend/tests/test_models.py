from app.db.base import Base
from app.models import (  # noqa: F401
    BatterySpec,
    ChargingStation,
    Delivery,
    OptimizationRun,
    User,
    Vehicle,
)
from sqlalchemy import create_engine, inspect


def test_all_expected_tables_registered() -> None:
    expected = {
        "users",
        "battery_specs",
        "vehicles",
        "deliveries",
        "charging_stations",
        "optimization_runs",
    }
    assert expected.issubset(set(Base.metadata.tables.keys()))


def test_schema_creates_cleanly_on_sqlite_fallback() -> None:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    assert {
        "users",
        "battery_specs",
        "vehicles",
        "deliveries",
        "charging_stations",
        "optimization_runs",
    }.issubset(tables)

    vehicle_fks = inspector.get_foreign_keys("vehicles")
    assert any(fk["referred_table"] == "battery_specs" for fk in vehicle_fks)

    delivery_fks = inspector.get_foreign_keys("deliveries")
    assert any(fk["referred_table"] == "vehicles" for fk in delivery_fks)

    opt_fks = inspector.get_foreign_keys("optimization_runs")
    assert any(fk["referred_table"] == "users" for fk in opt_fks)
