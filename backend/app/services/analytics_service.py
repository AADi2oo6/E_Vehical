"""Analytics, Reports (CSV & ReportLab PDF), and Explainability Service (Section 9).

Uses ONLY actual persisted database records and stored optimization/simulation runs.
Never fabricates performance gains or validation statistics.
"""

from __future__ import annotations

import csv
import io
import uuid
from datetime import UTC, datetime

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy import desc, select
from sqlalchemy.orm import Session, joinedload

from app.models import (
    BatteryTelemetry,
    ChargingSession,
    Delivery,
    OptimizationRun,
    Vehicle,
)
from app.models.delivery import DeliveryStatus
from app.models.optimization_run import OptimizationType
from app.models.vehicle import VehicleStatus
from app.schemas.analytics import (
    AnalyticsKpis,
    AnalyticsOverviewResponse,
    BaselineVsOptimizedSummary,
    EnergyBreakdownItem,
    ExplainabilitySummary,
    MetricDefinition,
    SavingsComparisonItem,
)

METRIC_DEFINITIONS = [
    MetricDefinition(
        metric="fleet_utilization_pct",
        formula="(en_route + charging vehicles) / total_vehicles * 100",
        denominator="total_vehicles (null when 0)",
        unit="%",
    ),
    MetricDefinition(
        metric="delivery_punctuality_pct",
        formula="delivered_count / total_deliveries * 100",
        denominator="total_deliveries (null when 0)",
        unit="%",
    ),
    MetricDefinition(
        metric="distance_saved",
        formula="baseline_distance_km - optimized_distance_km",
        denominator="baseline_distance_km (percent_change null when baseline is 0)",
        unit="km",
    ),
    MetricDefinition(
        metric="energy_saved",
        formula="baseline_energy_kwh - optimized_energy_kwh",
        denominator="baseline_energy_kwh (percent_change null when baseline is 0)",
        unit="kWh",
    ),
    MetricDefinition(
        metric="charging_wait_reduction",
        formula="baseline_wait_min - optimized_wait_min",
        denominator="baseline_wait_min (percent_change null when baseline is 0)",
        unit="min",
    ),
    MetricDefinition(
        metric="operating_cost_difference",
        formula="baseline_cost - optimized_cost",
        denominator="baseline_cost (percent_change null when baseline is 0)",
        unit="$",
    ),
]

ASSUMPTIONS = [
    "All KPIs are computed strictly from persisted PostgreSQL/SQLite records.",
    "Baseline vs Optimized comparisons derive from stored SimPy runs with identical seeds.",
    "Simulated metrics are explicitly flagged as SIMULATED and are not live telemetry.",
    "Charging efficiency defaults to 90% when metering loss data is unavailable.",
]


def _safe_pct_reduction(baseline: float, optimized: float) -> tuple[float | None, str | None]:
    if baseline == 0:
        return None, "Baseline is zero; percentage change is undefined."
    return round(((baseline - optimized) / baseline) * 100.0, 1), None


def _build_comparison(run: OptimizationRun | None) -> BaselineVsOptimizedSummary | None:
    if not run or not run.result_summary:
        return None
    s = run.result_summary
    base = s.get("baseline_kpis")
    opt = s.get("optimized_kpis")
    if not base or not opt:
        return None

    specs = [
        ("Distance Saved", "km", "total_distance_km"),
        ("Energy Saved", "kWh", "total_energy_consumed_kwh"),
        ("Charging Wait Reduction", "min", "total_charger_wait_minutes"),
        ("Delivery Delay Reduction", "min", "total_lateness_minutes"),
        ("Operating Cost Difference", "$", "estimated_operating_cost"),
    ]
    items: list[SavingsComparisonItem] = []
    for label, unit, key in specs:
        b_val = float(base.get(key, 0.0))
        o_val = float(opt.get(key, 0.0))
        pct, note = _safe_pct_reduction(b_val, o_val)
        items.append(
            SavingsComparisonItem(
                metric=label,
                unit=unit,
                baseline_value=round(b_val, 2),
                optimized_value=round(o_val, 2),
                absolute_diff=round(b_val - o_val, 2),
                percent_change=pct,
                note=note,
            )
        )

    return BaselineVsOptimizedSummary(
        source_run_id=run.id,
        source_run_code=run.run_code,
        scenario_type=s.get("scenario_type", "unknown"),
        is_simulated=True,
        items=items,
    )


