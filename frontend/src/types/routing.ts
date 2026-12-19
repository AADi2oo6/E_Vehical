import type { GeoPoint } from "@/types/fleet";

export interface RoutingOptimizeRequest {
  vehicle_ids?: string[];
  delivery_ids?: string[];
  battery_reserve_pct: number;
  use_payload_factor: boolean;
  allow_fallback_estimate: boolean;
}

export interface RouteStopDetail {
  sequence: number;
  stop_type: "depot_start" | "pickup" | "dropoff" | "depot_end";
  delivery_id?: string | null;
  delivery_reference?: string | null;
  location: GeoPoint;
  cumulative_distance_km: number;
  estimated_arrival_minutes: number;
  service_time_minutes: number;
  load_kg: number;
  estimated_soc_pct: number;
}

export interface VehicleRoutePlan {
  vehicle_id: string;
  vehicle_registration: string;
  total_distance_km: number;
  estimated_duration_minutes: number;
  estimated_energy_kwh: number;
  starting_soc_pct: number;
  ending_soc_pct: number;
  stops: RouteStopDetail[];
  geometry_geojson: Array<[number, number]>;
  geometry_source: string;
}

export interface UnservedDelivery {
  delivery_id: string;
  delivery_reference: string;
  reasons: string[];
}

export interface RevalidationConflict {
  delivery_id: string;
  delivery_reference: string;
  preassigned_vehicle_id?: string | null;
  issue: string;
}

export interface RoutePlanResponse {
  plan_id: string;
  plan_code: string;
  solver_status: string;
  distance_source: "osrm" | "fallback_estimated_not_road";
  fallback_warning?: string | null;
  input_version: string;
  runtime_ms: number;
  total_distance_km: number;
  total_duration_minutes: number;
  total_energy_kwh: number;
  served_deliveries_count: number;
  unserved_deliveries_count: number;
  routes: VehicleRoutePlan[];
  unserved: UnservedDelivery[];
  revalidation_conflicts: RevalidationConflict[];
  created_at: string;
}

export interface RoutePlanListResponse {
  items: RoutePlanResponse[];
  total: number;
}

export interface RoutingStatusResponse {
  osrm_base_url: string;
  timeout_seconds: number;
  cache_ttl_seconds: number;
  cache_entries: number;
}
