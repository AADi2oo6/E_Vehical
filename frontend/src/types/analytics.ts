export interface MetricDefinition {
  metric: string;
  formula: string;
  denominator: string;
  unit: string;
}

export interface AnalyticsKpis {
  total_vehicles: number;
  fleet_utilization_pct: number | null;
  average_battery_soc_pct: number | null;
  total_stored_energy_kwh: number;
  total_delivered_count: number;
  total_deliveries_count: number;
  delivery_punctuality_pct: number | null;
  charging_sessions_count: number;
  total_charging_energy_kwh: number;
  charging_efficiency_assumption_pct: number;
}

export interface SavingsComparisonItem {
  metric: string;
  unit: string;
  baseline_value: number;
  optimized_value: number;
  absolute_diff: number;
  percent_change: number | null;
  note?: string | null;
}

export interface AnalyticsOverviewResponse {
  has_data: boolean;
  generated_at: string;
  kpis: AnalyticsKpis;
  metric_definitions: MetricDefinition[];
  energy_breakdown: Array<{ category: string; energy_kwh: number }>;
  comparison: {
    source_run_id: string;
    source_run_code: string;
    scenario_type: string;
    is_simulated: boolean;
    items: SavingsComparisonItem[];
  } | null;
  explainability: {
    allocation_run_code?: string | null;
    assignment_explanations: Array<Record<string, unknown>>;
    objective_breakdown?: Record<string, unknown> | null;
    routing_plan_code?: string | null;
    route_conflicts: Array<Record<string, unknown>>;
    unserved_deliveries: Array<Record<string, unknown>>;
    charging_schedule_code?: string | null;
    unscheduled_charging: Array<Record<string, unknown>>;
  };
  available_run_ids: Array<{ id: string; code: string }>;
  assumptions: string[];
}
