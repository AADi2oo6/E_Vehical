import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  BatteryCharging,
  CheckCircle2,
  Database,
  Gauge,
  PackageCheck,
  RefreshCw,
  Truck,
  Zap,
} from "lucide-react";
import { EmptyState } from "@/components/common/EmptyState";
import { ErrorBoundary } from "@/components/common/ErrorBoundary";
import { PageHeader } from "@/components/common/PageHeader";
import { StatCard } from "@/components/common/StatCard";
import { AlertsPanel } from "@/components/dashboard/AlertsPanel";
import { BatteryDistributionChart } from "@/components/dashboard/BatteryDistributionChart";
import { DeliveryStatusChart } from "@/components/dashboard/DeliveryStatusChart";
import { EnergyTrendsChart } from "@/components/dashboard/EnergyTrendsChart";
import { VehicleActivityTable } from "@/components/dashboard/VehicleActivityTable";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Skeleton } from "@/components/ui/skeleton";
import { dashboardApi } from "@/services/dashboardApi";
import type { DashboardFilters, VehicleStatus } from "@/types/dashboard";

const VEHICLE_STATUS_OPTIONS: Array<{ value: VehicleStatus | ""; label: string }> = [
  { value: "", label: "All statuses" },
  { value: "available", label: "Available" },
  { value: "en_route", label: "En Route" },
  { value: "charging", label: "Charging" },
  { value: "maintenance", label: "Maintenance" },
  { value: "offline", label: "Offline" },
];

