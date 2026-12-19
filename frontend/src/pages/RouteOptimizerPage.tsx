import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  BatteryCharging,
  Clock,
  Play,
  Route as RouteIcon,
  Truck,
} from "lucide-react";
import { CircleMarker, MapContainer, Polyline, Popup, TileLayer } from "react-leaflet";
import "leaflet/dist/leaflet.css";
import { EmptyState } from "@/components/common/EmptyState";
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
import { fleetApi } from "@/services/fleetApi";
import { routingApi } from "@/services/routingApi";
import type { RoutePlanResponse } from "@/types/routing";

const ROUTE_COLORS = ["#38bdf8", "#10b981", "#f59e0b", "#a78bfa", "#fb7185"];
const DEFAULT_CENTER: [number, number] = [12.9716, 77.5946];

export function RouteOptimizerPage() {
  const queryClient = useQueryClient();
  const [selectedVehicleIds, setSelectedVehicleIds] = useState<string[]>([]);
  const [reservePct, setReservePct] = useState(15);
  const [usePayloadFactor, setUsePayloadFactor] = useState(true);
  const [allowFallback, setAllowFallback] = useState(false);
  const [activePlan, setActivePlan] = useState<RoutePlanResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  const vehiclesQuery = useQuery({
    queryKey: ["vehicles", "available-for-routing"],
    queryFn: () => fleetApi.list({ status: "available", limit: 50 }),
  });

  const statusQuery = useQuery({
    queryKey: ["routing", "status"],
    queryFn: () => routingApi.getStatus(),
  });

  const plansQuery = useQuery({
    queryKey: ["routing", "plans"],
    queryFn: () => routingApi.listPlans(10),
  });

  const optimizeMutation = useMutation({
    mutationFn: () =>
      routingApi.optimize({
        vehicle_ids: selectedVehicleIds.length > 0 ? selectedVehicleIds : undefined,
        battery_reserve_pct: reservePct,
        use_payload_factor: usePayloadFactor,
        allow_fallback_estimate: allowFallback,
      }),
    onSuccess: (plan) => {
      setError(null);
      setActivePlan(plan);
      void queryClient.invalidateQueries({ queryKey: ["routing"] });
    },
    onError: (err) => setError((err as Error).message),
  });

  const displayedPlan = activePlan ?? plansQuery.data?.items?.[0] ?? null;

  const toggleVehicle = (id: string) => {
    setSelectedVehicleIds((prev) =>
      prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id],
    );
  };

  const firstStop = displayedPlan?.routes?.[0]?.stops?.[0]?.location;
  const mapCenter: [number, number] = firstStop
    ? [firstStop.latitude, firstStop.longitude]
    : DEFAULT_CENTER;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Energy-Aware Route Optimizer"
        description="Multi-vehicle pickup-before-dropoff routing with OSRM road matrices, time windows, and battery reserve constraints."
        badge="Section 5 · OR-Tools + OSRM"
        actions={
          <Button onClick={() => optimizeMutation.mutate()} disabled={optimizeMutation.isPending}>
            <Play className="h-4 w-4" />
            {optimizeMutation.isPending ? "Optimizing…" : "Optimize Routes"}
          </Button>
        }
      />

      {error && (
        <div
          role="alert"
          className="rounded-lg border border-red-500/40 bg-red-500/10 p-3 text-sm text-red-200"
        >
          {error}
        </div>
      )}

      {displayedPlan?.fallback_warning && (
        <Card className="border-amber-500/40 bg-amber-500/10">
          <CardContent className="flex items-start gap-2.5 p-4 text-xs text-amber-200">
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{displayedPlan.fallback_warning}</span>
          </CardContent>
        </Card>
      )}

      {/* Configuration & Vehicle Selectors */}
      <Card>
        <CardHeader className="pb-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <CardTitle className="text-sm">Routing Configuration</CardTitle>
              <CardDescription className="text-xs">
                OSRM endpoint: <code>{statusQuery.data?.osrm_base_url ?? "loading…"}</code> ·
                Cache entries: {statusQuery.data?.cache_entries ?? 0}
              </CardDescription>
            </div>
            {displayedPlan && (
              <Badge
                variant={displayedPlan.distance_source === "osrm" ? "success" : "warning"}
              >
                {displayedPlan.distance_source === "osrm"
                  ? "OSRM Road Matrix"
                  : "Fallback Estimate (Not Road)"}
              </Badge>
            )}
          </div>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-3">
            <div className="space-y-1">
              <Label htmlFor="r-reserve">Battery Reserve (%)</Label>
              <Input
                id="r-reserve"
                type="number"
                min="0"
                max="50"
                value={reservePct}
                onChange={(e) => setReservePct(Number(e.target.value) || 0)}
              />
            </div>
            <label className="flex items-center gap-2 pt-5 text-sm text-muted-foreground">
              <input
                type="checkbox"
                checked={usePayloadFactor}
                onChange={(e) => setUsePayloadFactor(e.target.checked)}
                className="accent-sky-400"
              />
              Apply payload energy factor (+5%)
            </label>
            <label className="flex items-center gap-2 pt-5 text-sm text-muted-foreground">
              <input
                type="checkbox"
                checked={allowFallback}
                onChange={(e) => setAllowFallback(e.target.checked)}
                className="accent-amber-400"
              />
              Allow explicit fallback if OSRM is down
            </label>
          </div>

          <div>
            <p className="mb-2 text-xs font-medium text-muted-foreground">
              Select vehicles (leave empty to include all available vehicles):
            </p>
            <div className="flex flex-wrap gap-2">
              {vehiclesQuery.data?.items.map((v) => {
                const active = selectedVehicleIds.includes(v.id);
                return (
                  <button
                    key={v.id}
                    type="button"
                    onClick={() => toggleVehicle(v.id)}
                    className={`rounded-md border px-2.5 py-1 text-xs font-medium transition-colors ${
                      active
                        ? "border-primary bg-primary/20 text-primary"
                        : "border-border bg-background/40 text-muted-foreground hover:text-foreground"
                    }`}
                  >
                    {v.registration} ({v.soc_pct.toFixed(0)}%)
                  </button>
                );
              })}
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Metrics KPIs */}
      {displayedPlan && (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <StatCard
            label="Total Distance"
            value={`${displayedPlan.total_distance_km.toFixed(2)} km`}
            hint={`Plan ${displayedPlan.plan_code}`}
            icon={RouteIcon}
          />
          <StatCard
            label="Estimated Time"
            value={`${displayedPlan.total_duration_minutes.toFixed(1)} min`}
            hint={`${displayedPlan.served_deliveries_count} deliveries served`}
            icon={Clock}
          />
          <StatCard
            label="Estimated Energy"
            value={`${displayedPlan.total_energy_kwh.toFixed(2)} kWh`}
            hint={`Solver: ${displayedPlan.solver_status}`}
            icon={BatteryCharging}
          />
          <StatCard
            label="Unserved Deliveries"
            value={String(displayedPlan.unserved_deliveries_count)}
            hint={`${displayedPlan.revalidation_conflicts.length} Sec. 4 conflict(s)`}
            icon={Truck}
          />
        </div>
      )}

      {/* OpenStreetMap via React Leaflet */}
      <Card>
        <CardHeader>
          <CardTitle>Route Map (OpenStreetMap)</CardTitle>
          <CardDescription>
            Displays actual OSRM GeoJSON road geometry when available.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="h-[420px] w-full overflow-hidden rounded-lg border border-border">
            <MapContainer
              center={mapCenter}
              zoom={12}
              style={{ height: "100%", width: "100%" }}
              scrollWheelZoom
            >
              <TileLayer
                attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
                url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
              />
              {displayedPlan?.routes.map((route, rIdx) => {
                const color = ROUTE_COLORS[rIdx % ROUTE_COLORS.length];
                const positions: Array<[number, number]> = route.geometry_geojson.map(
                  ([lon, lat]) => [lat, lon],
                );
                return (
                  <div key={route.vehicle_id}>
                    {positions.length >= 2 && (
                      <Polyline positions={positions} pathOptions={{ color, weight: 4 }} />
                    )}
                    {route.stops.map((stop) => (
                      <CircleMarker
                        key={`${route.vehicle_id}-${stop.sequence}`}
                        center={[stop.location.latitude, stop.location.longitude]}
                        radius={stop.stop_type.startsWith("depot") ? 7 : 5}
                        pathOptions={{ color, fillColor: color, fillOpacity: 0.9 }}
                      >
                        <Popup>
                          <div className="text-xs">
                            <p className="font-semibold">
                              {route.vehicle_registration} — #{stop.sequence}{" "}
                              {stop.stop_type.replace("_", " ")}
                            </p>
                            {stop.delivery_reference && <p>Ref: {stop.delivery_reference}</p>}
                            <p>ETA: {stop.estimated_arrival_minutes} min</p>
                            <p>Est. SoC: {stop.estimated_soc_pct}%</p>
                          </div>
                        </Popup>
                      </CircleMarker>
                    ))}
                  </div>
                );
              })}
            </MapContainer>
          </div>
        </CardContent>
      </Card>

      {/* Route Comparison & Unserved / Conflicts */}
      {!displayedPlan ? (
        <EmptyState
          icon={RouteIcon}
          title="No route plans yet"
          description="Click 'Optimize Routes' to solve multi-vehicle pickup-before-dropoff routes with OR-Tools and OSRM."
        />
      ) : (
        <div className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle>Route Comparison</CardTitle>
              <CardDescription>
                Input version: <code>{displayedPlan.input_version}</code> ·{" "}
                {displayedPlan.runtime_ms.toFixed(1)} ms
              </CardDescription>
            </CardHeader>
            <CardContent>
              {displayedPlan.routes.length === 0 ? (
                <p className="text-sm text-muted-foreground">No feasible vehicle routes produced.</p>
              ) : (
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Vehicle</TableHead>
                      <TableHead>Stops</TableHead>
                      <TableHead>Distance</TableHead>
                      <TableHead>Duration</TableHead>
                      <TableHead>Energy</TableHead>
                      <TableHead>SoC (Start → End)</TableHead>
                      <TableHead>Geometry</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {displayedPlan.routes.map((r) => (
                      <TableRow key={r.vehicle_id}>
                        <TableCell className="font-medium">{r.vehicle_registration}</TableCell>
                        <TableCell>{r.stops.length}</TableCell>
                        <TableCell className="tabular-nums">
                          {r.total_distance_km.toFixed(2)} km
                        </TableCell>
                        <TableCell className="tabular-nums">
                          {r.estimated_duration_minutes.toFixed(1)} min
                        </TableCell>
                        <TableCell className="tabular-nums">
                          {r.estimated_energy_kwh.toFixed(2)} kWh
                        </TableCell>
                        <TableCell className="tabular-nums">
                          {r.starting_soc_pct.toFixed(0)}% → {r.ending_soc_pct.toFixed(1)}%
                        </TableCell>
                        <TableCell>
                          <Badge variant={r.geometry_source === "osrm" ? "success" : "warning"}>
                            {r.geometry_source}
                          </Badge>
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              )}
            </CardContent>
          </Card>

          {(displayedPlan.unserved.length > 0 ||
            displayedPlan.revalidation_conflicts.length > 0) && (
            <div className="grid gap-4 lg:grid-cols-2">
              {displayedPlan.unserved.length > 0 && (
                <Card className="border-amber-500/30">
                  <CardHeader>
                    <CardTitle className="text-base text-amber-300">Unserved Deliveries</CardTitle>
                  </CardHeader>
                  <CardContent>
                    <ul className="space-y-2 text-xs">
                      {displayedPlan.unserved.map((u) => (
                        <li key={u.delivery_id} className="rounded border border-border p-2.5">
                          <p className="font-semibold">{u.delivery_reference}</p>
                          <ul className="mt-1 list-disc pl-4 text-muted-foreground">
                            {u.reasons.map((reason) => (
                              <li key={reason}>{reason}</li>
                            ))}
                          </ul>
                        </li>
                      ))}
                    </ul>
                  </CardContent>
                </Card>
              )}

              {displayedPlan.revalidation_conflicts.length > 0 && (
                <Card className="border-red-500/30">
                  <CardHeader>
                    <CardTitle className="text-base text-red-300">
                      Section 4 Revalidation Conflicts
                    </CardTitle>
                  </CardHeader>
                  <CardContent>
                    <ul className="space-y-2 text-xs">
                      {displayedPlan.revalidation_conflicts.map((c) => (
                        <li key={c.delivery_id} className="rounded border border-border p-2.5">
                          <p className="font-semibold">{c.delivery_reference}</p>
                          <p className="mt-1 text-muted-foreground">{c.issue}</p>
                        </li>
                      ))}
                    </ul>
                  </CardContent>
                </Card>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
