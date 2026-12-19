export type VehicleStatus = "available" | "en_route" | "charging" | "maintenance" | "offline";
export type DeliveryStatus = "pending" | "assigned" | "in_transit" | "delivered" | "cancelled";

export interface DashboardFilters {
  date_from?: string;
  date_to?: string;
  depot?: string;
  status?: VehicleStatus | "";
}

export interface DashboardKpis {
  total_vehicles: number;
  available_vehicles: number;
  active_deliveries: number;
  completed_deliveries: number;
  total_energy_kwh: number;
  charging_vehicles: number;
  low_battery_alerts: number;
  charger_utilization_pct: number;
  low_battery_threshold_pct: number;
}

export interface DashboardSummaryResponse {
  kpis: DashboardKpis;
  has_data: boolean;
  available_depots: string[];
  generated_at: string;
  is_simulated: boolean;
  energy_metric_note: string;
}

export interface EnergyTrendPoint {
  date: string;
  energy_kwh: number;
  deliveries_count: number;
  is_estimated: boolean;
}

export interface EnergyTrendsResponse {
  points: EnergyTrendPoint[];
  total_energy_kwh: number;
  has_data: boolean;
  generated_at: string;
  is_simulated: boolean;
  note: string;
}

export interface BatteryDistributionBucket {
  bucket: string;
  min_soc: number;
  max_soc: number;
  count: number;
}

export interface BatteryDistributionResponse {
  buckets: BatteryDistributionBucket[];
  total_vehicles: number;
  average_soc_pct: number | null;
  has_data: boolean;
  generated_at: string;
}

export interface DeliveryStatusCount {
  status: DeliveryStatus;
  count: number;
}

export interface DeliveryStatusResponse {
  items: DeliveryStatusCount[];
  total_deliveries: number;
  has_data: boolean;
  generated_at: string;
}

export interface VehicleActivityRow {
  id: string;
  fleet_code: string;
  vehicle_name: string;
  battery_spec_name: string;
  usable_capacity_kwh: number;
  current_soc_pct: number;
  soh_pct: number;
  stored_energy_kwh: number;
  status: VehicleStatus;
  depot_name: string | null;
  active_delivery_count: number;
  odometer_km: number;
  updated_at: string;
}

export interface VehicleActivityResponse {
  items: VehicleActivityRow[];
  total: number;
  limit: number;
  offset: number;
  generated_at: string;
}

export interface DashboardAlert {
  id: string;
  severity: "critical" | "warning" | "info";
  category: "battery" | "charger" | "maintenance";
  title: string;
  message: string;
  resource_code: string;
  created_at: string;
}

export interface DashboardAlertsResponse {
  items: DashboardAlert[];
  total: number;
  generated_at: string;
}

export interface DemoSeedResponse {
  status: "seeded" | "already_populated";
  is_demo_data: boolean;
  message: string;
  battery_specs_created: number;
  vehicles_created: number;
  charging_stations_created: number;
  deliveries_created: number;
}
