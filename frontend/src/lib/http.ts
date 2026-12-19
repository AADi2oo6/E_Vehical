import axios, { AxiosError } from "axios";
import { API_BASE_URL, ApiClientError } from "@/lib/api";
import type { ApiErrorResponse } from "@/types/domain";

export const httpClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 15000,
  headers: {
    "Content-Type": "application/json",
  },
});

httpClient.interceptors.request.use((config) => {
  const token = window.localStorage.getItem("voltroute_token");
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

httpClient.interceptors.response.use(
  (response) => response,
  (error: AxiosError<ApiErrorResponse>) => {
    const status = error.response?.status ?? 0;
    const payload = error.response?.data;
    const message =
      payload?.error?.message ||
      error.message ||
      "Unable to reach VoltRoute AI backend API.";
    const code = payload?.error?.code || (status ? `HTTP_${status}` : "NETWORK_ERROR");
    const requestId = payload?.error?.request_id;
    return Promise.reject(new ApiClientError(message, status, code, requestId));
  },
);
