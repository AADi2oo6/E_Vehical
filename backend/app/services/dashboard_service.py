from collections import defaultdict
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.models import BatterySpec, ChargingStation, Delivery, Vehicle
from app.models.charging_station import StationStatus
from app.models.delivery import DeliveryPriority, DeliveryStatus
from app.models.vehicle import VehicleStatus
from app.schemas.dashboard import (
    LOW_BATTERY_THRESHOLD_PCT,
    BatteryDistributionBucket,
    BatteryDistributionResponse,
    DashboardAlert,
    DashboardAlertsResponse,
    DashboardKpis,
    DashboardSummaryResponse,
    DeliveryStatusCount,
    DeliveryStatusResponse,
    DemoSeedResponse,
    EnergyTrendPoint,
    EnergyTrendsResponse,
    VehicleActivityResponse,
    VehicleActivityRow,
)

ACTIVE_DELIVERY_STATUSES = (DeliveryStatus.ASSIGNED, DeliveryStatus.IN_TRANSIT)
SOC_BUCKETS = [
    ("0–20%", 0.0, 20.0),
    ("21–40%", 20.0001, 40.0),
    ("41–60%", 40.0001, 60.0),
    ("61–80%", 60.0001, 80.0),
    ("81–100%", 80.0001, 100.0),
]


def _apply_vehicle_filters(
    stmt,
    depot: str | None = None,
    status: VehicleStatus | None = None,
):
    if depot:
        stmt = stmt.where(Vehicle.depot_name == depot)
    if status:
        stmt = stmt.where(Vehicle.status == status)
    return stmt


def _apply_delivery_date_filters(
    stmt,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
):
    if date_from is not None:
        stmt = stmt.where(Delivery.window_start >= date_from)
    if date_to is not None:
        stmt = stmt.where(Delivery.window_start <= date_to)
    return stmt


def _point_wkt(session: Session, lon: float, lat: float) -> str:
    bind = session.get_bind()
    if bind is not None and bind.dialect.name == "postgresql":
        return f"SRID=4326;POINT({lon} {lat})"
    return f"POINT({lon} {lat})"


def get_dashboard_summary(
    session: Session,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    depot: str | None = None,
    status: VehicleStatus | None = None,
) -> DashboardSummaryResponse:
    vehicle_stmt = _apply_vehicle_filters(
        select(Vehicle).options(joinedload(Vehicle.battery_spec)),
        depot=depot,
        status=status,
    )
    vehicles = list(session.scalars(vehicle_stmt).unique().all())

    total_vehicles = len(vehicles)
    available_vehicles = sum(1 for v in vehicles if v.status == VehicleStatus.AVAILABLE)
    charging_vehicles = sum(1 for v in vehicles if v.status == VehicleStatus.CHARGING)
    low_battery_alerts = sum(1 for v in vehicles if v.current_soc_pct <= LOW_BATTERY_THRESHOLD_PCT)
    total_energy_kwh = round(
        sum((v.battery_spec.usable_capacity_kwh * v.current_soc_pct) / 100.0 for v in vehicles),
        2,
    )

    delivery_stmt = _apply_delivery_date_filters(
        select(Delivery),
        date_from=date_from,
        date_to=date_to,
    )
    if depot or status:
        vehicle_ids = [v.id for v in vehicles]
        if vehicle_ids:
            delivery_stmt = delivery_stmt.where(Delivery.assigned_vehicle_id.in_(vehicle_ids))
        else:
            delivery_stmt = delivery_stmt.where(Delivery.id.is_(None))
    deliveries = list(session.scalars(delivery_stmt).all())

    active_deliveries = sum(1 for d in deliveries if d.status in ACTIVE_DELIVERY_STATUSES)
    completed_deliveries = sum(1 for d in deliveries if d.status == DeliveryStatus.DELIVERED)

    stations = list(session.scalars(select(ChargingStation)).all())
    total_ports = sum(s.total_ports for s in stations)
    available_ports = sum(s.available_ports for s in stations)
    occupied_ports = max(total_ports - available_ports, 0)
    charger_utilization_pct = (
        round((occupied_ports / total_ports) * 100.0, 1) if total_ports > 0 else 0.0
    )

    depots = sorted(
        {name for name in session.scalars(select(Vehicle.depot_name).distinct()).all() if name}
    )

    has_data = bool(
        session.scalar(select(func.count(Vehicle.id)))
        or session.scalar(select(func.count(Delivery.id)))
        or session.scalar(select(func.count(ChargingStation.id)))
    )

    return DashboardSummaryResponse(
        kpis=DashboardKpis(
            total_vehicles=total_vehicles,
            available_vehicles=available_vehicles,
            active_deliveries=active_deliveries,
            completed_deliveries=completed_deliveries,
            total_energy_kwh=total_energy_kwh,
            charging_vehicles=charging_vehicles,
            low_battery_alerts=low_battery_alerts,
            charger_utilization_pct=charger_utilization_pct,
        ),
        has_data=has_data,
        available_depots=depots,
        generated_at=datetime.now(UTC),
    )


