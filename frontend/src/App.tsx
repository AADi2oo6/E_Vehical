import { BrowserRouter, Navigate, Route as RouterRoute, Routes } from "react-router-dom";
import { AppShell } from "@/components/layout/AppShell";
import { AllocationPage } from "@/pages/AllocationPage";
import { AnalyticsPage } from "@/pages/AnalyticsPage";
import { BatteryIntelligencePage } from "@/pages/BatteryIntelligencePage";
import { ChargingSchedulerPage } from "@/pages/ChargingSchedulerPage";
import { ChargingStationsPage } from "@/pages/ChargingStationsPage";
import { DashboardPage } from "@/pages/DashboardPage";
import { DeliveriesPage } from "@/pages/DeliveriesPage";
import { FleetPage } from "@/pages/FleetPage";
import { LoginPage } from "@/pages/LoginPage";
import { RouteOptimizerPage } from "@/pages/RouteOptimizerPage";
import { SettingsPage } from "@/pages/SettingsPage";
import { SimulationPage } from "@/pages/SimulationPage";

export function AppRoutes() {
  return (
    <Routes>
      <RouterRoute path="/login" element={<LoginPage />} />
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
        <RouterRoute path="/simulation" element={<SimulationPage />} />
        <RouterRoute path="/analytics" element={<AnalyticsPage />} />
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
