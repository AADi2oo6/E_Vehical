import { httpClient } from "@/lib/http";
import type { VehicleStatus } from "@/types/dashboard";
import type {
  CsvCommitResponse,
  CsvPreviewResponse,
  VehicleListResponse,
  VehiclePayload,
  VehicleRecord,
} from "@/types/fleet";

export interface VehicleQueryParams {
  search?: string;
  status?: VehicleStatus | "";
  depot?: string;
  sort_by?: string;
  sort_order?: "asc" | "desc";
  limit?: number;
  offset?: number;
}

export const fleetApi = {
  list: async (params?: VehicleQueryParams) => {
    const cleaned: Record<string, string | number> = {};
    if (params?.search) cleaned.search = params.search;
    if (params?.status) cleaned.status = params.status;
    if (params?.depot) cleaned.depot = params.depot;
    if (params?.sort_by) cleaned.sort_by = params.sort_by;
    if (params?.sort_order) cleaned.sort_order = params.sort_order;
    if (params?.limit !== undefined) cleaned.limit = params.limit;
    if (params?.offset !== undefined) cleaned.offset = params.offset;
    const { data } = await httpClient.get<VehicleListResponse>("/vehicles", { params: cleaned });
    return data;
  },
  create: async (payload: VehiclePayload) => {
    const { data } = await httpClient.post<VehicleRecord>("/vehicles", payload);
    return data;
  },
  update: async (id: string, payload: Partial<VehiclePayload>) => {
    const { data } = await httpClient.patch<VehicleRecord>(`/vehicles/${id}`, payload);
    return data;
  },
  remove: async (id: string) => {
    await httpClient.delete(`/vehicles/${id}`);
  },
  previewCsv: async (file: File) => {
    const form = new FormData();
    form.append("file", file);
    const { data } = await httpClient.post<CsvPreviewResponse>("/vehicles/import/preview", form, {
      headers: { "Content-Type": "multipart/form-data" },
    });
    return data;
  },
  commitCsv: async (file: File) => {
    const form = new FormData();
    form.append("file", file);
    const { data } = await httpClient.post<CsvCommitResponse>("/vehicles/import/commit", form, {
      headers: { "Content-Type": "multipart/form-data" },
    });
    return data;
  },
};
