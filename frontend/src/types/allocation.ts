import type { DeliveryStatus, VehicleStatus } from "@/types/dashboard";
import type { DeliveryPriority } from "@/types/fleet";

export type ApprovalStatus = "pending_review" | "approved" | "rejected";

export interface AllocationWeights {
  energy_weight: number;
  distance_weight: number;
  cost_weight: number;
  unassigned_penalty: number;
  battery_reserve_pct: number;
  avg_speed_kmh: number;
}

export interface AssignmentDecision {
  delivery_id: string;
  delivery_reference: string;
  vehicle_id: string;
  vehicle_registration: string;
  priority: DeliveryPriority;
  package_weight_kg: number;
  deadhead_km: number;
  trip_km: number;
  total_distance_km: number;
  estimated_energy_kwh: number;
  estimated_cost: number;
  estimated_travel_minutes: number;
  starting_soc_pct: number;
  post_trip_soc_pct: number;
  reserve_margin_kwh: number;
  explanation: string;
}

export interface UnassignedDeliveryReason {
  delivery_id: string;
  delivery_reference: string;
  priority: DeliveryPriority;
  package_weight_kg: number;
  reasons: string[];
}

export interface ObjectiveBreakdown {
  total_scaled_cost: number;
  energy_term: number;
  distance_term: number;
  cost_term: number;
  unassigned_penalty_term: number;
  total_energy_kwh: number;
  total_distance_km: number;
  total_estimated_cost: number;
}

export interface AllocationRunResponse {
  run_id: string;
  run_code: string;
  solver_name: string;
  solver_status: string;
  approval_status: ApprovalStatus;
  assigned_count: number;
  unassigned_count: number;
  runtime_ms: number;
  weights: AllocationWeights;
  assignments: AssignmentDecision[];
  unassigned: UnassignedDeliveryReason[];
  objective_breakdown: ObjectiveBreakdown;
  scope_note: string;
  reviewer_note?: string | null;
  reviewed_at?: string | null;
  created_at: string;
}

export interface CandidatePairSummary {
  vehicle_id: string;
  vehicle_registration: string;
  delivery_id: string;
  delivery_reference: string;
  feasible: boolean;
  reasons: string[];
  estimated_distance_km?: number | null;
  estimated_energy_kwh?: number | null;
  post_trip_soc_pct?: number | null;
}

export interface AllocationCandidatesResponse {
  unassigned_deliveries: Array<{
    id: string;
    reference_code: string;
    customer_name: string;
    package_weight_kg: number;
    priority: DeliveryPriority;
    status: DeliveryStatus;
    earliest_delivery: string;
    latest_delivery: string;
  }>;
  vehicles: Array<{
    id: string;
    registration: string;
    model: string;
    status: VehicleStatus;
    soc_pct: number;
    soh_pct: number;
    payload_capacity_kg: number;
    battery_capacity_kwh: number;
    consumption_kwh_per_km: number;
  }>;
  feasible_pair_count: number;
  infeasible_pair_count: number;
  pair_checks: CandidatePairSummary[];
}

export interface AllocationRunListResponse {
  items: AllocationRunResponse[];
  total: number;
}
