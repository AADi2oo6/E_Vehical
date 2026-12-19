"""Documented baseline EV energy & distance model (Section 4).

This model converts WGS84 coordinates into estimated road distance and trip energy
consumption without treating battery percentage as distance.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from app.schemas.common import GeoPoint

EARTH_RADIUS_KM = 6371.0
DEFAULT_ROAD_TORTUOSITY = 1.25
DEFAULT_AVG_SPEED_KMH = 30.0
DEFAULT_ENERGY_COST_PER_KWH = 0.18


def haversine_km(origin: GeoPoint, destination: GeoPoint) -> float:
    """Great-circle distance in kilometers between two WGS84 points."""
    lat1 = math.radians(origin.latitude)
    lon1 = math.radians(origin.longitude)
    lat2 = math.radians(destination.latitude)
    lon2 = math.radians(destination.longitude)

    dlat = lat2 - lat1
    dlon = lon2 - lon1
    a = math.sin(dlat / 2.0) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2.0) ** 2
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(max(1.0 - a, 0.0)))
    return EARTH_RADIUS_KM * c


@dataclass(frozen=True)
class TripEstimate:
    deadhead_km: float
    trip_km: float
    total_distance_km: float
    usable_capacity_kwh: float
    available_energy_kwh: float
    reserve_energy_kwh: float
    estimated_energy_kwh: float
    estimated_cost: float
    estimated_travel_minutes: float
    post_trip_soc_pct: float
    reserve_margin_kwh: float


def estimate_candidate_trip(
    *,
    vehicle_location: GeoPoint | None,
    pickup_location: GeoPoint,
    dropoff_location: GeoPoint,
    battery_capacity_kwh: float,
    soc_pct: float,
    soh_pct: float,
    consumption_kwh_per_km: float,
    payload_capacity_kg: float,
    package_weight_kg: float,
    service_time_minutes: int,
    reserve_soc_pct: float = 15.0,
    road_tortuosity: float = DEFAULT_ROAD_TORTUOSITY,
    avg_speed_kmh: float = DEFAULT_AVG_SPEED_KMH,
    cost_per_kwh: float = DEFAULT_ENERGY_COST_PER_KWH,
) -> TripEstimate:
    """Estimate distance, energy, cost, travel time, and post-trip SoC margin."""
    deadhead_km = (
        haversine_km(vehicle_location, pickup_location) * road_tortuosity
        if vehicle_location is not None
        else 0.0
    )
    trip_km = haversine_km(pickup_location, dropoff_location) * road_tortuosity
    total_distance_km = deadhead_km + trip_km

    # SoH-adjusted usable capacity and current available energy
    usable_capacity_kwh = battery_capacity_kwh * (soh_pct / 100.0)
    available_energy_kwh = usable_capacity_kwh * (soc_pct / 100.0)
    reserve_energy_kwh = usable_capacity_kwh * (reserve_soc_pct / 100.0)

    # Load factor scales energy consumption realistically (+15% max at full payload)
    payload_ratio = (
        min(package_weight_kg / max(payload_capacity_kg, 1.0), 1.0)
        if payload_capacity_kg > 0
        else 1.0
    )
    load_factor = 1.0 + 0.15 * payload_ratio
    estimated_energy_kwh = total_distance_km * consumption_kwh_per_km * load_factor

    estimated_cost = estimated_energy_kwh * cost_per_kwh
    estimated_travel_minutes = (
        total_distance_km / max(avg_speed_kmh, 5.0)
    ) * 60.0 + service_time_minutes

    remaining_energy_kwh = available_energy_kwh - estimated_energy_kwh
    post_trip_soc_pct = (
        (remaining_energy_kwh / usable_capacity_kwh) * 100.0 if usable_capacity_kwh > 0 else 0.0
    )
    reserve_margin_kwh = remaining_energy_kwh - reserve_energy_kwh

    return TripEstimate(
        deadhead_km=round(deadhead_km, 2),
        trip_km=round(trip_km, 2),
        total_distance_km=round(total_distance_km, 2),
        usable_capacity_kwh=round(usable_capacity_kwh, 2),
        available_energy_kwh=round(available_energy_kwh, 2),
        reserve_energy_kwh=round(reserve_energy_kwh, 2),
        estimated_energy_kwh=round(estimated_energy_kwh, 2),
        estimated_cost=round(estimated_cost, 2),
        estimated_travel_minutes=round(estimated_travel_minutes, 1),
        post_trip_soc_pct=round(post_trip_soc_pct, 1),
        reserve_margin_kwh=round(reserve_margin_kwh, 2),
    )
