import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AppRoutes } from "@/App";

vi.mock("recharts", async () => {
  const actual = await vi.importActual<typeof import("recharts")>("recharts");
  return {
    ...actual,
    ResponsiveContainer: ({ children }: { children: React.ReactNode }) => (
      <div style={{ width: 640, height: 260 }}>{children}</div>
    ),
  };
});

function renderWithQuery(initialEntry: string) {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={[initialEntry]}>
        <AppRoutes />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

beforeEach(() => {
  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({
        status: "ok",
        service: "VoltRoute AI API",
        environment: "test",
        version: "0.1.0",
        timestamp: new Date().toISOString(),
        checks: {
          api: { status: "ok" },
          database: { status: "not_configured", detail: "DATABASE_URL is not set" },
          redis: { status: "not_configured", detail: "REDIS_URL is not set" },
        },
      }),
    }),
  );
});

describe("VoltRoute AI Routing", () => {
  it("renders dashboard heading and KPI labels", async () => {
    renderWithQuery("/dashboard");

    expect(screen.getByText("VoltRoute AI")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Command Center" })).toBeInTheDocument();
    expect(await screen.findByText("API Online")).toBeInTheDocument();
  });

  it.each([
    ["/fleet", "Fleet Management"],
    ["/deliveries", "Deliveries"],
    ["/allocation", "Smart Vehicle Allocation"],
    ["/route-optimizer", "Energy-Aware Route Optimizer"],
    ["/battery-intelligence", "Battery Intelligence"],
    ["/charging-stations", "Charging Stations"],
    ["/charging-scheduler", "Intelligent Charging Scheduler"],
    ["/simulation", "Digital Twin & What-If Simulator"],
    ["/analytics", "Analytics, Reports & Explainability"],
    ["/settings", "Settings"],
  ])("renders route %s", async (path, heading) => {
    renderWithQuery(path);
    expect(screen.getByRole("heading", { name: heading })).toBeInTheDocument();
    expect(await screen.findByText("API Online")).toBeInTheDocument();
  });
});
