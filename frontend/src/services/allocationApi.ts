import { httpClient } from "@/lib/http";
import type {
  AllocationCandidatesResponse,
  AllocationRunListResponse,
  AllocationRunResponse,
  AllocationWeights,
} from "@/types/allocation";

export const allocationApi = {
  getCandidates: async () => {
    const { data } = await httpClient.get<AllocationCandidatesResponse>("/allocation/candidates");
    return data;
  },
  optimize: async (weights: AllocationWeights) => {
    const { data } = await httpClient.post<AllocationRunResponse>("/allocation/optimize", {
      weights,
    });
    return data;
  },
  listRuns: async (limit = 10) => {
    const { data } = await httpClient.get<AllocationRunListResponse>("/allocation/runs", {
      params: { limit },
    });
    return data;
  },
  approveRun: async (runId: string, reviewer_note?: string) => {
    const { data } = await httpClient.post<AllocationRunResponse>(
      `/allocation/runs/${runId}/approve`,
      { reviewer_note: reviewer_note || null },
    );
    return data;
  },
  rejectRun: async (runId: string, reviewer_note?: string) => {
    const { data } = await httpClient.post<AllocationRunResponse>(
      `/allocation/runs/${runId}/reject`,
      { reviewer_note: reviewer_note || null },
    );
    return data;
  },
};