def get_energy_trends(
    session: Session,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    depot: str | None = None,
) -> EnergyTrendsResponse:
    stmt = _apply_delivery_date_filters(
        select(Delivery).options(
            joinedload(Delivery.assigned_vehicle).joinedload(Vehicle.battery_spec)
        ),
        date_from=date_from,
        date_to=date_to,
    )
    if depot:
        stmt = stmt.join(Vehicle, Delivery.assigned_vehicle_id == Vehicle.id).where(
            Vehicle.depot_name == depot
        )

    deliveries = list(session.scalars(stmt).unique().all())
    buckets: dict[str, dict[str, float | int]] = defaultdict(
        lambda: {"energy_kwh": 0.0, "deliveries_count": 0}
    )

    for delivery in deliveries:
        day_key = delivery.window_start.astimezone(UTC).strftime("%Y-%m-%d")
        # Transparent baseline estimate when no telemetry meter exists:
        # 25 km nominal urban leg * pack efficiency (or 0.30 kWh/km fleet default) * load factor
        eff_kwh_per_km = (
            delivery.assigned_vehicle.battery_spec.efficiency_kwh_per_km
            if delivery.assigned_vehicle and delivery.assigned_vehicle.battery_spec
            else 0.30
        )
        load_factor = 1.0 + min(delivery.weight_kg / 2500.0, 0.35)
        estimated_kwh = 25.0 * eff_kwh_per_km * load_factor
        buckets[day_key]["energy_kwh"] = float(buckets[day_key]["energy_kwh"]) + estimated_kwh
        buckets[day_key]["deliveries_count"] = int(buckets[day_key]["deliveries_count"]) + 1

    points = [
        EnergyTrendPoint(
            date=day,
            energy_kwh=round(float(values["energy_kwh"]), 2),
            deliveries_count=int(values["deliveries_count"]),
            is_estimated=True,
        )
        for day, values in sorted(buckets.items())
    ]

    total_kwh = round(sum(p.energy_kwh for p in points), 2)
    return EnergyTrendsResponse(
        points=points,
        total_energy_kwh=total_kwh,
        has_data=len(points) > 0,
        generated_at=datetime.now(UTC),
    )


def get_battery_distribution(
    session: Session,
    depot: str | None = None,
    status: VehicleStatus | None = None,
) -> BatteryDistributionResponse:
    stmt = _apply_vehicle_filters(select(Vehicle), depot=depot, status=status)
    vehicles = list(session.scalars(stmt).all())

    buckets = [
        BatteryDistributionBucket(
            bucket=label,
            min_soc=0.0 if idx == 0 else round(low),
            max_soc=high,
            count=sum(1 for v in vehicles if low <= v.current_soc_pct <= high),
        )
        for idx, (label, low, high) in enumerate(SOC_BUCKETS)
    ]

    avg_soc = (
        round(sum(v.current_soc_pct for v in vehicles) / len(vehicles), 1) if vehicles else None
    )

    return BatteryDistributionResponse(
        buckets=buckets,
        total_vehicles=len(vehicles),
        average_soc_pct=avg_soc,
        has_data=len(vehicles) > 0,
        generated_at=datetime.now(UTC),
    )


