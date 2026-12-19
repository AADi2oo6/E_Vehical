import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CalendarClock, Play, Workflow } from "lucide-react";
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
import { chargingApi } from "@/services/chargingApi";
import type { ChargingScheduleResponse, CoordinateJobResponse } from "@/types/charging";

export function ChargingSchedulerPage() {
  const queryClient = useQueryClient();
  const [targetSoc, setTargetSoc] = useState(80);
  const [horizonMin, setHorizonMin] = useState(240);
  const [schedule, setSchedule] = useState<ChargingScheduleResponse | null>(null);
  const [coord, setCoord] = useState<CoordinateJobResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  const resQuery = useQuery({
    queryKey: ["charging", "reservations"],
    queryFn: () => chargingApi.listReservations(),
  });

  const scheduleMutation = useMutation({
    mutationFn: () => chargingApi.schedule(targetSoc, horizonMin, 15),
    onSuccess: (data) => {
      setError(null);
      setSchedule(data);
      void queryClient.invalidateQueries({ queryKey: ["charging"] });
    },
    onError: (err) => setError((err as Error).message),
  });

  const coordMutation = useMutation({
    mutationFn: () => chargingApi.coordinate(targetSoc, 15),
    onSuccess: (data) => {
      setError(null);
      setCoord(data);
      if (data.charging_schedule) setSchedule(data.charging_schedule);
    },
    onError: (err) => setError((err as Error).message),
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title="Intelligent Charging Scheduler"
        description="OR-Tools CP-SAT slot scheduling with charger exclusivity, station power caps, piecewise CC/CV curves, and iterative feasibility coordination."
        badge="Section 7 · CP-SAT"
        actions={
          <>
            <Button
              variant="outline"
              size="sm"
              onClick={() => coordMutation.mutate()}
              disabled={coordMutation.isPending}
            >
              <Workflow className="h-4 w-4" />
              {coordMutation.isPending ? "Coordinating…" : "Coordinate Fleet"}
            </Button>
            <Button
              size="sm"
              onClick={() => scheduleMutation.mutate()}
              disabled={scheduleMutation.isPending}
            >
              <Play className="h-4 w-4" />
              {scheduleMutation.isPending ? "Scheduling…" : "Run Scheduler"}
            </Button>
          </>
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

      <Card>
        <CardHeader className="pb-3">
          <CardTitle className="text-sm">Scheduler Parameters</CardTitle>
        </CardHeader>
        <CardContent className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <div className="space-y-1">
            <Label htmlFor="c-soc">Target Departure SoC (%)</Label>
            <Input
              id="c-soc"
              type="number"
              min="20"
              max="100"
              value={targetSoc}
              onChange={(e) => setTargetSoc(Number(e.target.value) || 80)}
            />
          </div>
          <div className="space-y-1">
            <Label htmlFor="c-hor">Planning Horizon (min)</Label>
            <Input
              id="c-hor"
              type="number"
              min="30"
              max="1440"
              step="15"
              value={horizonMin}
              onChange={(e) => setHorizonMin(Number(e.target.value) || 240)}
            />
          </div>
        </CardContent>
      </Card>

      {schedule && (
        <div className="grid gap-4 sm:grid-cols-3">
          <StatCard
            label="Scheduled Vehicles"
            value={String(schedule.scheduled_count)}
            hint={`${schedule.unscheduled_count} unscheduled`}
            icon={CalendarClock}
          />
          <StatCard
            label="Total Grid Energy"
            value={`${schedule.total_energy_kwh.toFixed(1)} kWh`}
            hint={`$${schedule.total_estimated_cost.toFixed(2)} est. cost`}
            icon={CalendarClock}
          />
          <StatCard
            label="Total Wait Time"
            value={`${schedule.total_wait_minutes} min`}
            hint={`Solver: ${schedule.solver_status}`}
            icon={CalendarClock}
          />
        </div>
      )}

      {!schedule ? (
        <EmptyState
          icon={CalendarClock}
          title="No charging schedule generated yet"
          description="Click 'Run Scheduler' to allocate charger time slots respecting connector compatibility and station power caps."
        />
      ) : (
        <Card>
          <CardHeader>
            <CardTitle>Schedule {schedule.schedule_code}</CardTitle>
            <CardDescription>{schedule.runtime_ms.toFixed(1)} ms runtime</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {schedule.scheduled.length > 0 && (
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Vehicle</TableHead>
                    <TableHead>Station / Charger</TableHead>
                    <TableHead>Window (UTC)</TableHead>
                    <TableHead>Energy</TableHead>
                    <TableHead>Wait</TableHead>
                    <TableHead>Est. Cost</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {schedule.scheduled.map((s) => (
                    <TableRow key={`${s.vehicle_id}-${s.charger_id}`}>
                      <TableCell className="font-medium">{s.vehicle_registration}</TableCell>
                      <TableCell>
                        {s.station_code} / {s.charger_code}
                      </TableCell>
                      <TableCell className="text-xs tabular-nums">
                        {new Date(s.start_time).toISOString().slice(11, 16)}–
                        {new Date(s.end_time).toISOString().slice(11, 16)}
                      </TableCell>
                      <TableCell className="tabular-nums">{s.energy_kwh.toFixed(1)} kWh</TableCell>
                      <TableCell className="tabular-nums">{s.wait_minutes} min</TableCell>
                      <TableCell className="tabular-nums">${s.estimated_cost.toFixed(2)}</TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            )}

            {schedule.unscheduled.length > 0 && (
              <ul className="space-y-2 text-xs">
                {schedule.unscheduled.map((u) => (
                  <li key={u.vehicle_id} className="rounded border border-amber-500/30 p-3">
                    <p className="font-semibold text-amber-200">{u.vehicle_registration}</p>
                    <ul className="mt-1 list-disc pl-4 text-muted-foreground">
                      {u.reasons.map((r) => (
                        <li key={r}>{r}</li>
                      ))}
                    </ul>
                  </li>
                ))}
              </ul>
            )}
          </CardContent>
        </Card>
      )}

      {coord && (
        <Card>
          <CardHeader>
            <CardTitle>Iterative Coordination Check</CardTitle>
            <CardDescription>
              {coord.feasible_count} feasible · {coord.requires_charging_count} require charging ·{" "}
              {coord.unserved_count} unserved
            </CardDescription>
          </CardHeader>
          <CardContent>
            <ul className="space-y-2 text-xs">
              {coord.items.map((item) => (
                <li
                  key={item.delivery_id}
                  className="flex flex-wrap items-center justify-between gap-2 rounded border border-border p-2.5"
                >
                  <div>
                    <span className="font-semibold">{item.delivery_reference}</span>{" "}
                    <span className="text-muted-foreground">— {item.reason}</span>
                  </div>
                  <Badge
                    variant={
                      item.status === "feasible"
                        ? "success"
                        : item.status === "requires_charging"
                          ? "warning"
                          : "destructive"
                    }
                  >
                    {item.status.replace("_", " ")}
                  </Badge>
                </li>
              ))}
            </ul>
          </CardContent>
        </Card>
      )}

      <Card>
        <CardHeader>
          <CardTitle>Active Reservations</CardTitle>
        </CardHeader>
        <CardContent>
          {!resQuery.data?.length ? (
            <p className="text-sm text-muted-foreground">No charger reservations yet.</p>
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Window (UTC)</TableHead>
                  <TableHead>Energy</TableHead>
                  <TableHead>Est. Cost</TableHead>
                  <TableHead>Status</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {resQuery.data.map((r) => (
                  <TableRow key={r.id}>
                    <TableCell className="text-xs tabular-nums">
                      {new Date(r.start_time).toISOString().slice(0, 16)} →{" "}
                      {new Date(r.end_time).toISOString().slice(0, 16)}
                    </TableCell>
                    <TableCell className="tabular-nums">{r.energy_kwh} kWh</TableCell>
                    <TableCell className="tabular-nums">${r.estimated_cost.toFixed(2)}</TableCell>
                    <TableCell>
                      <Badge variant="secondary">{r.status}</Badge>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
