import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AppRoutes } from "@/App";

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
  it("renders dashboard with VoltRoute AI navigation", async () => {
    render(
      <MemoryRouter initialEntries={["/dashboard"]}>
        <AppRoutes />
      </MemoryRouter>,
    );

    expect(screen.getByText("VoltRoute AI")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Command Center" })).toBeInTheDocument();
    expect(await screen.findByText("Platform Service Status")).toBeInTheDocument();
  });

  it.each([
    ["/fleet", "Fleet Management"],
    ["/deliveries", "Deliveries"],
    ["/allocation", "Vehicle Allocation"],
    ["/route-optimizer", "Route Optimizer"],
    ["/battery-intelligence", "Battery Intelligence"],
    ["/charging-stations", "Charging Stations"],
    ["/charging-scheduler", "Charging Scheduler"],
    ["/simulation", "Scenario Simulation"],
    ["/analytics", "Analytics"],
    ["/settings", "Settings"],
  ])("renders route %s", async (path, heading) => {
    render(
      <MemoryRouter initialEntries={[path]}>
        <AppRoutes />
      </MemoryRouter>,
    );
    expect(screen.getByRole("heading", { name: heading })).toBeInTheDocument();
    expect(await screen.findByText("API Online")).toBeInTheDocument();
  });
});