export function DashboardPage() {
  const queryClient = useQueryClient();
  const [filters, setFilters] = useState<DashboardFilters>({});
  const [autoRefresh, setAutoRefresh] = useState(false);

  const refetchInterval = autoRefresh ? 60_000 : false;

  const summaryQuery = useQuery({
    queryKey: ["dashboard", "summary", filters],
    queryFn: () => dashboardApi.getSummary(filters),
    refetchInterval,
  });

  const energyQuery = useQuery({
    queryKey: ["dashboard", "energy-trends", filters.date_from, filters.date_to, filters.depot],
    queryFn: () => dashboardApi.getEnergyTrends(filters),
    refetchInterval,
  });

  const batteryQuery = useQuery({
    queryKey: ["dashboard", "battery-distribution", filters.depot, filters.status],
    queryFn: () => dashboardApi.getBatteryDistribution(filters),
    refetchInterval,
  });

  const deliveryStatusQuery = useQuery({
    queryKey: ["dashboard", "delivery-status", filters.date_from, filters.date_to, filters.depot],
    queryFn: () => dashboardApi.getDeliveryStatus(filters),
    refetchInterval,
  });

  const activityQuery = useQuery({
    queryKey: ["dashboard", "activity", filters.depot, filters.status],
    queryFn: () => dashboardApi.getActivity(filters, 15, 0),
    refetchInterval,
  });

  const alertsQuery = useQuery({
    queryKey: ["dashboard", "alerts", filters.depot],
    queryFn: () => dashboardApi.getAlerts(filters.depot, 12),
    refetchInterval,
  });

  const seedMutation = useMutation({
    mutationFn: () => dashboardApi.seedDemoData(),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["dashboard"] });
    },
  });

  const handleRefreshAll = () => {
    void queryClient.invalidateQueries({ queryKey: ["dashboard"] });
  };

  const resetFilters = () => setFilters({});

  const isAnyFetching =
    summaryQuery.isFetching ||
    energyQuery.isFetching ||
    batteryQuery.isFetching ||
    deliveryStatusQuery.isFetching ||
    activityQuery.isFetching ||
    alertsQuery.isFetching;

  const kpis = summaryQuery.data?.kpis;
  const depots = summaryQuery.data?.available_depots ?? [];
  const hasApiError = summaryQuery.isError;
  const hasNoData = summaryQuery.isSuccess && !summaryQuery.data.has_data;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Command Center"
        description="Persisted EV fleet readiness, charging capacity, energy estimates, and delivery operations."
        badge="Section 2"
        actions={
          <>
            <Button
              variant={autoRefresh ? "default" : "outline"}
              size="sm"
              onClick={() => setAutoRefresh((prev) => !prev)}
              aria-pressed={autoRefresh}
            >
              Auto-Refresh: {autoRefresh ? "On (60s)" : "Off"}
            </Button>
            <Button variant="outline" size="sm" onClick={handleRefreshAll} disabled={isAnyFetching}>
              <RefreshCw className={`h-3.5 w-3.5 ${isAnyFetching ? "animate-spin" : ""}`} />
              Refresh
            </Button>
          </>
        }
      />

      {/* Filter Bar */}
      <Card>
        <CardHeader className="pb-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <CardTitle className="text-sm">Filters</CardTitle>
              <CardDescription className="text-xs">
                Filter persisted fleet and delivery records by date range, depot, or vehicle status.
              </CardDescription>
            </div>
            {summaryQuery.data?.generated_at && (
              <Badge variant="outline">
                Updated{" "}
                {new Date(summaryQuery.data.generated_at).toLocaleTimeString(undefined, {
                  hour: "2-digit",
                  minute: "2-digit",
                  second: "2-digit",
                })}
              </Badge>
            )}
          </div>
        </CardHeader>
        <CardContent>
          <form
            className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5"
            onSubmit={(e) => e.preventDefault()}
            aria-label="Dashboard filters"
          >
            <div className="space-y-1">
              <Label htmlFor="filter-date-from">From date</Label>
              <Input
                id="filter-date-from"
                type="date"
                value={filters.date_from ?? ""}
                onChange={(e) => setFilters((f) => ({ ...f, date_from: e.target.value || undefined }))}
              />
            </div>
            <div className="space-y-1">
              <Label htmlFor="filter-date-to">To date</Label>
              <Input
                id="filter-date-to"
                type="date"
                value={filters.date_to ?? ""}
                onChange={(e) => setFilters((f) => ({ ...f, date_to: e.target.value || undefined }))}
              />
            </div>
            <div className="space-y-1">
              <Label htmlFor="filter-depot">Depot</Label>
              <select
                id="filter-depot"
                value={filters.depot ?? ""}
                onChange={(e) => setFilters((f) => ({ ...f, depot: e.target.value || undefined }))}
                className="flex h-9 w-full rounded-md border border-input bg-background/60 px-3 py-1 text-sm text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              >
                <option value="">All depots</option>
                {depots.map((depot) => (
                  <option key={depot} value={depot}>
                    {depot}
                  </option>
                ))}
              </select>
            </div>
            <div className="space-y-1">
              <Label htmlFor="filter-status">Vehicle status</Label>
              <select
                id="filter-status"
                value={filters.status ?? ""}
                onChange={(e) =>
                  setFilters((f) => ({
                    ...f,
                    status: (e.target.value as VehicleStatus) || undefined,
                  }))
                }
                className="flex h-9 w-full rounded-md border border-input bg-background/60 px-3 py-1 text-sm text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              >
                {VEHICLE_STATUS_OPTIONS.map((opt) => (
                  <option key={opt.label} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>
            </div>
            <div className="flex items-end">
              <Button type="button" variant="secondary" className="w-full" onClick={resetFilters}>
                Reset Filters
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>

      {/* API Error State */}
      {hasApiError && (
        <Card className="border-amber-500/40 bg-amber-500/10" role="alert">
          <CardContent className="flex flex-col gap-2 p-5 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <p className="text-sm font-semibold text-amber-200">
                Unable to load dashboard metrics from the backend API
              </p>
              <p className="text-xs text-amber-200/80">
                {(summaryQuery.error as Error)?.message ??
                  "Ensure FastAPI is running and backend/.env DATABASE_URL is configured."}
              </p>
            </div>
            <Button variant="outline" size="sm" onClick={handleRefreshAll}>
              Retry
            </Button>
          </CardContent>
        </Card>
      )}

      {/* Empty DB Seed Workflow */}
      {hasNoData && (
        <EmptyState
          icon={Database}
          title="No persisted fleet records found"
          description="Your PostgreSQL database is connected but currently empty. You can load an explicitly labeled DEMO dataset (6 vehicles, 2 charging stations, 6 deliveries) to explore the Command Center."
          action={
            <div className="flex flex-col items-center gap-2">
              <Button onClick={() => seedMutation.mutate()} disabled={seedMutation.isPending}>
                <Database className="h-4 w-4" />
                {seedMutation.isPending ? "Seeding Demo Data…" : "Seed Demo Data (Labeled DEMO)"}
              </Button>
              {seedMutation.isError && (
                <p className="text-xs text-red-300">
                  Failed to seed demo data: {(seedMutation.error as Error).message}
                </p>
              )}
              {seedMutation.isSuccess && (
                <p className="text-xs text-emerald-300">{seedMutation.data.message}</p>
              )}
            </div>
          }
        />
      )}

      {/* 8 KPI Cards */}
      <section aria-label="Key performance indicators" className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {summaryQuery.isLoading ? (
          Array.from({ length: 8 }).map((_, idx) => (
            <Card key={idx}>
              <CardContent className="space-y-2 p-5">
                <Skeleton className="h-3.5 w-28" />
                <Skeleton className="h-7 w-20" />
                <Skeleton className="h-3 w-36" />
              </CardContent>
            </Card>
          ))
        ) : (
          <>
            <StatCard
              label="Total Vehicles"
              value={kpis ? kpis.total_vehicles.toLocaleString() : "—"}
              hint="Persisted EV fleet records"
              icon={Truck}
            />
            <StatCard
              label="Available Vehicles"
              value={kpis ? kpis.available_vehicles.toLocaleString() : "—"}
              hint="Status: available for dispatch"
              icon={CheckCircle2}
            />
            <StatCard
              label="Active Deliveries"
              value={kpis ? kpis.active_deliveries.toLocaleString() : "—"}
              hint="Assigned or in transit"
              icon={PackageCheck}
            />
            <StatCard
              label="Completed Deliveries"
              value={kpis ? kpis.completed_deliveries.toLocaleString() : "—"}
              hint="Status: delivered"
              icon={CheckCircle2}
            />
            <StatCard
              label="Total Energy (Stored)"
              value={kpis ? `${kpis.total_energy_kwh.toLocaleString()} kWh` : "—"}
              hint="Usable pack kWh × current SoC"
              icon={Zap}
            />
            <StatCard
              label="Charging Vehicles"
              value={kpis ? kpis.charging_vehicles.toLocaleString() : "—"}
              hint="Status: charging"
              icon={BatteryCharging}
            />
            <StatCard
              label="Low Battery Alerts"
              value={kpis ? kpis.low_battery_alerts.toLocaleString() : "—"}
              hint={`SoC ≤ ${kpis?.low_battery_threshold_pct ?? 25}% threshold`}
              icon={AlertTriangle}
            />
            <StatCard
              label="Charger Utilization"
              value={kpis ? `${kpis.charger_utilization_pct.toFixed(1)}%` : "—"}
              hint="Occupied ÷ total station ports"
              icon={Gauge}
            />
          </>
        )}
      </section>

      {/* Charts Grid */}
      <ErrorBoundary fallbackTitle="Chart rendering error">
        <div className="grid gap-4 lg:grid-cols-3">
          <div className="lg:col-span-2">
            <EnergyTrendsChart data={energyQuery.data} isLoading={energyQuery.isLoading} />
          </div>
          <DeliveryStatusChart
            data={deliveryStatusQuery.data}
            isLoading={deliveryStatusQuery.isLoading}
          />
        </div>

        <div className="grid gap-4 lg:grid-cols-3">
          <div className="lg:col-span-2">
            <BatteryDistributionChart
              data={batteryQuery.data}
              isLoading={batteryQuery.isLoading}
            />
          </div>
          <AlertsPanel data={alertsQuery.data} isLoading={alertsQuery.isLoading} />
        </div>
      </ErrorBoundary>

      {/* Vehicle Activity Table */}
      <ErrorBoundary fallbackTitle="Vehicle activity table error">
        <VehicleActivityTable data={activityQuery.data} isLoading={activityQuery.isLoading} />
      </ErrorBoundary>
    </div>
  );
}
