import type { ApiErrorResponse, HealthResponse } from "@/types/domain";

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || "http://localhost:8000/api/v1").replace(
  /\/+$/,
  "",
);

export class ApiClientError extends Error {
  code: string;
  status: number;
  requestId?: string | null;

  constructor(message: string, status: number, code = "HTTP_ERROR", requestId?: string | null) {
    super(message);
    this.name = "ApiClientError";
    this.status = status;
    this.code = code;
    this.requestId = requestId;
  }
}

export async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const url = `${API_BASE_URL}${path.startsWith("/") ? path : `/${path}`}`;
  const response = await fetch(url, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...init?.headers,
    },
  });

  if (!response.ok) {
    let message = `Request failed with status ${response.status}`;
    let code = `HTTP_${response.status}`;
    let requestId: string | null | undefined;
    try {
      const payload = (await response.json()) as ApiErrorResponse;
      if (payload?.error) {
        message = payload.error.message;
        code = payload.error.code;
        requestId = payload.error.request_id;
      }
    } catch {
      // keep fallback error details
    }
    throw new ApiClientError(message, response.status, code, requestId);
  }

  return (await response.json()) as T;
}

export function fetchHealth(deep = false): Promise<HealthResponse> {
  return apiFetch<HealthResponse>(`/health${deep ? "?deep=true" : ""}`);
}

export { API_BASE_URL };
