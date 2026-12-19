import { API_BASE_URL } from "@/lib/api";
import { httpClient } from "@/lib/http";
import type { AnalyticsOverviewResponse } from "@/types/analytics";

export const analyticsApi = {
  getOverview: async (params?: { run_id?: string; date_from?: string; date_to?: string }) => {
    const cleaned: Record<string, string> = {};
    if (params?.run_id) cleaned.run_id = params.run_id;
    if (params?.date_from) cleaned.date_from = `${params.date_from}T00:00:00Z`;
    if (params?.date_to) cleaned.date_to = `${params.date_to}T23:59:59Z`;
    const { data } = await httpClient.get<AnalyticsOverviewResponse>("/analytics/overview", {
      params: cleaned,
    });
    return data;
  },
  getCsvExportUrl: (runId?: string) =>
    `${API_BASE_URL}/analytics/export/csv${runId ? `?run_id=${encodeURIComponent(runId)}` : ""}`,
  getPdfExportUrl: (runId?: string) =>
    `${API_BASE_URL}/analytics/export/pdf${runId ? `?run_id=${encodeURIComponent(runId)}` : ""}`,
};
