import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  CheckCircle2,
  Play,
  ShieldCheck,
  Workflow,
  XCircle,
} from "lucide-react";
import { EmptyState } from "@/components/common/EmptyState";
import { LoadingState } from "@/components/common/LoadingState";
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
import { allocationApi } from "@/services/allocationApi";
import type { AllocationRunResponse, AllocationWeights } from "@/types/allocation";

const DEFAULT_WEIGHTS: AllocationWeights = {
  energy_weight: 1.0,
  distance_weight: 1.0,
  cost_weight: 1.0,
  unassigned_penalty: 1_000_000,
  battery_reserve_pct: 15.0,
  avg_speed_kmh: 30.0,
};

export function AllocationPage() {
  const queryClient = useQueryClient();
  const [weights, setWeights] = useState<AllocationWeights>(DEFAULT_WEIGHTS);
  const [activeRun, setActiveRun] = useState<AllocationRunResponse | null>(null);
  const [reviewNote, setReviewNote] = useState("");
  const [error, setError] = useState<string | null>(null);

  const candidatesQuery = useQuery({
    queryKey: ["allocation", "candidates"],
    queryFn: () => allocationApi.getCandidates(),
  });

  const runsQuery = useQuery({
    queryKey: ["allocation", "runs"],
    queryFn: () => allocationApi.listRuns(10),
  });

  const optimizeMutation = useMutation({
    mutationFn: () => allocationApi.optimize(weights),
    onSuccess: (run) => {
      setError(null);
      setActiveRun(run);
      void queryClient.invalidateQueries({ queryKey: ["allocation"] });
    },
    onError: (err) => setError((err as Error).message),
  });

  const approveMutation = useMutation({
    mutationFn: (runId: string) => allocationApi.approveRun(runId, reviewNote),
    onSuccess: (run) => {
      setError(null);
      setActiveRun(run);
      setReviewNote("");
      void queryClient.invalidateQueries({ queryKey: ["allocation"] });
      void queryClient.invalidateQueries({ queryKey: ["deliveries"] });
      void queryClient.invalidateQueries({ queryKey: ["dashboard"] });
    },
    onError: (err) => setError((err as Error).message),
  });

  const rejectMutation = useMutation({
    mutationFn: (runId: string) => allocationApi.rejectRun(runId, reviewNote),
    onSuccess: (run) => {
      setError(null);
      setActiveRun(run);
      setReviewNote("");
      void queryClient.invalidateQueries({ queryKey: ["allocation"] });
    },
    onError: (err) => setError((err as Error).message),
  });

  const displayedRun = activeRun ?? runsQuery.data?.items?.[0] ?? null;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Smart Vehicle Allocation"
        description="Constrained EV-to-delivery assignment powered by Google OR-Tools CP-SAT with SoH-adjusted energy modeling."
        badge="Section 4 · CP-SAT"
        actions={
          <Button onClick={() => optimizeMutation.mutate()} disabled={optimizeMutation.isPending}>
            <Play className="h-4 w-4" />
            {optimizeMutation.isPending ? "Solving…" : "Run Allocation"}
          </Button>
        }
      />

      {/* Explicit Scope Banner */}
      <Card className="border-primary/30 bg-primary/5">
        <CardContent className="flex items-start gap-3 p-4 text-xs text-muted-foreground">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-primary" />
          <p>
            <strong className="text-foreground">Scope note:</strong> Routing and charging schedules
            are downstream feasibility dependencies (Sections 5 and 7). Allocation uses a baseline
            Haversine + load-factor energy model and does not claim globally optimal joint
            routing/charging results. Manager approval is required before assignments become active.
          </p>
        </CardContent>
      </Card>

      {error && (
        <div
          role="alert"
          className="rounded-lg border border-red-500/40 bg-red-500/10 p-3 text-sm text-red-200"
        >
          {error}
        </div>
      )}

      {/* Configurable Weights */}
      <Card>
        <CardHeader className="pb-3">
          <CardTitle className="text-sm">Objective Weights & Constraints</CardTitle>
          <CardDescription className="text-xs">
            Values are integer-scaled inside OR-Tools CP-SAT. Infeasible pairs are excluded before
            solving.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
            <div className="space-y-1">
              <Label htmlFor="w-energy">Energy weight</Label>
              <Input
                id="w-energy"
                type="number"
                step="0.1"
                min="0"
                value={weights.energy_weight}
                onChange={(e) =>
                  setWeights((w) => ({ ...w, energy_weight: Number(e.target.value) || 0 }))
                }
              />
            </div>
            <div className="space-y-1">
              <Label htmlFor="w-dist">Distance weight</Label>
              <Input
                id="w-dist"
                type="number"
                step="0.1"
                min="0"
                value={weights.distance_weight}
                onChange={(e) =>
                  setWeights((w) => ({ ...w, distance_weight: Number(e.target.value) || 0 }))
                }
              />
            </div>
            <div className="space-y-1">
              <Label htmlFor="w-cost">Cost weight</Label>
              <Input
                id="w-cost"
                type="number"
                step="0.1"
                min="0"
                value={weights.cost_weight}
                onChange={(e) =>
                  setWeights((w) => ({ ...w, cost_weight: Number(e.target.value) || 0 }))
                }
              />
            </div>
            <div className="space-y-1">
              <Label htmlFor="w-res">Battery reserve (%)</Label>
              <Input
                id="w-res"
                type="number"
                step="1"
                min="0"
                max="50"
                value={weights.battery_reserve_pct}
                onChange={(e) =>
                  setWeights((w) => ({ ...w, battery_reserve_pct: Number(e.target.value) || 0 }))
                }
              />
            </div>
            <div className="space-y-1">
              <Label htmlFor="w-spd">Avg speed (km/h)</Label>
              <Input
                id="w-spd"
                type="number"
                step="1"
                min="5"
                max="120"
                value={weights.avg_speed_kmh}
                onChange={(e) =>
                  setWeights((w) => ({ ...w, avg_speed_kmh: Number(e.target.value) || 30 }))
                }
              />
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Candidates Summary */}
      {candidatesQuery.isLoading ? (
        <LoadingState rows={3} title="Loading allocation candidates…" />
      ) : (
        <div className="grid gap-4 lg:grid-cols-2">
          <Card>
            <CardHeader>
              <div className="flex items-center justify-between">
                <CardTitle className="text-base">Pending Deliveries</CardTitle>
                <Badge variant="secondary">
                  {candidatesQuery.data?.unassigned_deliveries.length ?? 0} pending
                </Badge>
              </div>
            </CardHeader>
            <CardContent>
              {!candidatesQuery.data?.unassigned_deliveries.length ? (
                <p className="text-sm text-muted-foreground">No pending deliveries waiting.</p>
              ) : (
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Ref</TableHead>
                      <TableHead>Customer</TableHead>
                      <TableHead>Weight</TableHead>
                      <TableHead>Priority</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {candidatesQuery.data.unassigned_deliveries.slice(0, 6).map((d) => (
                      <TableRow key={d.id}>
                        <TableCell className="font-medium">{d.reference_code}</TableCell>
                        <TableCell>{d.customer_name}</TableCell>
                        <TableCell className="tabular-nums">{d.package_weight_kg} kg</TableCell>
                        <TableCell>
                          <Badge variant={d.priority === "critical" ? "destructive" : "secondary"}>
                            {d.priority}
                          </Badge>
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <div className="flex items-center justify-between">
                <CardTitle className="text-base">Candidate Vehicles & Feasibility</CardTitle>
                <div className="flex gap-1.5">
                  <Badge variant="success">
                    {candidatesQuery.data?.feasible_pair_count ?? 0} feasible pairs
                  </Badge>
                  <Badge variant="outline">
                    {candidatesQuery.data?.infeasible_pair_count ?? 0} excluded
                  </Badge>
                </div>
              </div>
            </CardHeader>
            <CardContent>
              {!candidatesQuery.data?.vehicles.length ? (
                <p className="text-sm text-muted-foreground">No vehicles registered yet.</p>
              ) : (
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Vehicle</TableHead>
                      <TableHead>SoC / SoH</TableHead>
                      <TableHead>Payload</TableHead>
                      <TableHead>Status</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {candidatesQuery.data.vehicles.slice(0, 6).map((v) => (
                      <TableRow key={v.id}>
                        <TableCell className="font-medium">{v.registration}</TableCell>
                        <TableCell className="tabular-nums">
                          {v.soc_pct}% / {v.soh_pct}%
                        </TableCell>
                        <TableCell className="tabular-nums">{v.payload_capacity_kg} kg</TableCell>
                        <TableCell>
                          <Badge variant={v.status === "available" ? "success" : "warning"}>
                            {v.status.replace("_", " ")}
                          </Badge>
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              )}
            </CardContent>
          </Card>
        </div>
      )}

      {/* Optimization Results & Manager Approval */}
      {!displayedRun ? (
        <EmptyState
          icon={Workflow}
          title="No allocation runs yet"
          description="Click 'Run Allocation' to invoke OR-Tools CP-SAT and generate reviewable EV-to-delivery recommendations."
        />
      ) : (
        <div className="space-y-4">
          <Card>
            <CardHeader>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <CardTitle>Run {displayedRun.run_code}</CardTitle>
                  <CardDescription>
                    Solver: {displayedRun.solver_name} ({displayedRun.solver_status}) ·{" "}
                    {displayedRun.runtime_ms.toFixed(1)} ms · Est.{" "}
                    {displayedRun.objective_breakdown.total_energy_kwh.toFixed(2)} kWh ·{" "}
                    {displayedRun.objective_breakdown.total_distance_km.toFixed(2)} km
                  </CardDescription>
                </div>
                <Badge
                  variant={
                    displayedRun.approval_status === "approved"
                      ? "success"
                      : displayedRun.approval_status === "rejected"
                        ? "destructive"
                        : "warning"
                  }
                >
                  {displayedRun.approval_status.replace("_", " ")}
                </Badge>
              </div>
            </CardHeader>
            <CardContent className="space-y-4">
              {displayedRun.approval_status === "pending_review" && (
                <div className="flex flex-col gap-3 rounded-lg border border-border bg-background/50 p-4 sm:flex-row sm:items-center">
                  <ShieldCheck className="h-5 w-5 shrink-0 text-primary" />
                  <Input
                    placeholder="Optional manager review note…"
                    value={reviewNote}
                    onChange={(e) => setReviewNote(e.target.value)}
                    className="flex-1"
                  />
                  <div className="flex gap-2">
                    <Button
                      size="sm"
                      onClick={() => approveMutation.mutate(displayedRun.run_id)}
                      disabled={approveMutation.isPending}
                    >
                      <CheckCircle2 className="h-4 w-4" />
                      Approve & Activate
                    </Button>
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => rejectMutation.mutate(displayedRun.run_id)}
                      disabled={rejectMutation.isPending}
                    >
                      <XCircle className="h-4 w-4" />
                      Reject
                    </Button>
                  </div>
                </div>
              )}

              <div>
                <h3 className="mb-2 text-sm font-semibold">
                  Recommended Matches ({displayedRun.assigned_count})
                </h3>
                {displayedRun.assignments.length === 0 ? (
                  <p className="text-sm text-muted-foreground">No feasible assignments found.</p>
                ) : (
                  <Table>
                    <TableHeader>
                      <TableRow>
                        <TableHead>Delivery</TableHead>
                        <TableHead>Vehicle</TableHead>
                        <TableHead>Distance</TableHead>
                        <TableHead>Est. Energy</TableHead>
                        <TableHead>Post-Trip SoC</TableHead>
                        <TableHead>Explanation</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {displayedRun.assignments.map((a) => (
                        <TableRow key={a.delivery_id}>
                          <TableCell className="font-medium">{a.delivery_reference}</TableCell>
                          <TableCell>{a.vehicle_registration}</TableCell>
                          <TableCell className="tabular-nums">
                            {a.total_distance_km.toFixed(2)} km
                          </TableCell>
                          <TableCell className="tabular-nums">
                            {a.estimated_energy_kwh.toFixed(2)} kWh
                          </TableCell>
                          <TableCell className="tabular-nums">
                            {a.starting_soc_pct.toFixed(0)}% → {a.post_trip_soc_pct.toFixed(1)}%
                          </TableCell>
                          <TableCell className="text-xs text-muted-foreground">
                            {a.explanation}
                          </TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                )}
              </div>

              {displayedRun.unassigned.length > 0 && (
                <div>
                  <h3 className="mb-2 text-sm font-semibold text-amber-300">
                    Unassigned Deliveries ({displayedRun.unassigned_count})
                  </h3>
                  <ul className="space-y-2">
                    {displayedRun.unassigned.map((u) => (
                      <li
                        key={u.delivery_id}
                        className="rounded-lg border border-amber-500/30 bg-amber-500/5 p-3 text-xs"
                      >
                        <p className="font-semibold text-foreground">
                          {u.delivery_reference} ({u.package_weight_kg} kg · {u.priority})
                        </p>
                        <ul className="mt-1 list-disc pl-4 text-amber-200/90">
                          {u.reasons.map((reason) => (
                            <li key={reason}>{reason}</li>
                          ))}
                        </ul>
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
}