def get_delivery_status_breakdown(
    session: Session,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    depot: str | None = None,
) -> DeliveryStatusResponse:
    stmt = _apply_delivery_date_filters(select(Delivery), date_from=date_from, date_to=date_to)
    if depot:
        stmt = stmt.join(Vehicle, Delivery.assigned_vehicle_id == Vehicle.id).where(
            Vehicle.depot_name == depot
        )
    deliveries = list(session.scalars(stmt).all())
    counts = {status: 0 for status in DeliveryStatus}
    for d in deliveries:
        counts[d.status] = counts.get(d.status, 0) + 1

    items = [DeliveryStatusCount(status=st, count=counts[st]) for st in DeliveryStatus]
    return DeliveryStatusResponse(
        items=items,
        total_deliveries=len(deliveries),
        has_data=len(deliveries) > 0,
        generated_at=datetime.now(UTC),
    )


def get_vehicle_activity(
    session: Session,
    depot: str | None = None,
    status: VehicleStatus | None = None,
    limit: int = 20,
    offset: int = 0,
) -> VehicleActivityResponse:
    base_stmt = _apply_vehicle_filters(
        select(Vehicle).options(
            joinedload(Vehicle.battery_spec),
            joinedload(Vehicle.deliveries),
        ),
        depot=depot,
        status=status,
    )
    all_vehicles = list(
        session.scalars(base_stmt.order_by(Vehicle.updated_at.desc(), Vehicle.fleet_code)).unique()
    )
    total = len(all_vehicles)
    sliced = all_vehicles[offset : offset + limit]

    rows = [
        VehicleActivityRow(
            id=v.id,
            fleet_code=v.fleet_code,
            vehicle_name=f"{v.make} {v.model}",
            battery_spec_name=v.battery_spec.name,
            usable_capacity_kwh=v.battery_spec.usable_capacity_kwh,
            current_soc_pct=round(v.current_soc_pct, 1),
            soh_pct=round(v.soh_pct, 1),
            stored_energy_kwh=round(
                (v.battery_spec.usable_capacity_kwh * v.current_soc_pct) / 100.0, 2
            ),
            status=v.status,
            depot_name=v.depot_name,
            active_delivery_count=sum(
                1 for d in v.deliveries if d.status in ACTIVE_DELIVERY_STATUSES
            ),
            odometer_km=round(v.odometer_km, 1),
            updated_at=v.updated_at,
        )
        for v in sliced
    ]

    return VehicleActivityResponse(
        items=rows,
        total=total,
        limit=limit,
        offset=offset,
        generated_at=datetime.now(UTC),
    )


