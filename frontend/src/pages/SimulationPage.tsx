import { useEffect, useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { FlaskConical, Pause, Play, ShieldAlert } from "lucide-react";
import { CircleMarker, MapContainer, Popup, TileLayer } from "react-leaflet";
import "leaflet/dist/leaflet.css";
import { EmptyState } from "@/components/common/EmptyState";
import { PageHeader } from "@/components/common/PageHeader";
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
import { simulationApi } from "@/services/simulationApi";
import type { ScenarioType, SimulationRunResponse } from "@/types/simulation";

const SCENARIOS: Array<{ value: ScenarioType; label: string }> = [
  { value: "traffic_delay", label: "Traffic Delay" },
  { value: "urgent_delivery", label: "Urgent Delivery" },
  { value: "charger_outage", label: "Charger Outage" },
  { value: "low_battery", label: "Low Battery" },
  { value: "peak_charging_demand", label: "Peak Charging Demand" },
  { value: "fleet_size_change", label: "Fleet Size Change" },
];

export function SimulationPage() {
  const queryClient = useQueryClient();
  const [scenarioType, setScenarioType] = useState<ScenarioType>("traffic_delay");
  const [seed, setSeed] = useState(42);
  const [horizon, setHorizon] = useState(360);
  const [delayMult, setDelayMult] = useState(1.35);
  const [activeRun, setActiveRun] = useState<SimulationRunResponse | null>(null);
  const [simMinute, setSimMinute] = useState(0);
  const [playing, setPlaying] = useState(false);

  const runsQuery = useQuery({
    queryKey: ["simulation", "runs"],
    queryFn: () => simulationApi.listRuns(10),
  });

  const runMutation = useMutation({
    mutationFn: () =>
      simulationApi.run({
        scenario_type: scenarioType,
        scenario_name: `${scenarioType} (seed ${seed})`,
        random_seed: seed,
        horizon_minutes: horizon,
        traffic_delay_multiplier: delayMult,
        initial_soc_drop_pct: 25,
        fleet_size_delta: 0,
        energy_cost_per_kwh: 0.2,
      }),
    onSuccess: (res) => {
      setActiveRun(res);
      setSimMinute(0);
      setPlaying(false);
      void queryClient.invalidateQueries({ queryKey: ["simulation"] });
    },
  });

  const displayedRun = activeRun ?? runsQuery.data?.items?.[0] ?? null;

  useEffect(() => {
    if (!playing || !displayedRun) return;
    const id = window.setInterval(() => {
      setSimMinute((prev) => {
        if (prev >= displayedRun.horizon_minutes) {
          setPlaying(false);
          return displayedRun.horizon_minutes;
        }
        return prev + 10;
      });
    }, 350);
    return () => window.clearInterval(id);
  }, [playing, displayedRun]);

  const activeMarkers = useMemo(() => {
    if (!displayedRun) return [];
    const latestByVehicle = new Map<string, (typeof displayedRun.frames)[number]>();
    for (const f of displayedRun.frames) {
      if (f.sim_minute <= simMinute) {
        latestByVehicle.set(f.vehicle_code, f);
      }
    }
    return Array.from(latestByVehicle.values());
  }, [displayedRun, simMinute]);

  const chartData = displayedRun
    ? [
        {
          metric: "Completed",
          Baseline: displayedRun.baseline_kpis.completed_deliveries,
          Optimized: displayedRun.optimized_kpis.completed_deliveries,
        },
        {
          metric: "Lateness (min)",
          Baseline: displayedRun.baseline_kpis.total_lateness_minutes,
          Optimized: displayedRun.optimized_kpis.total_lateness_minutes,
        },
        {
          metric: "Wait (min)",
          Baseline: displayedRun.baseline_kpis.total_charger_wait_minutes,
          Optimized: displayedRun.optimized_kpis.total_charger_wait_minutes,
        },
        {
          metric: "Cost ($)",
          Baseline: displayedRun.baseline_kpis.estimated_operating_cost,
          Optimized: displayedRun.optimized_kpis.estimated_operating_cost,
        },
      ]
    : [];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Digital Twin & What-If Simulator"
        description="SimPy discrete-event comparison of baseline vs optimized fleet dispatch under reproducible random seeds."
        badge="SIMULATED · Section 8"
        actions={
          <Button onClick={() => runMutation.mutate()} disabled={runMutation.isPending}>
            <Play className="h-4 w-4" />
            {runMutation.isPending ? "Simulating…" : "Run Simulation"}
          </Button>
        }
      />

      <Card className="border-amber-500/40 bg-amber-500/10">
        <CardContent className="flex items-start gap-2.5 p-4 text-xs text-amber-200">
          <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" />
          <p>
            <strong>SIMULATED OUTPUT:</strong> All animated vehicle locations, event logs, and KPIs
            on this page are generated by SimPy discrete-event simulation and are{" "}
            <strong>NOT live GPS telemetry</strong>.
          </p>
        </CardContent>
      </Card>

      {/* Scenario Configuration */}
      <Card>
        <CardHeader className="pb-3">
          <CardTitle className="text-sm">Scenario Configuration</CardTitle>
        </CardHeader>
        <CardContent className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <div className="space-y-1">
            <Label htmlFor="sim-type">Scenario</Label>
            <select
              id="sim-type"
              value={scenarioType}
              onChange={(e) => setScenarioType(e.target.value as ScenarioType)}
              className="flex h-9 w-full rounded-md border border-input bg-background/60 px-3 py-1 text-sm text-foreground"
            >
              {SCENARIOS.map((s) => (
                <option key={s.value} value={s.value}>
                  {s.label}
                </option>
              ))}
            </select>
          </div>
          <div className="space-y-1">
            <Label htmlFor="sim-seed">Random Seed</Label>
            <Input
              id="sim-seed"
              type="number"
              value={seed}
              onChange={(e) => setSeed(Number(e.target.value) || 42)}
            />
          </div>
          <div className="space-y-1">
            <Label htmlFor="sim-hor">Horizon (min)</Label>
            <Input
              id="sim-hor"
              type="number"
              min="60"
              max="1440"
              value={horizon}
              onChange={(e) => setHorizon(Number(e.target.value) || 360)}
            />
          </div>
          <div className="space-y-1">
            <Label htmlFor="sim-delay">Traffic Delay Multiplier</Label>
            <Input
              id="sim-delay"
              type="number"
              step="0.05"
              min="1"
              max="4"
              value={delayMult}
              onChange={(e) => setDelayMult(Number(e.target.value) || 1.35)}
            />
          </div>
        </CardContent>
      </Card>

      {!displayedRun ? (
        <EmptyState
          icon={FlaskConical}
          title="No simulation runs yet"
          description="Select a scenario and click 'Run Simulation' to compare baseline and optimized schedules."
        />
      ) : (
        <>
          <div className="grid gap-4 lg:grid-cols-2">
            {/* Baseline vs Optimized Chart */}
            <Card>
              <CardHeader>
                <div className="flex items-center justify-between">
                  <CardTitle>Baseline vs Optimized (SIMULATED)</CardTitle>
                  <Badge variant="outline">Seed {displayedRun.random_seed}</Badge>
                </div>
                <CardDescription>
                  Energy balance error:{" "}
                  {displayedRun.optimized_kpis.energy_balance_error_kwh.toFixed(3)} kWh
                </CardDescription>
              </CardHeader>
              <CardContent>
                <div className="h-64 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={chartData}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#1e3152" />
                      <XAxis dataKey="metric" stroke="#8fa3c0" fontSize={12} />
                      <YAxis stroke="#8fa3c0" fontSize={12} />
                      <Tooltip
                        contentStyle={{
                          backgroundColor: "#0c1527",
                          borderColor: "#1e3152",
                          color: "#e6edf7",
                        }}
                      />
                      <Legend />
                      <Bar dataKey="Baseline" fill="#64748b" radius={[4, 4, 0, 0]} />
                      <Bar dataKey="Optimized" fill="#38bdf8" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </CardContent>
            </Card>

            {/* Animated Map */}
            <Card>
              <CardHeader>
                <div className="flex items-center justify-between gap-2">
                  <div>
                    <CardTitle>Simulated Fleet Animation</CardTitle>
                    <CardDescription>t = {simMinute} / {displayedRun.horizon_minutes} min</CardDescription>
                  </div>
                  <Button size="sm" variant="outline" onClick={() => setPlaying((p) => !p)}>
                    {playing ? <Pause className="h-4 w-4" /> : <Play className="h-4 w-4" />}
                    {playing ? "Pause" : "Play"}
                  </Button>
                </div>
                <input
                  type="range"
                  min={0}
                  max={displayedRun.horizon_minutes}
                  value={simMinute}
                  onChange={(e) => setSimMinute(Number(e.target.value))}
                  aria-label="Simulation timeline"
                  className="mt-2 w-full accent-sky-400"
                />
              </CardHeader>
              <CardContent>
                <div className="h-56 w-full overflow-hidden rounded-lg border border-border">
                  <MapContainer
                    center={[12.9716, 77.5946]}
                    zoom={11}
                    style={{ height: "100%", width: "100%" }}
                  >
                    <TileLayer
                      attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
                      url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
                    />
                    {activeMarkers.map((m) => (
                      <CircleMarker
                        key={m.vehicle_code}
                        center={[m.latitude, m.longitude]}
                        radius={7}
                        pathOptions={{ color: "#38bdf8", fillColor: "#38bdf8", fillOpacity: 0.9 }}
                      >
                        <Popup>
                          <div className="text-xs">
                            <p className="font-semibold">{m.vehicle_code} (SIMULATED)</p>
                            <p>SoC: {m.soc_pct}%</p>
                          </div>
                        </Popup>
                      </CircleMarker>
                    ))}
                  </MapContainer>
                </div>
              </CardContent>
            </Card>
          </div>

          {/* Event Log */}
          <Card>
            <CardHeader>
              <div className="flex items-center justify-between">
                <CardTitle>Simulated Event Log</CardTitle>
                <Badge variant="outline">{displayedRun.events.length} events · SIMULATED</Badge>
              </div>
            </CardHeader>
            <CardContent className="max-h-72 overflow-y-auto">
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Minute</TableHead>
                    <TableHead>Vehicle</TableHead>
                    <TableHead>Event</TableHead>
                    <TableHead>Description</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {displayedRun.events.map((ev, idx) => (
                    <TableRow key={idx}>
                      <TableCell className="tabular-nums">t+{ev.sim_minute}m</TableCell>
                      <TableCell className="font-medium">{ev.vehicle_code}</TableCell>
                      <TableCell>
                        <Badge variant="secondary">{ev.event_type}</Badge>
                      </TableCell>
                      <TableCell className="text-xs text-muted-foreground">
                        {ev.description}
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </CardContent>
          </Card>
        </>
      )}
    </div>
  );
}
