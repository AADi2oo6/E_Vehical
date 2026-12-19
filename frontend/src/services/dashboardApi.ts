import { httpClient } from "@/lib/http";
import type {
  BatteryDistributionResponse,
  DashboardAlertsResponse,
  DashboardFilters,
  DashboardSummaryResponse,
  DeliveryStatusResponse,
  DemoSeedResponse,
  EnergyTrendsResponse,
  VehicleActivityResponse,
} from "@/types/dashboard";

function toParams(filters?: DashboardFilters) {
  if (!filters) return undefined;
  const params: Record<string, string> = {};
  if (filters.date_from) params.date_from = `${filters.date_from}T00:00:00Z`;
  if (filters.date_to) params.date_to = `${filters.date_to}T23:59:59Z`;
  if (filters.depot) params.depot = filters.depot;
  if (filters.status) params.status = filters.status;
  return params;
}

export const dashboardApi = {
  getSummary: async (filters?: DashboardFilters) => {
    const { data } = await httpClient.get<DashboardSummaryResponse>("/dashboard/summary", {
      params: toParams(filters),
    });
    return data;
  },
  getEnergyTrends: async (filters?: DashboardFilters) => {
    const { data } = await httpClient.get<EnergyTrendsResponse>("/dashboard/energy-trends", {
      params: toParams({
        date_from: filters?.date_from,
        date_to: filters?.date_to,
        depot: filters?.depot,
      }),
    });
    return data;
  },
  getBatteryDistribution: async (filters?: DashboardFilters) => {
    const { data } = await httpClient.get<BatteryDistributionResponse>(
      "/dashboard/battery-distribution",
      {
        params: toParams({
          depot: filters?.depot,
          status: filters?.status,
        }),
      },
    );
    return data;
  },
  getDeliveryStatus: async (filters?: DashboardFilters) => {
    const { data } = await httpClient.get<DeliveryStatusResponse>("/dashboard/delivery-status", {
      params: toParams({
        date_from: filters?.date_from,
        date_to: filters?.date_to,
        depot: filters?.depot,
      }),
    });
    return data;
  },
  getActivity: async (filters?: DashboardFilters, limit = 15, offset = 0) => {
    const { data } = await httpClient.get<VehicleActivityResponse>("/dashboard/activity", {
      params: {
        ...toParams({
          depot: filters?.depot,
          status: filters?.status,
        }),
        limit,
        offset,
      },
    });
    return data;
  },
  getAlerts: async (depot?: string, limit = 12) => {
    const { data } = await httpClient.get<DashboardAlertsResponse>("/dashboard/alerts", {
      params: {
        ...(depot ? { depot } : {}),
        limit,
      },
    });
    return data;
  },
  seedDemoData: async () => {
    const { data } = await httpClient.post<DemoSeedResponse>("/dashboard/seed-demo");
    return data;
  },
};
