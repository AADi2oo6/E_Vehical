export type ServiceCheckStatus = "ok" | "degraded" | "not_configured" | "unavailable";

export interface ServiceCheck {
  status: ServiceCheckStatus;
  detail?: string | null;
}

export interface HealthResponse {
  status: "ok" | "degraded";
  service: string;
  environment: string;
  version: string;
  timestamp: string;
  checks: Record<string, ServiceCheck>;
}

export interface ApiErrorDetail {
  field?: string | null;
  message: string;
}

export interface ApiErrorResponse {
  error: {
    code: string;
    message: string;
    request_id?: string | null;
    details: ApiErrorDetail[];
  };
}