def get_analytics_overview(
    session: Session,
    vehicle_id: uuid.UUID | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    run_id: uuid.UUID | None = None,
) -> AnalyticsOverviewResponse:
    v_stmt = select(Vehicle).options(joinedload(Vehicle.battery_spec))
    if vehicle_id:
        v_stmt = v_stmt.where(Vehicle.id == vehicle_id)
    vehicles = list(session.scalars(v_stmt).unique().all())

    d_stmt = select(Delivery)
    if vehicle_id:
        d_stmt = d_stmt.where(Delivery.assigned_vehicle_id == vehicle_id)
    if date_from:
        d_stmt = d_stmt.where(Delivery.window_start >= date_from)
    if date_to:
        d_stmt = d_stmt.where(Delivery.window_start <= date_to)
    deliveries = list(session.scalars(d_stmt).all())

    s_stmt = select(ChargingSession)
    if vehicle_id:
        s_stmt = s_stmt.where(ChargingSession.vehicle_id == vehicle_id)
    sessions = list(session.scalars(s_stmt).all())

    t_stmt = select(BatteryTelemetry)
    if vehicle_id:
        t_stmt = t_stmt.where(BatteryTelemetry.vehicle_id == vehicle_id)
    telemetry = list(session.scalars(t_stmt).all())

    total_v = len(vehicles)
    active_v = sum(
        1 for v in vehicles if v.status in (VehicleStatus.EN_ROUTE, VehicleStatus.CHARGING)
    )
    fleet_util = round((active_v / total_v) * 100.0, 1) if total_v > 0 else None
    avg_soc = round(sum(v.current_soc_pct for v in vehicles) / total_v, 1) if total_v > 0 else None
    stored_kwh = round(
        sum((v.battery_spec.usable_capacity_kwh * v.current_soc_pct) / 100.0 for v in vehicles),
        2,
    )

    total_d = len(deliveries)
    delivered_d = sum(1 for d in deliveries if d.status == DeliveryStatus.DELIVERED)
    punctuality = round((delivered_d / total_d) * 100.0, 1) if total_d > 0 else None
    chg_kwh = round(sum(c.energy_delivered_kwh for c in sessions), 2)
    telem_kwh = round(sum(float(t.energy_consumed_kwh or 0.0) for t in telemetry), 2)

    # Simulation comparison run
    sim_run: OptimizationRun | None = None
    if run_id:
        cand = session.get(OptimizationRun, run_id)
        if cand and cand.solver_name == "simpy_digital_twin":
            sim_run = cand
    if sim_run is None:
        sim_run = session.scalar(
            select(OptimizationRun)
            .where(OptimizationRun.solver_name == "simpy_digital_twin")
            .order_by(desc(OptimizationRun.created_at))
            .limit(1)
        )

    sim_runs_list = list(
        session.scalars(
            select(OptimizationRun)
            .where(OptimizationRun.solver_name == "simpy_digital_twin")
            .order_by(desc(OptimizationRun.created_at))
            .limit(15)
        ).all()
    )

    # Explainability from latest allocation, routing, and charging runs
    latest_alloc = session.scalar(
        select(OptimizationRun)
        .where(OptimizationRun.run_type == OptimizationType.ALLOCATION)
        .order_by(desc(OptimizationRun.created_at))
        .limit(1)
    )
    latest_route = session.scalar(
        select(OptimizationRun)
        .where(OptimizationRun.run_type == OptimizationType.ROUTING)
        .order_by(desc(OptimizationRun.created_at))
        .limit(1)
    )
    latest_chg = session.scalar(
        select(OptimizationRun)
        .where(OptimizationRun.run_type == OptimizationType.CHARGING_SCHEDULE)
        .order_by(desc(OptimizationRun.created_at))
        .limit(1)
    )

    explain = ExplainabilitySummary(
        allocation_run_code=latest_alloc.run_code if latest_alloc else None,
        assignment_explanations=(
            (latest_alloc.result_summary or {}).get("assignments", [])[:10] if latest_alloc else []
        ),
        objective_breakdown=(
            (latest_alloc.result_summary or {}).get("objective_breakdown") if latest_alloc else None
        ),
        routing_plan_code=latest_route.run_code if latest_route else None,
        route_conflicts=(
            (latest_route.result_summary or {}).get("revalidation_conflicts", [])
            if latest_route
            else []
        ),
        unserved_deliveries=(
            (latest_route.result_summary or {}).get("unserved", []) if latest_route else []
        ),
        charging_schedule_code=latest_chg.run_code if latest_chg else None,
        unscheduled_charging=(
            (latest_chg.result_summary or {}).get("unscheduled", []) if latest_chg else []
        ),
    )

    energy_breakdown = [
        EnergyBreakdownItem(category="Stored Fleet Energy", energy_kwh=stored_kwh),
        EnergyBreakdownItem(category="Charged Energy (Sessions)", energy_kwh=chg_kwh),
        EnergyBreakdownItem(category="Consumed Energy (Telemetry)", energy_kwh=telem_kwh),
    ]

    has_data = total_v > 0 or total_d > 0 or len(sessions) > 0 or sim_run is not None

    return AnalyticsOverviewResponse(
        has_data=has_data,
        generated_at=datetime.now(UTC),
        kpis=AnalyticsKpis(
            total_vehicles=total_v,
            fleet_utilization_pct=fleet_util,
            average_battery_soc_pct=avg_soc,
            total_stored_energy_kwh=stored_kwh,
            total_delivered_count=delivered_d,
            total_deliveries_count=total_d,
            delivery_punctuality_pct=punctuality,
            charging_sessions_count=len(sessions),
            total_charging_energy_kwh=chg_kwh,
        ),
        metric_definitions=METRIC_DEFINITIONS,
        energy_breakdown=energy_breakdown,
        comparison=_build_comparison(sim_run),
        explainability=explain,
        available_run_ids=[{"id": str(r.id), "code": r.run_code} for r in sim_runs_list],
        assumptions=ASSUMPTIONS,
    )


