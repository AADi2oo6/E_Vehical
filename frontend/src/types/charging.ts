import type { GeoPoint } from "@/types/fleet";

export interface ChargerRecord {
  id: string;
  station_id: string;
  charger_code: string;
  connector_type: string;
  max_power_kw: number;
  is_available: boolean;
}

export interface ChargingStationRecord {
  id: string;
  station_code: string;
  name: string;
  operator: string;
  address: string;
  location: GeoPoint | null;
  connector_types: string;
  total_ports: number;
  available_ports: number;
  max_power_kw: number;
  station_power_capacity_kw: number;
  cost_per_kwh: number;
  peak_tariff_per_kwh?: number | null;
  opening_hour_utc: number;
  closing_hour_utc: number;
  is_depot_private: boolean;
  status: "operational" | "degraded" | "offline" | "maintenance";
  chargers: ChargerRecord[];
}

export interface StationListResponse {
  items: ChargingStationRecord[];
  total: number;
}

export interface ScheduledChargingSlot {
  vehicle_id: string;
  vehicle_registration: string;
  station_id: string;
  station_code: string;
  charger_id: string;
  charger_code: string;
  start_time: string;
  end_time: string;
  slots_required: number;
  energy_kwh: number;
  estimated_cost: number;
  wait_minutes: number;
  ending_soc_pct: number;
}

export interface ChargingScheduleResponse {
  schedule_id: string;
  schedule_code: string;
  solver_status: string;
  scheduled_count: number;
  unscheduled_count: number;
  total_energy_kwh: number;
  total_estimated_cost: number;
  total_wait_minutes: number;
  runtime_ms: number;
  scheduled: ScheduledChargingSlot[];
  unscheduled: Array<{
    vehicle_id: string;
    vehicle_registration: string;
    reasons: string[];
  }>;
}

export interface CoordinateJobResponse {
  coordination_id: string;
  feasible_count: number;
  requires_charging_count: number;
  unserved_count: number;
  items: Array<{
    delivery_id: string;
    delivery_reference: string;
    status: "feasible" | "requires_charging" | "unserved";
    vehicle_registration?: string | null;
    reason: string;
  }>;
  charging_schedule?: ChargingScheduleResponse | null;
}

export interface ReservationRecord {
  id: string;
  station_id: string;
  charger_id: string;
  vehicle_id: string;
  start_time: string;
  end_time: string;
  energy_kwh: number;
  estimated_cost: number;
  status: string;
}
