import { httpClient } from "@/lib/http";
import type { DeliveryStatus } from "@/types/dashboard";
import type {
  CsvCommitResponse,
  CsvPreviewResponse,
  DeliveryListResponse,
  DeliveryPayload,
  DeliveryPriority,
  DeliveryRecord,
} from "@/types/fleet";

export interface DeliveryQueryParams {
  search?: string;
  status?: DeliveryStatus | "";
  priority?: DeliveryPriority | "";
  sort_by?: string;
  sort_order?: "asc" | "desc";
  limit?: number;
  offset?: number;
}

export const deliveryApi = {
  list: async (params?: DeliveryQueryParams) => {
    const cleaned: Record<string, string | number> = {};
    if (params?.search) cleaned.search = params.search;
    if (params?.status) cleaned.status = params.status;
    if (params?.priority) cleaned.priority = params.priority;
    if (params?.sort_by) cleaned.sort_by = params.sort_by;
    if (params?.sort_order) cleaned.sort_order = params.sort_order;
    if (params?.limit !== undefined) cleaned.limit = params.limit;
    if (params?.offset !== undefined) cleaned.offset = params.offset;
    const { data } = await httpClient.get<DeliveryListResponse>("/deliveries", { params: cleaned });
    return data;
  },
  create: async (payload: DeliveryPayload) => {
    const { data } = await httpClient.post<DeliveryRecord>("/deliveries", payload);
    return data;
  },
  update: async (id: string, payload: Partial<DeliveryPayload>) => {
    const { data } = await httpClient.patch<DeliveryRecord>(`/deliveries/${id}`, payload);
    return data;
  },
  remove: async (id: string) => {
    await httpClient.delete(`/deliveries/${id}`);
  },
  previewCsv: async (file: File) => {
    const form = new FormData();
    form.append("file", file);
    const { data } = await httpClient.post<CsvPreviewResponse>(
      "/deliveries/import/preview",
      form,
      { headers: { "Content-Type": "multipart/form-data" } },
    );
    return data;
  },
  commitCsv: async (file: File) => {
    const form = new FormData();
    form.append("file", file);
    const { data } = await httpClient.post<CsvCommitResponse>("/deliveries/import/commit", form, {
      headers: { "Content-Type": "multipart/form-data" },
    });
    return data;
  },
};
