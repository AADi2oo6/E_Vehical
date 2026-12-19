import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  BarChart3,
  BatteryCharging,
  CheckCircle2,
  Download,
  FileText,
  Gauge,
  Zap,
} from "lucide-react";
import { EmptyState } from "@/components/common/EmptyState";
import { LoadingState } from "@/components/common/LoadingState";
import { PageHeader } from "@/components/common/PageHeader";
import { StatCard } from "@/components/common/StatCard";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { analyticsApi } from "@/services/analyticsApi";

export function AnalyticsPage() {
  const [selectedRunId, setSelectedRunId] = useState("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");

  const query = useQuery({
    queryKey: ["analytics", "overview", selectedRunId, dateFrom, dateTo],
    queryFn: () =>
      analyticsApi.getOverview({
        run_id: selectedRunId || undefined,
        date_from: dateFrom || undefined,
        date_to: dateTo || undefined,
      }),
  });

  const data = query.data;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Analytics, Reports & Explainability"
        description="Transparent KPIs, baseline-vs-optimized comparisons, solver rationale, and CSV/PDF exports from persisted data."
        badge="Section 9"
        actions={
          <>
            <a href={analyticsApi.getCsvExportUrl(selectedRunId || undefined)} download>
              <Button variant="outline" size="sm">
                <Download className="h-4 w-4" />
                Export CSV
              </Button>
            </a>
            <a href={analyticsApi.getPdfExportUrl(selectedRunId || undefined)} download>
              <Button size="sm">
                <FileText className="h-4 w-4" />
                Export PDF
              </Button>
            </a>
          </>
        }
      />

      {/* Filter Bar */}
      <Card>
        <CardContent className="grid gap-3 p-4 sm:grid-cols-3">
          <div className="space-y-1">
            <Label htmlFor="an-run">Simulation Run</Label>
            <select
              id="an-run"
              value={selectedRunId}
              onChange={(e) => setSelectedRunId(e.target.value)}
              className="flex h-9 w-full rounded-md border border-input bg-background/60 px-3 py-1 text-sm text-foreground"
            >
              <option value="">Latest simulation run</option>
              {data?.available_run_ids.map((r) => (
                <option key={r.id} value={r.id}>
                  {r.code}
                </option>
              ))}
            </select>
          </div>
          <div className="space-y-1">
            <Label htmlFor="an-from">From Date</Label>
            <Input
              id="an-from"
              type="date"
              value={dateFrom}
              onChange={(e) => setDateFrom(e.target.value)}
            />
          </div>
          <div className="space-y-1">
            <Label htmlFor="an-to">To Date</Label>
            <Input
              id="an-to"
              type="date"
              value={dateTo}
              onChange={(e) => setDateTo(e.target.value)}
            />
          </div>
        </CardContent>
      </Card>

      {query.isLoading ? (
        <LoadingState rows={4} title="Loading analytics…" />
      ) : (
        <>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <StatCard
              label="Fleet Utilization"
              value={
                data?.kpis.fleet_utilization_pct !== null &&
                data?.kpis.fleet_utilization_pct !== undefined
                  ? `${data.kpis.fleet_utilization_pct}%`
                  : "—"
              }
              hint={`${data?.kpis.total_vehicles ?? 0} total vehicles`}
              icon={Gauge}
            />
            <StatCard
              label="Delivery Punctuality"
              value={
                data?.kpis.delivery_punctuality_pct !== null &&
                data?.kpis.delivery_punctuality_pct !== undefined
                  ? `${data.kpis.delivery_punctuality_pct}%`
                  : "—"
              }
              hint={`${data?.kpis.total_delivered_count ?? 0}/${data?.kpis.total_deliveries_count ?? 0} delivered`}
              icon={CheckCircle2}
            />
            <StatCard
              label="Avg Battery SoC"
              value={
                data?.kpis.average_battery_soc_pct !== null &&
                data?.kpis.average_battery_soc_pct !== undefined
                  ? `${data.kpis.average_battery_soc_pct}%`
                  : "—"
              }
              hint="Persisted fleet average"
              icon={BatteryCharging}
            />
            <StatCard
              label="Stored Energy"
              value={`${data?.kpis.total_stored_energy_kwh ?? 0} kWh`}
              hint={`Efficiency assumption: ${data?.kpis.charging_efficiency_assumption_pct ?? 90}%`}
              icon={Zap}
            />
          </div>

          <div className="grid gap-4 lg:grid-cols-2">
            {/* Energy Breakdown */}
            <Card>
              <CardHeader>
                <CardTitle>Energy Breakdown (kWh)</CardTitle>
                <CardDescription>Persisted stored, charged, and telemetry energy.</CardDescription>
              </CardHeader>
              <CardContent>
                <div className="h-60 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={data?.energy_breakdown ?? []}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#1e3152" />
                      <XAxis dataKey="category" stroke="#8fa3c0" fontSize={11} />
                      <YAxis stroke="#8fa3c0" fontSize={12} />
                      <Tooltip
                        contentStyle={{
                          backgroundColor: "#0c1527",
                          borderColor: "#1e3152",
                          color: "#e6edf7",
                        }}
                      />
                      <Bar dataKey="energy_kwh" fill="#38bdf8" radius={[6, 6, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </CardContent>
            </Card>

            {/* Baseline vs Optimized Table */}
            <Card>
              <CardHeader>
                <div className="flex items-center justify-between gap-2">
                  <div>
                    <CardTitle>Baseline vs Optimized Comparison</CardTitle>
                    <CardDescription>
                      {data?.comparison
                        ? `Run ${data.comparison.source_run_code} (${data.comparison.scenario_type})`
                        : "Run a simulation in /simulation to compare."}
                    </CardDescription>
                  </div>
                  {data?.comparison && <Badge variant="outline">SIMULATED</Badge>}
                </div>
              </CardHeader>
              <CardContent>
                {!data?.comparison ? (
                  <EmptyState
                    icon={BarChart3}
                    title="No comparison runs available"
                    description="Execute a SimPy run on /simulation to populate verified baseline vs optimized differences."
                  />
                ) : (
                  <Table>
                    <TableHeader>
                      <TableRow>
                        <TableHead>Metric</TableHead>
                        <TableHead>Baseline</TableHead>
                        <TableHead>Optimized</TableHead>
                        <TableHead>Saved / Diff</TableHead>
                        <TableHead>% Change</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {data.comparison.items.map((item) => (
                        <TableRow key={item.metric}>
                          <TableCell className="font-medium text-xs">{item.metric}</TableCell>
                          <TableCell className="tabular-nums text-xs">
                            {item.baseline_value} {item.unit}
                          </TableCell>
                          <TableCell className="tabular-nums text-xs">
                            {item.optimized_value} {item.unit}
                          </TableCell>
                          <TableCell className="tabular-nums text-xs">
                            {item.absolute_diff} {item.unit}
                          </TableCell>
                          <TableCell className="tabular-nums text-xs">
                            {item.percent_change !== null ? `${item.percent_change}%` : "N/A"}
                          </TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                )}
              </CardContent>
            </Card>
          </div>

          {/* Transparent Metric Definitions */}
          <Card>
            <CardHeader>
              <CardTitle>Metric Definitions & Denominators</CardTitle>
              <CardDescription>Exact calculation formulas used across reports.</CardDescription>
            </CardHeader>
            <CardContent>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Metric</TableHead>
                    <TableHead>Formula</TableHead>
                    <TableHead>Denominator</TableHead>
                    <TableHead>Unit</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {data?.metric_definitions.map((m) => (
                    <TableRow key={m.metric}>
                      <TableCell className="font-mono text-xs">{m.metric}</TableCell>
                      <TableCell className="text-xs text-muted-foreground">{m.formula}</TableCell>
                      <TableCell className="text-xs text-muted-foreground">
                        {m.denominator}
                      </TableCell>
                      <TableCell className="text-xs">{m.unit}</TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </CardContent>
          </Card>

          {/* Explainability Summary */}
          <Card>
            <CardHeader>
              <CardTitle>Optimization Explainability</CardTitle>
              <CardDescription>
                Latest allocation ({data?.explainability.allocation_run_code ?? "none"}), routing (
                {data?.explainability.routing_plan_code ?? "none"}), and charging (
                {data?.explainability.charging_schedule_code ?? "none"}) rationale.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-3 text-xs">
              {data?.explainability.assignment_explanations.length ? (
                <ul className="space-y-2">
                  {data.explainability.assignment_explanations.slice(0, 5).map((item, idx) => (
                    <li key={idx} className="rounded border border-border bg-background/40 p-2.5">
                      <span className="font-semibold text-foreground">
                        {String(item.delivery_reference)} → {String(item.vehicle_registration)}:
                      </span>{" "}
                      <span className="text-muted-foreground">{String(item.explanation)}</span>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="text-muted-foreground">
                  No optimization explanations persisted yet. Run Section 4 allocation to inspect
                  match rationales and objective breakdowns.
                </p>
              )}
            </CardContent>
          </Card>
        </>
      )}
    </div>
  );
}
