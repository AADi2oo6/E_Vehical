import {
  BarChart3,
  FlaskConical,
} from "lucide-react";
import { BrowserRouter, Navigate, Route as RouterRoute, Routes } from "react-router-dom";
import { AppShell } from "@/components/layout/AppShell";
import { AllocationPage } from "@/pages/AllocationPage";
import { BatteryIntelligencePage } from "@/pages/BatteryIntelligencePage";
import { ChargingSchedulerPage } from "@/pages/ChargingSchedulerPage";
import { ChargingStationsPage } from "@/pages/ChargingStationsPage";
import { DashboardPage } from "@/pages/DashboardPage";
import { DeliveriesPage } from "@/pages/DeliveriesPage";
import { FleetPage } from "@/pages/FleetPage";
import { ModulePlaceholderPage } from "@/pages/ModulePlaceholderPage";
import { RouteOptimizerPage } from "@/pages/RouteOptimizerPage";
import { SettingsPage } from "@/pages/SettingsPage";

export function AppRoutes() {
  return (
    <Routes>
      <RouterRoute element={<AppShell />}>
        <RouterRoute path="/" element={<Navigate to="/dashboard" replace />} />
        <RouterRoute path="/dashboard" element={<DashboardPage />} />
        <RouterRoute path="/fleet" element={<FleetPage />} />
        <RouterRoute path="/deliveries" element={<DeliveriesPage />} />
        <RouterRoute path="/allocation" element={<AllocationPage />} />
        <RouterRoute path="/route-optimizer" element={<RouteOptimizerPage />} />
        <RouterRoute path="/battery-intelligence" element={<BatteryIntelligencePage />} />
        <RouterRoute path="/charging-stations" element={<ChargingStationsPage />} />
        <RouterRoute path="/charging-scheduler" element={<ChargingSchedulerPage />} />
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
