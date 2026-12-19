import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { DashboardPage } from "@/pages/DashboardPage";
import { dashboardApi } from "@/services/dashboardApi";

vi.mock("@/services/dashboardApi", () => ({
  dashboardApi: {
    getSummary: vi.fn(),
    getEnergyTrends: vi.fn(),
    getBatteryDistribution: vi.fn(),
    getDeliveryStatus: vi.fn(),
    getActivity: vi.fn(),
    getAlerts: vi.fn(),
    seedDemoData: vi.fn(),
  },
}));

vi.mock("recharts", async () => {
  const actual = await vi.importActual<typeof import("recharts")>("recharts");
  return {
    ...actual,
    ResponsiveContainer: ({ children }: { children: React.ReactNode }) => (
      <div style={{ width: 640, height: 260 }}>{children}</div>
    ),
  };
});

function renderDashboard() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <DashboardPage />
    </QueryClientProvider>,
  );
}

const nowIso = new Date().toISOString();

describe("DashboardPage (Fleet Command Center)", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("shows empty state and demo seed action when database has no data", async () => {
    vi.mocked(dashboardApi.getSummary).mockResolvedValue({
      kpis: {
        total_vehicles: 0,
        available_vehicles: 0,
        active_deliveries: 0,
        completed_deliveries: 0,
        total_energy_kwh: 0,
        charging_vehicles: 0,
        low_battery_alerts: 0,
        charger_utilization_pct: 0,
        low_battery_threshold_pct: 25,
      },
      has_data: false,
      available_depots: [],
      generated_at: nowIso,
      is_simulated: false,
      energy_metric_note: "Stored energy note",
    });
    vi.mocked(dashboardApi.getEnergyTrends).mockResolvedValue({
      points: [],
      total_energy_kwh: 0,
      has_data: false,
      generated_at: nowIso,
      is_simulated: false,
      note: "Estimated note",
    });
    vi.mocked(dashboardApi.getBatteryDistribution).mockResolvedValue({
      buckets: [],
      total_vehicles: 0,
      average_soc_pct: null,
      has_data: false,
      generated_at: nowIso,
    });
    vi.mocked(dashboardApi.getDeliveryStatus).mockResolvedValue({
      items: [],
      total_deliveries: 0,
      has_data: false,
      generated_at: nowIso,
    });
    vi.mocked(dashboardApi.getActivity).mockResolvedValue({
      items: [],
      total: 0,
      limit: 15,
      offset: 0,
      generated_at: nowIso,
    });
    vi.mocked(dashboardApi.getAlerts).mockResolvedValue({
      items: [],
      total: 0,
      generated_at: nowIso,
    });
    vi.mocked(dashboardApi.seedDemoData).mockResolvedValue({
      status: "seeded",
      is_demo_data: true,
      message: "Demo dataset persisted successfully (all records are labeled DEMO).",
      battery_specs_created: 2,
      vehicles_created: 6,
      charging_stations_created: 2,
      deliveries_created: 6,
    });

    renderDashboard();

    expect(await screen.findByText("No persisted fleet records found")).toBeInTheDocument();
    const seedButton = screen.getByRole("button", { name: /Seed Demo Data/i });
    fireEvent.click(seedButton);
    await vi.waitFor(() => {
      expect(dashboardApi.seedDemoData).toHaveBeenCalledTimes(1);
    });
  });

  it("renders all 8 KPIs, activity table, and alerts when data exists", async () => {
    vi.mocked(dashboardApi.getSummary).mockResolvedValue({
      kpis: {
        total_vehicles: 6,
        available_vehicles: 2,
        active_deliveries: 2,
        completed_deliveries: 3,
        total_energy_kwh: 287.4,
        charging_vehicles: 2,
        low_battery_alerts: 2,
        charger_utilization_pct: 50.0,
        low_battery_threshold_pct: 25,
      },
      has_data: true,
      available_depots: ["North Hub Depot"],
      generated_at: nowIso,
      is_simulated: false,
      energy_metric_note: "Stored energy note",
    });
    vi.mocked(dashboardApi.getEnergyTrends).mockResolvedValue({
      points: [{ date: "2026-12-19", energy_kwh: 18.5, deliveries_count: 2, is_estimated: true }],
      total_energy_kwh: 18.5,
      has_data: true,
      generated_at: nowIso,
      is_simulated: false,
      note: "Estimated from deliveries.",
    });
    vi.mocked(dashboardApi.getBatteryDistribution).mockResolvedValue({
      buckets: [
        { bucket: "0–20%", min_soc: 0, max_soc: 20, count: 2 },
        { bucket: "81–100%", min_soc: 81, max_soc: 100, count: 1 },
      ],
      total_vehicles: 3,
      average_soc_pct: 49.3,
      has_data: true,
      generated_at: nowIso,
    });
    vi.mocked(dashboardApi.getDeliveryStatus).mockResolvedValue({
      items: [{ status: "delivered", count: 3 }],
      total_deliveries: 3,
      has_data: true,
      generated_at: nowIso,
    });
    vi.mocked(dashboardApi.getActivity).mockResolvedValue({
      items: [
        {
          id: "v-1",
          fleet_code: "DEMO-EV-101",
          vehicle_name: "Rivian EDV-500",
          battery_spec_name: "DEMO LFP-75 Urban Van",
          usable_capacity_kwh: 70.5,
          current_soc_pct: 88,
          soh_pct: 98.4,
          stored_energy_kwh: 62.04,
          status: "available",
          depot_name: "North Hub Depot",
          active_delivery_count: 1,
          odometer_km: 12450,
          updated_at: nowIso,
        },
      ],
      total: 1,
      limit: 15,
      offset: 0,
      generated_at: nowIso,
    });
    vi.mocked(dashboardApi.getAlerts).mockResolvedValue({
      items: [
        {
          id: "batt-crit-DEMO-EV-104",
          severity: "critical",
          category: "battery",
          title: "Critical battery level",
          message: "DEMO-EV-104 is at 12% SoC.",
          resource_code: "DEMO-EV-104",
          created_at: nowIso,
        },
      ],
      total: 1,
      generated_at: nowIso,
    });

    renderDashboard();

    expect(await screen.findByText("287.4 kWh")).toBeInTheDocument();
    expect(screen.getByText("50.0%")).toBeInTheDocument();
    expect(screen.getByText("Total Vehicles")).toBeInTheDocument();
    expect(screen.getByText("Available Vehicles")).toBeInTheDocument();
    expect(screen.getByText("Active Deliveries")).toBeInTheDocument();
    expect(screen.getByText("Completed Deliveries")).toBeInTheDocument();
    expect(screen.getByText("Total Energy (Stored)")).toBeInTheDocument();
    expect(screen.getByText("Charging Vehicles")).toBeInTheDocument();
    expect(screen.getByText("Low Battery Alerts")).toBeInTheDocument();
    expect(screen.getByText("Charger Utilization")).toBeInTheDocument();
    expect(await screen.findByText("DEMO-EV-101")).toBeInTheDocument();
    expect(await screen.findByText("Critical battery level")).toBeInTheDocument();
    expect(screen.getByText("Estimated · Not Live Telemetry")).toBeInTheDocument();
  });
});
