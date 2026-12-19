import { httpClient } from "@/lib/http";
import type {
  SimulationRequest,
  SimulationRunListResponse,
  SimulationRunResponse,
} from "@/types/simulation";

export const simulationApi = {
  run: async (payload: SimulationRequest) => {
    const { data } = await httpClient.post<SimulationRunResponse>("/simulation/run", payload);
    return data;
  },
  listRuns: async (limit = 10) => {
    const { data } = await httpClient.get<SimulationRunListResponse>("/simulation/runs", {
      params: { limit },
    });
    return data;
  },
};