def generate_analytics_csv(overview: AnalyticsOverviewResponse) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["VoltRoute AI Analytics Report"])
    writer.writerow(["Generated At (UTC)", overview.generated_at.isoformat()])
    writer.writerow([])
    writer.writerow(["KPI", "Value"])
    writer.writerow(["Total Vehicles", overview.kpis.total_vehicles])
    writer.writerow(["Fleet Utilization (%)", overview.kpis.fleet_utilization_pct])
    writer.writerow(["Average Battery SoC (%)", overview.kpis.average_battery_soc_pct])
    writer.writerow(["Stored Energy (kWh)", overview.kpis.total_stored_energy_kwh])
    writer.writerow(["Delivery Punctuality (%)", overview.kpis.delivery_punctuality_pct])
    writer.writerow(["Charging Sessions", overview.kpis.charging_sessions_count])
    writer.writerow([])
    if overview.comparison:
        writer.writerow(
            [
                "Baseline vs Optimized",
                f"Run {overview.comparison.source_run_code} (SIMULATED)",
            ]
        )
        writer.writerow(["Metric", "Unit", "Baseline", "Optimized", "Saved/Diff", "% Change"])
        for item in overview.comparison.items:
            writer.writerow(
                [
                    item.metric,
                    item.unit,
                    item.baseline_value,
                    item.optimized_value,
                    item.absolute_diff,
                    item.percent_change if item.percent_change is not None else "N/A",
                ]
            )
    writer.writerow([])
    writer.writerow(["Assumptions"])
    for a in overview.assumptions:
        writer.writerow([a])
    return buf.getvalue()


def generate_analytics_pdf(overview: AnalyticsOverviewResponse) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=letter, title="VoltRoute AI Analytics Report")
    styles = getSampleStyleSheet()
    elements = [
        Paragraph("VoltRoute AI — Fleet Analytics & Explainability Report", styles["Title"]),
        Paragraph(f"Generated (UTC): {overview.generated_at.isoformat()}", styles["Normal"]),
        Spacer(1, 12),
        Paragraph("Fleet KPIs", styles["Heading2"]),
    ]

    kpi_rows = [
        ["Metric", "Value"],
        ["Total Vehicles", str(overview.kpis.total_vehicles)],
        [
            "Fleet Utilization (%)",
            f"{overview.kpis.fleet_utilization_pct}%"
            if overview.kpis.fleet_utilization_pct is not None
            else "N/A",
        ],
        [
            "Average Battery SoC (%)",
            f"{overview.kpis.average_battery_soc_pct}%"
            if overview.kpis.average_battery_soc_pct is not None
            else "N/A",
        ],
        ["Total Stored Energy (kWh)", f"{overview.kpis.total_stored_energy_kwh} kWh"],
        [
            "Delivery Punctuality (%)",
            f"{overview.kpis.delivery_punctuality_pct}%"
            if overview.kpis.delivery_punctuality_pct is not None
            else "N/A",
        ],
    ]
    kpi_table = Table(kpi_rows, hAlign="LEFT")
    kpi_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0c1527")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    elements.append(kpi_table)
    elements.append(Spacer(1, 12))

    if overview.comparison:
        elements.append(
            Paragraph(
                f"Baseline vs Optimized — Run {overview.comparison.source_run_code} (SIMULATED)",
                styles["Heading2"],
            )
        )
        comp_rows = [["Metric", "Unit", "Baseline", "Optimized", "Diff", "% Change"]]
        for item in overview.comparison.items:
            comp_rows.append(
                [
                    item.metric,
                    item.unit,
                    str(item.baseline_value),
                    str(item.optimized_value),
                    str(item.absolute_diff),
                    f"{item.percent_change}%" if item.percent_change is not None else "N/A",
                ]
            )
        comp_table = Table(comp_rows, hAlign="LEFT")
        comp_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#14223d")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                    ("PADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        elements.append(comp_table)
        elements.append(Spacer(1, 12))

    elements.append(Paragraph("Assumptions & Data Integrity", styles["Heading2"]))
    for a in overview.assumptions:
        elements.append(Paragraph(f"• {a}", styles["Normal"]))

    doc.build(elements)
    return buf.getvalue()
