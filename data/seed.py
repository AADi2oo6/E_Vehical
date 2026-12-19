"""Standalone idempotent seed script for VoltRoute AI PostgreSQL/PostGIS database.

Usage (from repository root, with backend/.env configured and migrations applied):
    python data/seed.py
"""

from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT_DIR / "backend"
DATA_FILE = Path(__file__).resolve().parent / "seed_data.json"

if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import select  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.db.session import get_session_factory  # noqa: E402
from app.models import BatterySpec, ChargingStation, Delivery, Vehicle  # noqa: E402


def _point_wkt(lon: float, lat: float) -> str:
    return f"SRID=4326;POINT({lon} {lat})"


def seed() -> None:
    settings = get_settings()
    if not settings.database_url:
        raise RuntimeError(
            "DATABASE_URL is missing. Configure backend/.env before running data/seed.py."
        )

    payload = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    session_factory = get_session_factory()

    with session_factory() as session:
        specs_by_name: dict[str, BatterySpec] = {}
        for item in payload["battery_specs"]:
            existing = session.scalar(
                select(BatterySpec).where(BatterySpec.name == item["name"])
            )
            if existing:
                specs_by_name[existing.name] = existing
                continue
            spec = BatterySpec(**item)
            session.add(spec)
            session.flush()
            specs_by_name[spec.name] = spec

        for item in payload["vehicles"]:
            existing = session.scalar(
                select(Vehicle).where(Vehicle.fleet_code == item["fleet_code"])
            )
            if existing:
                continue
            spec = specs_by_name[item["battery_spec_name"]]
            session.add(
                Vehicle(
                    fleet_code=item["fleet_code"],
                    vin=item["vin"],
                    make=item["make"],
                    model=item["model"],
                    model_year=item["model_year"],
                    payload_capacity_kg=item["payload_capacity_kg"],
                    cargo_volume_m3=item["cargo_volume_m3"],
                    current_soc_pct=item["current_soc_pct"],
                    soh_pct=item["soh_pct"],
                    odometer_km=item["odometer_km"],
                    status=item["status"],
                    depot_name=item["depot_name"],
                    last_location=_point_wkt(item["longitude"], item["latitude"]),
                    battery_spec_id=spec.id,
                )
            )

        for item in payload["charging_stations"]:
            existing = session.scalar(
                select(ChargingStation).where(
                    ChargingStation.station_code == item["station_code"]
                )
            )
            if existing:
                continue
            session.add(
                ChargingStation(
                    station_code=item["station_code"],
                    name=item["name"],
                    operator=item["operator"],
                    address=item["address"],
                    location=_point_wkt(item["longitude"], item["latitude"]),
                    connector_types=item["connector_types"],
                    total_ports=item["total_ports"],
                    available_ports=item["available_ports"],
                    max_power_kw=item["max_power_kw"],
                    cost_per_kwh=item["cost_per_kwh"],
                    is_depot_private=item["is_depot_private"],
                    status=item["status"],
                )
            )

        for item in payload["deliveries"]:
            existing = session.scalar(
                select(Delivery).where(Delivery.reference_code == item["reference_code"])
            )
            if existing:
                continue
            session.add(
                Delivery(
                    reference_code=item["reference_code"],
                    customer_name=item["customer_name"],
                    pickup_address=item["pickup_address"],
                    dropoff_address=item["dropoff_address"],
                    pickup_location=_point_wkt(
                        item["pickup_longitude"], item["pickup_latitude"]
                    ),
                    dropoff_location=_point_wkt(
                        item["dropoff_longitude"], item["dropoff_latitude"]
                    ),
                    weight_kg=item["weight_kg"],
                    volume_m3=item["volume_m3"],
                    window_start=datetime.fromisoformat(item["window_start"]),
                    window_end=datetime.fromisoformat(item["window_end"]),
                    priority=item["priority"],
                    status=item["status"],
                    notes=item.get("notes"),
                )
            )

        session.commit()
    print("Seed completed successfully.")


if __name__ == "__main__":
    seed()
