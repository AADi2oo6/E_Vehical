export type ScenarioType =
  | "baseline_only"
  | "traffic_delay"
  | "urgent_delivery"
  | "charger_outage"
  | "low_battery"
  | "peak_charging_demand"
  | "fleet_size_change";

export interface SimulationRequest {
  scenario_type: ScenarioType;
  scenario_name: string;
  random_seed: number;
  horizon_minutes: number;
  traffic_delay_multiplier: number;
  initial_soc_drop_pct: number;
  charger_capacity_override?: number | null;
  fleet_size_delta: number;
  energy_cost_per_kwh: number;
}

export interface SimulationKpis {
  completed_deliveries: number;
  total_deliveries: number;
  completion_rate_pct: number;
  total_lateness_minutes: number;
  total_distance_km: number;
  total_energy_consumed_kwh: number;
  total_energy_charged_kwh: number;
  starting_fleet_energy_kwh: number;
  ending_fleet_energy_kwh: number;
  energy_balance_error_kwh: number;
  total_charger_wait_minutes: number;
  charger_utilization_pct: number;
  estimated_operating_cost: number;
  is_simulated: boolean;
}

export interface SimulationEvent {
  sim_minute: number;
  event_type: string;
  vehicle_code: string;
  description: string;
  is_simulated: boolean;
}

export interface VehicleAnimationFrame {
  sim_minute: number;
  vehicle_code: string;
  latitude: number;
  longitude: number;
  soc_pct: number;
  state: "idle" | "driving" | "charging" | "queued";
  is_simulated: boolean;
}

export interface SimulationRunResponse {
  run_id: string;
  run_code: string;
  scenario_type: ScenarioType;
  scenario_name: string;
  random_seed: number;
  horizon_minutes: number;
  status: string;
  is_simulated: boolean;
  disclaimer: string;
  baseline_kpis: SimulationKpis;
  optimized_kpis: SimulationKpis;
  comparison_delta: {
    completed_deliveries_delta: number;
    lateness_minutes_delta: number;
    distance_km_delta: number;
    energy_consumed_kwh_delta: number;
    charger_wait_minutes_delta: number;
    operating_cost_delta: number;
  };
  events: SimulationEvent[];
  frames: VehicleAnimationFrame[];
  created_at: string;
}

export interface SimulationRunListResponse {
  items: SimulationRunResponse[];
  total: number;
}
