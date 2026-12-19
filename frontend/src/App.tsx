import {
  BarChart3,
  BatteryCharging,
  CalendarClock,
  FlaskConical,
  MapPin,
  Route,
  Workflow,
} from "lucide-react";
import { BrowserRouter, Navigate, Route as RouterRoute, Routes } from "react-router-dom";
import { AppShell } from "@/components/layout/AppShell";
import { DashboardPage } from "@/pages/DashboardPage";
import { DeliveriesPage } from "@/pages/DeliveriesPage";
import { FleetPage } from "@/pages/FleetPage";
import { ModulePlaceholderPage } from "@/pages/ModulePlaceholderPage";
import { SettingsPage } from "@/pages/SettingsPage";

export function AppRoutes() {
  return (
    <Routes>
      <RouterRoute element={<AppShell />}>
        <RouterRoute path="/" element={<Navigate to="/dashboard" replace />} />
        <RouterRoute path="/dashboard" element={<DashboardPage />} />
        <RouterRoute path="/fleet" element={<FleetPage />} />
        <RouterRoute path="/deliveries" element={<DeliveriesPage />} />
        <RouterRoute
          path="/allocation"
          element={
            <ModulePlaceholderPage
              title="Vehicle Allocation"
              description="Assign EVs to pending deliveries using battery, payload, and time-window constraints."
              badge="Deferred Engine"
              icon={Workflow}
              emptyTitle="Allocation engine not yet enabled"
              emptyDescription="The optimization_runs table and API v1 scaffolding are ready for the allocation solver in a later section."
              readinessItems={[
                "Typed OptimizationRun SQLAlchemy model",
                "JSON input_parameters & result_summary columns",
                "Route and navigation shell configured",
              ]}
            />
          }
        />
        <RouterRoute
          path="/route-optimizer"
          element={
            <ModulePlaceholderPage
              title="Route Optimizer"
              description="Plan energy-aware multi-stop EV routes with charging detours."
              badge="Deferred Engine"
              icon={Route}
              emptyTitle="Routing engine not yet enabled"
              emptyDescription="PostGIS POINT(4326) geometry columns are provisioned on vehicles, deliveries, and charging stations."
              readinessItems={[
                "PostGIS spatial support enabled in Alembic",
                "Pickup and dropoff PointGeometry columns",
                "Structured error responses for API v1",
              ]}
            />
          }
        />
        <RouterRoute
          path="/battery-intelligence"
          element={
            <ModulePlaceholderPage
              title="Battery Intelligence"
              description="Track pack chemistry, state of health, degradation curves, and energy efficiency."
              badge="Schema Ready"
              icon={BatteryCharging}
              emptyTitle="No battery telemetry ingested"
              emptyDescription="The battery_specs table stores chemistry, usable capacity, charge rates, efficiency, and cycle life ratings."
              readinessItems={[
                "battery_specs table and Alembic migration",
                "Foreign key relationship from vehicles",
                "Pydantic v2 validation schemas",
              ]}
            />
          }
        />
        <RouterRoute
          path="/charging-stations"
          element={
            <ModulePlaceholderPage
              title="Charging Stations"
              description="Manage depot and public charging stations, connector availability, and pricing."
              badge="Schema Ready"
              icon={MapPin}
              emptyTitle="No charging stations loaded"
              emptyDescription="Run the standalone seed script against PostGIS to populate initial depot and corridor stations."
              readinessItems={[
                "charging_stations table with PointGeometry",
                "Status and max_power_kw composite index",
                "Separate sample data in data/seed_data.json",
              ]}
            />
          }
        />
        <RouterRoute
          path="/charging-scheduler"
          element={
            <ModulePlaceholderPage
              title="Charging Scheduler"
              description="Coordinate overnight depot charging and peak-tariff avoidance schedules."
              badge="Deferred Engine"
              icon={CalendarClock}
              emptyTitle="Charging scheduler not yet enabled"
              emptyDescription="Redis and PostGIS infrastructure are configured via Docker Compose for upcoming scheduling workers."
              readinessItems={[
                "Redis 7 service in docker-compose.yml",
                "OptimizationType.CHARGING_SCHEDULE enum",
                "Responsive enterprise dark navy UI shell",
              ]}
            />
          }
        />
        <RouterRoute
          path="/simulation"
          element={
            <ModulePlaceholderPage
              title="Scenario Simulation"
              description="Run what-if experiments for fleet expansion, demand surges, and charger outages."
              badge="Deferred Engine"
              icon={FlaskConical}
              emptyTitle="Simulation runner not yet enabled"
              emptyDescription="Scenario execution will build on top of the optimization_runs audit schema in later sections."
              readinessItems={[
                "Typed domain schemas and API client",
                "Audit timestamps on all database models",
                "Modular frontend/backend monorepo",
              ]}
            />
          }
        />
        <RouterRoute
          path="/analytics"
          element={
            <ModulePlaceholderPage
              title="Analytics"
              description="Analyze fleet utilization, energy cost per kilometer, and on-time delivery KPIs."
              badge="Deferred Module"
              icon={BarChart3}
              emptyTitle="No analytics snapshots yet"
              emptyDescription="Connect live telemetry and completed optimization runs to render fleet performance charts."
              readinessItems={[
                "Enterprise dark navy card and table primitives",
                "Reusable loading and empty state components",
                "Health monitoring via /api/v1/health",
              ]}
            />
          }
        />
        <RouterRoute path="/settings" element={<SettingsPage />} />
        <RouterRoute path="*" element={<Navigate to="/dashboard" replace />} />
      </RouterRoute>
    </Routes>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <AppRoutes />
    </BrowserRouter>
  );
}
