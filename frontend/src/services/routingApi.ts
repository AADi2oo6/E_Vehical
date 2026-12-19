import { httpClient } from "@/lib/http";
import type {
  RoutePlanListResponse,
  RoutePlanResponse,
  RoutingOptimizeRequest,
  RoutingStatusResponse,
} from "@/types/routing";

export const routingApi = {
  getStatus: async () => {
    const { data } = await httpClient.get<RoutingStatusResponse>("/routing/status");
    return data;
  },
  optimize: async (payload: RoutingOptimizeRequest) => {
    const { data } = await httpClient.post<RoutePlanResponse>("/routing/optimize", payload);
    return data;
  },
  listPlans: async (limit = 10) => {
    const { data } = await httpClient.get<RoutePlanListResponse>("/routing/plans", {
      params: { limit },
    });
    return data;
  },
  getPlan: async (planId: string) => {
    const { data } = await httpClient.get<RoutePlanResponse>(`/routing/plans/${planId}`);
    return data;
  },
};