def get_dashboard_alerts(
    session: Session,
    depot: str | None = None,
    limit: int = 12,
) -> DashboardAlertsResponse:
    alerts: list[DashboardAlert] = []

    vehicle_stmt = _apply_vehicle_filters(select(Vehicle), depot=depot)
    vehicles = list(session.scalars(vehicle_stmt).all())

    for v in vehicles:
        if v.current_soc_pct <= 15.0:
            alerts.append(
                DashboardAlert(
                    id=f"batt-crit-{v.fleet_code}",
                    severity="critical",
                    category="battery",
                    title="Critical battery level",
                    message=(
                        f"{v.fleet_code} ({v.make} {v.model}) is at {v.current_soc_pct:.0f}% SoC."
                    ),
                    resource_code=v.fleet_code,
                    created_at=v.updated_at,
                )
            )
        elif v.current_soc_pct <= LOW_BATTERY_THRESHOLD_PCT:
            alerts.append(
                DashboardAlert(
                    id=f"batt-warn-{v.fleet_code}",
                    severity="warning",
                    category="battery",
                    title="Low battery alert",
                    message=(
                        f"{v.fleet_code} is at {v.current_soc_pct:.0f}% SoC "
                        f"(threshold {LOW_BATTERY_THRESHOLD_PCT:.0f}%)."
                    ),
                    resource_code=v.fleet_code,
                    created_at=v.updated_at,
                )
            )

        if v.status == VehicleStatus.MAINTENANCE:
            alerts.append(
                DashboardAlert(
                    id=f"maint-{v.fleet_code}",
                    severity="info",
                    category="maintenance",
                    title="Vehicle in maintenance",
                    message=f"{v.fleet_code} is currently unavailable for dispatch.",
                    resource_code=v.fleet_code,
                    created_at=v.updated_at,
                )
            )

    stations = list(session.scalars(select(ChargingStation)).all())
    for st in stations:
        if st.status in (StationStatus.OFFLINE, StationStatus.DEGRADED):
            alerts.append(
                DashboardAlert(
                    id=f"chg-{st.station_code}",
                    severity="critical" if st.status == StationStatus.OFFLINE else "warning",
                    category="charger",
                    title=f"Charger {st.status.value}",
                    message=f"{st.name} ({st.available_ports}/{st.total_ports} ports free).",
                    resource_code=st.station_code,
                    created_at=st.updated_at,
                )
            )

    severity_rank = {"critical": 0, "warning": 1, "info": 2}
    alerts.sort(key=lambda a: (severity_rank[a.severity], a.resource_code))
    sliced = alerts[:limit]
    return DashboardAlertsResponse(
        items=sliced,
        total=len(alerts),
        generated_at=datetime.now(UTC),
    )


