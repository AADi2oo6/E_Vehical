export interface BatteryVehicleSummary {
  vehicle_id: string;
  registration: string;
  model: string;
  soc_pct: number;
  vehicle_soh_pct: number;
  measured_soh_pct: number | null;
  is_soh_measured: boolean;
  usable_capacity_kwh: number;
  available_energy_kwh: number;
  estimated_range_km: number;
  latest_temperature_c: number | null;
  charging_cycles: number | null;
  alert_level: "ok" | "warning" | "critical";
  charging_recommendation: string | null;
}

export interface BatteryAlert {
  vehicle_id: string;
  registration: string;
  severity: "critical" | "warning";
  title: string;
  message: string;
}

export interface ActiveModelInfo {
  model_version: string;
  model_type: "deterministic_baseline" | "xgboost_ml";
  labeled_sample_count: number;
  min_samples_for_ml: number;
  validation_mae_kwh?: number | null;
  validation_rmse_kwh?: number | null;
  test_mae_kwh?: number | null;
  test_rmse_kwh?: number | null;
  trained_at?: string | null;
  limitations: string;
}

export interface BatteryOverviewResponse {
  total_vehicles: number;
  average_soc_pct: number | null;
  measured_soh_vehicle_count: number;
  total_usable_energy_kwh: number;
  low_range_alerts_count: number;
  telemetry_record_count: number;
  active_model: ActiveModelInfo;
  vehicles: BatteryVehicleSummary[];
  alerts: BatteryAlert[];
  generated_at: string;
}

export interface BatteryTrendPoint {
  date: string;
  energy_consumed_kwh: number;
  avg_soc_pct: number;
  sample_count: number;
}

export interface BatteryTrendsResponse {
  points: BatteryTrendPoint[];
  has_data: boolean;
  generated_at: string;
}

export interface BatteryPredictRequest {
  vehicle_id: string;
  route_distance_km: number;
  payload_kg: number;
  temperature_c: number;
  avg_speed_kmh: number;
  reserve_soc_pct: number;
}

export interface BatteryPredictResponse {
  vehicle_id: string;
  registration: string;
  model_version: string;
  data_source: string;
  confidence: "high" | "medium" | "baseline";
  predicted_energy_kwh: number;
  estimated_range_km: number;
  starting_soc_pct: number;
  post_trip_soc_pct: number;
  is_soh_measured: boolean;
  measured_soh_pct: number | null;
  feasible_with_reserve: boolean;
  charging_recommendation: string | null;
  limitations: string;
}

export interface BatteryTrainResponse {
  status: "trained" | "insufficient_data";
  message: string;
  model_info: ActiveModelInfo;
}
