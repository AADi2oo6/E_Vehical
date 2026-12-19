import type { DeliveryStatus, VehicleStatus } from "@/types/dashboard";

export type DeliveryPriority = "low" | "normal" | "high" | "critical";

export interface GeoPoint {
  latitude: number;
  longitude: number;
}

export interface VehicleRecord {
  id: string;
  fleet_code: string;
  registration: string;
  vin: string;
  make: string;
  model: string;
  model_year: number;
  battery_capacity_kwh: number;
  usable_capacity_kwh: number;
  consumption_kwh_per_km: number;
  soc_pct: number;
  soh_pct: number;
  payload_capacity_kg: number;
  cargo_volume_m3: number;
  odometer_km: number;
  connector_type: string;
  depot_name: string | null;
  status: VehicleStatus;
  current_location: GeoPoint | null;
  active_delivery_count: number;
  battery_spec_id: string;
  created_at: string;
  updated_at: string;
}

export interface VehiclePayload {
  registration: string;
  make?: string;
  model: string;
  model_year?: number;
  battery_capacity_kwh: number;
  consumption_kwh_per_km: number;
  soc_pct: number;
  soh_pct: number;
  payload_capacity_kg: number;
  connector_type: string;
  depot_name?: string | null;
  status: VehicleStatus;
  current_location?: GeoPoint | null;
}

export interface VehicleListResponse {
  items: VehicleRecord[];
  total: number;
  limit: number;
  offset: number;
}

export interface DeliveryRecord {
  id: string;
  reference_code: string;
  customer_name: string;
  pickup_address: string;
  dropoff_address: string;
  pickup_coordinates: GeoPoint | null;
  dropoff_coordinates: GeoPoint | null;
  package_weight_kg: number;
  volume_m3: number;
  service_time_minutes: number;
  earliest_delivery: string;
  latest_delivery: string;
  priority: DeliveryPriority;
  status: DeliveryStatus;
  notes: string | null;
  assigned_vehicle_id: string | null;
  assigned_vehicle_code: string | null;
  created_at: string;
  updated_at: string;
}

export interface DeliveryPayload {
  reference_code?: string;
  customer_name: string;
  pickup_address: string;
  dropoff_address: string;
  pickup_coordinates: GeoPoint;
  dropoff_coordinates: GeoPoint;
  package_weight_kg: number;
  service_time_minutes: number;
  earliest_delivery: string;
  latest_delivery: string;
  priority: DeliveryPriority;
  status: DeliveryStatus;
  notes?: string | null;
  assigned_vehicle_id?: string | null;
}

export interface DeliveryListResponse {
  items: DeliveryRecord[];
  total: number;
  limit: number;
  offset: number;
}

export interface CsvRowError {
  row_number: number;
  field?: string | null;
  message: string;
}

export interface CsvPreviewResponse {
  filename: string;
  total_rows: number;
  valid_rows: number;
  duplicate_rows: number;
  invalid_rows: number;
  errors: CsvRowError[];
  preview: Array<Record<string, unknown>>;
  duplicate_keys: string[];
}

export interface CsvCommitResponse {
  filename: string;
  total_rows: number;
  imported_count: number;
  skipped_duplicates: number;
  skipped_invalid: number;
  errors: CsvRowError[];
}