def seed_demo_data(session: Session) -> DemoSeedResponse:
    """Explicitly labeled idempotent demo data seeder for empty databases."""
    existing_vehicles = session.scalar(select(func.count(Vehicle.id))) or 0
    existing_deliveries = session.scalar(select(func.count(Delivery.id))) or 0
    existing_stations = session.scalar(select(func.count(ChargingStation.id))) or 0

    if existing_vehicles > 0 or existing_deliveries > 0 or existing_stations > 0:
        return DemoSeedResponse(
            status="already_populated",
            message="Database already contains persisted records; demo seed skipped.",
            battery_specs_created=0,
            vehicles_created=0,
            charging_stations_created=0,
            deliveries_created=0,
        )

    now = datetime.now(UTC).replace(hour=9, minute=0, second=0, microsecond=0)

    specs = [
        BatterySpec(
            name="DEMO LFP-75 Urban Van",
            chemistry="LFP",
            capacity_kwh=75.0,
            usable_capacity_kwh=70.5,
            max_dc_charge_kw=100.0,
            max_ac_charge_kw=11.0,
            nominal_voltage_v=400.0,
            efficiency_kwh_per_km=0.28,
            cycle_life_rating=3500,
        ),
        BatterySpec(
            name="DEMO NMC-110 Regional Cargo",
            chemistry="NMC",
            capacity_kwh=110.0,
            usable_capacity_kwh=102.0,
            max_dc_charge_kw=150.0,
            max_ac_charge_kw=22.0,
            nominal_voltage_v=800.0,
            efficiency_kwh_per_km=0.34,
            cycle_life_rating=2000,
        ),
    ]
    session.add_all(specs)
    session.flush()

    vehicles = [
        Vehicle(
            fleet_code="DEMO-EV-101",
            vin="VRTMDEMO000000101",
            make="Rivian",
            model="EDV-500",
            model_year=2025,
            payload_capacity_kg=1200.0,
            cargo_volume_m3=14.0,
            current_soc_pct=88.0,
            soh_pct=98.4,
            odometer_km=12450.0,
            status=VehicleStatus.AVAILABLE,
            depot_name="North Hub Depot",
            last_location=_point_wkt(session, 77.5946, 12.9716),
            battery_spec_id=specs[0].id,
        ),
        Vehicle(
            fleet_code="DEMO-EV-102",
            vin="VRTMDEMO000000102",
            make="Ford",
            model="E-Transit 350",
            model_year=2025,
            payload_capacity_kg=1650.0,
            cargo_volume_m3=13.8,
            current_soc_pct=62.0,
            soh_pct=97.1,
            odometer_km=21800.0,
            status=VehicleStatus.EN_ROUTE,
            depot_name="South Logistics Yard",
            last_location=_point_wkt(session, 77.6412, 12.9279),
            battery_spec_id=specs[1].id,
        ),
        Vehicle(
            fleet_code="DEMO-EV-103",
            vin="VRTMDEMO000000103",
            make="Mercedes-Benz",
            model="eSprinter",
            model_year=2025,
            payload_capacity_kg=1190.0,
            cargo_volume_m3=11.0,
            current_soc_pct=19.0,
            soh_pct=96.0,
            odometer_km=34200.0,
            status=VehicleStatus.CHARGING,
            depot_name="North Hub Depot",
            last_location=_point_wkt(session, 77.5980, 12.9740),
            battery_spec_id=specs[0].id,
        ),
        Vehicle(
            fleet_code="DEMO-EV-104",
            vin="VRTMDEMO000000104",
            make="BrightDrop",
            model="Zevo 600",
            model_year=2024,
            payload_capacity_kg=1000.0,
            cargo_volume_m3=17.0,
            current_soc_pct=12.0,
            soh_pct=94.8,
            odometer_km=48100.0,
            status=VehicleStatus.MAINTENANCE,
            depot_name="West Depot",
            last_location=_point_wkt(session, 77.5500, 12.9600),
            battery_spec_id=specs[1].id,
        ),
        Vehicle(
            fleet_code="DEMO-EV-105",
            vin="VRTMDEMO000000105",
            make="Rivian",
            model="EDV-700",
            model_year=2025,
            payload_capacity_kg=1350.0,
            cargo_volume_m3=18.5,
            current_soc_pct=74.0,
            soh_pct=99.0,
            odometer_km=8200.0,
            status=VehicleStatus.AVAILABLE,
            depot_name="South Logistics Yard",
            last_location=_point_wkt(session, 77.6500, 12.9100),
            battery_spec_id=specs[0].id,
        ),
        Vehicle(
            fleet_code="DEMO-EV-106",
            vin="VRTMDEMO000000106",
            make="Volvo",
            model="FL Electric",
            model_year=2025,
            payload_capacity_kg=3500.0,
            cargo_volume_m3=24.0,
            current_soc_pct=41.0,
            soh_pct=97.6,
            odometer_km=19500.0,
            status=VehicleStatus.CHARGING,
            depot_name="North Hub Depot",
            last_location=_point_wkt(session, 77.6010, 12.9800),
            battery_spec_id=specs[1].id,
        ),
    ]
    session.add_all(vehicles)
    session.flush()

    stations = [
        ChargingStation(
            station_code="DEMO-CHG-N1",
            name="North Hub Fast Depot (Demo)",
            operator="VoltRoute Demo",
            address="14 Industrial Ring Road",
            location=_point_wkt(session, 77.5946, 12.9716),
            connector_types="CCS2",
            total_ports=8,
            available_ports=3,
            max_power_kw=150.0,
            cost_per_kwh=0.14,
            is_depot_private=True,
            status=StationStatus.OPERATIONAL,
        ),
        ChargingStation(
            station_code="DEMO-CHG-S1",
            name="South Yard Hub (Demo)",
            operator="VoltRoute Demo",
            address="Expressway Logistics Park",
            location=_point_wkt(session, 77.6602, 12.8452),
            connector_types="CCS2, Type 2",
            total_ports=6,
            available_ports=4,
            max_power_kw=120.0,
            cost_per_kwh=0.22,
            is_depot_private=False,
            status=StationStatus.DEGRADED,
        ),
    ]
    session.add_all(stations)

    deliveries = [
        Delivery(
            reference_code="DEMO-DEL-001",
            customer_name="AeroMed Supplies (Demo)",
            pickup_address="North Hub Depot",
            dropoff_address="Central Medical Hub",
            pickup_location=_point_wkt(session, 77.5946, 12.9716),
            dropoff_location=_point_wkt(session, 77.6408, 12.9784),
            weight_kg=240.0,
            volume_m3=2.4,
            window_start=now - timedelta(days=4),
            window_end=now - timedelta(days=4) + timedelta(hours=3),
            priority=DeliveryPriority.HIGH,
            status=DeliveryStatus.DELIVERED,
            assigned_vehicle_id=vehicles[0].id,
        ),
        Delivery(
            reference_code="DEMO-DEL-002",
            customer_name="GreenMart Retail (Demo)",
            pickup_address="South Logistics Yard",
            dropoff_address="Koramangala Store #4",
            pickup_location=_point_wkt(session, 77.6412, 12.9279),
            dropoff_location=_point_wkt(session, 77.6245, 12.9352),
            weight_kg=480.0,
            volume_m3=4.2,
            window_start=now - timedelta(days=3),
            window_end=now - timedelta(days=3) + timedelta(hours=4),
            priority=DeliveryPriority.NORMAL,
            status=DeliveryStatus.DELIVERED,
            assigned_vehicle_id=vehicles[1].id,
        ),
        Delivery(
            reference_code="DEMO-DEL-003",
            customer_name="SolarTech Parts (Demo)",
            pickup_address="North Hub Depot",
            dropoff_address="Whitefield Tech Park",
            pickup_location=_point_wkt(session, 77.5946, 12.9716),
            dropoff_location=_point_wkt(session, 77.7499, 12.9698),
            weight_kg=620.0,
            volume_m3=5.1,
            window_start=now - timedelta(days=2),
            window_end=now - timedelta(days=2) + timedelta(hours=4),
            priority=DeliveryPriority.HIGH,
            status=DeliveryStatus.IN_TRANSIT,
            assigned_vehicle_id=vehicles[1].id,
        ),
        Delivery(
            reference_code="DEMO-DEL-004",
            customer_name="UrbanFresh Foods (Demo)",
            pickup_address="South Logistics Yard",
            dropoff_address="Indiranagar Market",
            pickup_location=_point_wkt(session, 77.6412, 12.9279),
            dropoff_location=_point_wkt(session, 77.6410, 12.9780),
            weight_kg=310.0,
            volume_m3=3.0,
            window_start=now - timedelta(days=1),
            window_end=now - timedelta(days=1) + timedelta(hours=3),
            priority=DeliveryPriority.NORMAL,
            status=DeliveryStatus.ASSIGNED,
            assigned_vehicle_id=vehicles[0].id,
        ),
        Delivery(
            reference_code="DEMO-DEL-005",
            customer_name="CityPharma (Demo)",
            pickup_address="North Hub Depot",
            dropoff_address="West Hospital Wing",
            pickup_location=_point_wkt(session, 77.5946, 12.9716),
            dropoff_location=_point_wkt(session, 77.5500, 12.9600),
            weight_kg=180.0,
            volume_m3=1.8,
            window_start=now,
            window_end=now + timedelta(hours=3),
            priority=DeliveryPriority.CRITICAL,
            status=DeliveryStatus.PENDING,
            assigned_vehicle_id=None,
        ),
        Delivery(
            reference_code="DEMO-DEL-006",
            customer_name="Nordic Home Goods (Demo)",
            pickup_address="South Logistics Yard",
            dropoff_address="HSR Sector 2",
            pickup_location=_point_wkt(session, 77.6412, 12.9279),
            dropoff_location=_point_wkt(session, 77.6476, 12.9116),
            weight_kg=540.0,
            volume_m3=6.4,
            window_start=now - timedelta(days=1),
            window_end=now - timedelta(days=1) + timedelta(hours=5),
            priority=DeliveryPriority.LOW,
            status=DeliveryStatus.DELIVERED,
            assigned_vehicle_id=vehicles[4].id,
        ),
    ]
    session.add_all(deliveries)
    session.commit()

    return DemoSeedResponse(
        status="seeded",
        message="Demo dataset persisted successfully (all records are labeled DEMO).",
        battery_specs_created=len(specs),
        vehicles_created=len(vehicles),
        charging_stations_created=len(stations),
        deliveries_created=len(deliveries),
    )
