import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  AlertTriangle,
  BatteryCharging,
  BrainCircuit,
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
import { batteryApi } from "@/services/batteryApi";
import type { BatteryPredictResponse } from "@/types/battery";

export function BatteryIntelligencePage() {
  const queryClient = useQueryClient();
  const [selectedVehicleId, setSelectedVehicleId] = useState("");
  const [distanceKm, setDistanceKm] = useState(40);
  const [payloadKg, setPayloadKg] = useState(300);
  const [temperatureC, setTemperatureC] = useState(22);
  const [forecast, setForecast] = useState<BatteryPredictResponse | null>(null);
  const [trainMsg, setTrainMsg] = useState<string | null>(null);

  const overviewQuery = useQuery({
    queryKey: ["battery", "overview"],
    queryFn: () => batteryApi.getOverview(),
  });

  const trendsQuery = useQuery({
    queryKey: ["battery", "trends"],
    queryFn: () => batteryApi.getTrends(),
  });

  const predictMutation = useMutation({
    mutationFn: () =>
      batteryApi.predict({
        vehicle_id: selectedVehicleId || overviewQuery.data?.vehicles[0]?.vehicle_id || "",
        route_distance_km: distanceKm,
        payload_kg: payloadKg,
        temperature_c: temperatureC,
        avg_speed_kmh: 35,
        reserve_soc_pct: 15,
      }),
    onSuccess: (res) => setForecast(res),
  });

  const trainMutation = useMutation({
    mutationFn: () => batteryApi.trainModel(),
    onSuccess: (res) => {
      setTrainMsg(res.message);
      void queryClient.invalidateQueries({ queryKey: ["battery", "overview"] });
    },
  });

  const overview = overviewQuery.data;
  const activeVehicleId = selectedVehicleId || overview?.vehicles[0]?.vehicle_id || "";

  return (
    <div className="space-y-6">
      <PageHeader
        title="Battery Intelligence"
        description="SoC/SoH tracking, range estimation, telemetry trends, and optional chronological XGBoost energy forecasting."
        badge="Section 6"
        actions={
          <Button
            variant="outline"
            size="sm"
            onClick={() => trainMutation.mutate()}
            disabled={trainMutation.isPending}
          >
            <BrainCircuit className="h-4 w-4" />
            {trainMutation.isPending ? "Training…" : "Train ML Model"}
          </Button>
        }
      />

      {trainMsg && (
        <Card className="border-primary/30 bg-primary/5">
          <CardContent className="p-3 text-xs text-muted-foreground">{trainMsg}</CardContent>
        </Card>
      )}

      {overviewQuery.isLoading ? (
        <LoadingState rows={4} title="Loading battery overview…" />
      ) : (
        <>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <StatCard
              label="Avg Fleet SoC"
              value={
                overview?.average_soc_pct !== null && overview?.average_soc_pct !== undefined
                  ? `${overview.average_soc_pct.toFixed(1)}%`
                  : "—"
              }
              hint={`${overview?.total_vehicles ?? 0} vehicles tracked`}
              icon={BatteryCharging}
            />
            <StatCard
              label="Measured SoH Coverage"
              value={`${overview?.measured_soh_vehicle_count ?? 0} / ${overview?.total_vehicles ?? 0}`}
              hint="Never substitutes estimated SoH"
              icon={Gauge}
            />
            <StatCard
              label="Usable Fleet Energy"
              value={`${(overview?.total_usable_energy_kwh ?? 0).toFixed(1)} kWh`}
              hint="SoH-adjusted pack capacity"
              icon={Zap}
            />
            <StatCard
              label="Low-Range Alerts"
              value={String(overview?.low_range_alerts_count ?? 0)}
              hint={`${overview?.telemetry_record_count ?? 0} telemetry records`}
              icon={AlertTriangle}
            />
          </div>

          <div className="grid gap-4 lg:grid-cols-3">
            {/* Historical Energy Trend */}
            <Card className="lg:col-span-2">
              <CardHeader>
                <CardTitle>Historical Energy Consumption</CardTitle>
                <CardDescription>Daily energy consumed (kWh) from persisted telemetry.</CardDescription>
              </CardHeader>
              <CardContent>
                {!trendsQuery.data?.has_data ? (
                  <EmptyState
                    icon={Zap}
                    title="No battery telemetry recorded"
                    description="Ingest records via POST /api/v1/battery/telemetry to visualize consumption trends and train ML models."
                  />
                ) : (
                  <div className="h-64 w-full">
                    <ResponsiveContainer width="100%" height="100%">
                      <AreaChart data={trendsQuery.data.points}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#1e3152" />
                        <XAxis dataKey="date" stroke="#8fa3c0" fontSize={12} />
                        <YAxis stroke="#8fa3c0" fontSize={12} />
                        <Tooltip
                          contentStyle={{
                            backgroundColor: "#0c1527",
                            borderColor: "#1e3152",
                            color: "#e6edf7",
                          }}
                        />
                        <Area
                          type="monotone"
                          dataKey="energy_consumed_kwh"
                          stroke="#10b981"
                          fill="#10b981"
                          fillOpacity={0.2}
                        />
                      </AreaChart>
                    </ResponsiveContainer>
                  </div>
                )}
              </CardContent>
            </Card>

            {/* Active Model Status */}
            <Card>
              <CardHeader>
                <CardTitle>Active Energy Model</CardTitle>
                <CardDescription>
                  {overview?.active_model.model_version ?? "baseline-v1.0"}
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-3 text-xs">
                <div className="flex items-center gap-2">
                  <Badge
                    variant={
                      overview?.active_model.model_type === "xgboost_ml" ? "success" : "secondary"
                    }
                  >
                    {overview?.active_model.model_type === "xgboost_ml"
                      ? "XGBoost ML Active"
                      : "Deterministic Baseline"}
                  </Badge>
                </div>
                <p className="text-muted-foreground">
                  Labeled samples: {overview?.active_model.labeled_sample_count ?? 0} /{" "}
                  {overview?.active_model.min_samples_for_ml ?? 30} required for ML training.
                </p>
                {overview?.active_model.test_mae_kwh !== null &&
                  overview?.active_model.test_mae_kwh !== undefined && (
                    <div className="rounded border border-border bg-background/40 p-2.5">
                      <p>Val MAE: {overview.active_model.validation_mae_kwh} kWh</p>
                      <p>Test MAE: {overview.active_model.test_mae_kwh} kWh</p>
                      <p>Test RMSE: {overview.active_model.test_rmse_kwh} kWh</p>
                    </div>
                  )}
                <p className="text-muted-foreground">{overview?.active_model.limitations}</p>
              </CardContent>
            </Card>
          </div>

          {/* Vehicle-Specific Forecast */}
          <Card>
            <CardHeader>
              <CardTitle>Vehicle Trip Energy & Range Forecast</CardTitle>
              <CardDescription>
                Uses the active predictor with payload and ambient temperature adjustments.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
                <div className="space-y-1">
                  <Label htmlFor="bat-veh">Vehicle</Label>
                  <select
                    id="bat-veh"
                    value={activeVehicleId}
                    onChange={(e) => setSelectedVehicleId(e.target.value)}
                    className="flex h-9 w-full rounded-md border border-input bg-background/60 px-3 py-1 text-sm text-foreground"
                  >
                    {overview?.vehicles.map((v) => (
                      <option key={v.vehicle_id} value={v.vehicle_id}>
                        {v.registration} ({v.soc_pct}%)
                      </option>
                    ))}
                  </select>
                </div>
                <div className="space-y-1">
                  <Label htmlFor="bat-dist">Distance (km)</Label>
                  <Input
                    id="bat-dist"
                    type="number"
                    min="1"
                    value={distanceKm}
                    onChange={(e) => setDistanceKm(Number(e.target.value) || 1)}
                  />
                </div>
                <div className="space-y-1">
                  <Label htmlFor="bat-pay">Payload (kg)</Label>
                  <Input
                    id="bat-pay"
                    type="number"
                    min="0"
                    value={payloadKg}
                    onChange={(e) => setPayloadKg(Number(e.target.value) || 0)}
                  />
                </div>
                <div className="space-y-1">
                  <Label htmlFor="bat-temp">Temp (°C)</Label>
                  <Input
                    id="bat-temp"
                    type="number"
                    value={temperatureC}
                    onChange={(e) => setTemperatureC(Number(e.target.value) || 22)}
                  />
                </div>
                <div className="flex items-end">
                  <Button
                    className="w-full"
                    disabled={!activeVehicleId || predictMutation.isPending}
                    onClick={() => predictMutation.mutate()}
                  >
                    Forecast Energy
                  </Button>
                </div>
              </div>

              {forecast && (
                <div className="rounded-lg border border-border bg-background/50 p-4 text-sm">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <p className="font-semibold">
                      {forecast.registration}: {forecast.predicted_energy_kwh} kWh · Est. Range{" "}
                      {forecast.estimated_range_km} km
                    </p>
                    <Badge variant={forecast.feasible_with_reserve ? "success" : "destructive"}>
                      {forecast.starting_soc_pct}% → {forecast.post_trip_soc_pct}% SoC
                    </Badge>
                  </div>
                  <p className="mt-1 text-xs text-muted-foreground">
                    Model: {forecast.model_version} · Source: {forecast.data_source} · Confidence:{" "}
                    {forecast.confidence} · SoH:{" "}
                    {forecast.is_soh_measured
                      ? `Measured (${forecast.measured_soh_pct}%)`
                      : "Not measured (using vehicle profile)"}
                  </p>
                  {forecast.charging_recommendation && (
                    <p className="mt-1.5 text-xs text-amber-300">
                      Recommendation: {forecast.charging_recommendation}
                    </p>
                  )}
                </div>
              )}
            </CardContent>
          </Card>

          {/* Fleet Battery Table */}
          <Card>
            <CardHeader>
              <CardTitle>Fleet Battery Health & Range</CardTitle>
            </CardHeader>
            <CardContent>
              {!overview?.vehicles.length ? (
                <EmptyState
                  icon={BatteryCharging}
                  title="No vehicles registered"
                  description="Add vehicles in /fleet or seed demo data in /dashboard."
                />
              ) : (
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Vehicle</TableHead>
                      <TableHead>SoC</TableHead>
                      <TableHead>SoH Source</TableHead>
                      <TableHead>Est. Range</TableHead>
                      <TableHead>Status / Recommendation</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {overview.vehicles.map((v) => (
                      <TableRow key={v.vehicle_id}>
                        <TableCell className="font-medium">{v.registration}</TableCell>
                        <TableCell className="tabular-nums">{v.soc_pct}%</TableCell>
                        <TableCell>
                          <Badge variant={v.is_soh_measured ? "success" : "outline"}>
                            {v.is_soh_measured
                              ? `Measured ${v.measured_soh_pct}%`
                              : `Profile ${v.vehicle_soh_pct}%`}
                          </Badge>
                        </TableCell>
                        <TableCell className="tabular-nums">{v.estimated_range_km} km</TableCell>
                        <TableCell className="text-xs text-muted-foreground">
                          {v.charging_recommendation ?? "Healthy — ready for dispatch"}
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              )}
            </CardContent>
          </Card>
        </>
      )}
    </div>
  );
}
