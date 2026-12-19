import { Truck } from "lucide-react";
import { EmptyState } from "@/components/common/EmptyState";
import { LoadingState } from "@/components/common/LoadingState";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import type { VehicleActivityResponse, VehicleStatus } from "@/types/dashboard";

const STATUS_BADGE_VARIANT: Record<
  VehicleStatus,
  "success" | "default" | "warning" | "destructive" | "secondary"
> = {
  available: "success",
  en_route: "default",
  charging: "warning",
  maintenance: "destructive",
  offline: "secondary",
};

function formatUtcTimestamp(iso: string) {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso;
  return date.toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

interface VehicleActivityTableProps {
  data?: VehicleActivityResponse;
  isLoading: boolean;
}

export function VehicleActivityTable({ data, isLoading }: VehicleActivityTableProps) {
  if (isLoading) {
    return <LoadingState rows={5} title="Loading vehicle activity…" />;
  }

  return (
    <Card>
      <CardHeader>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <CardTitle>Vehicle Activity</CardTitle>
            <CardDescription>
              Persisted fleet vehicles sorted by most recent record update (no live GPS telemetry).
            </CardDescription>
          </div>
          {data && <Badge variant="secondary">{data.total} vehicles</Badge>}
        </div>
      </CardHeader>
      <CardContent>
        {!data || data.items.length === 0 ? (
          <EmptyState
            icon={Truck}
            title="No matching vehicles"
            description="Adjust filters or seed demo records to inspect fleet activity."
          />
        ) : (
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Vehicle</TableHead>
                <TableHead>Depot</TableHead>
                <TableHead>Status</TableHead>
                <TableHead>Battery SoC</TableHead>
                <TableHead>Stored Energy</TableHead>
                <TableHead>Active Jobs</TableHead>
                <TableHead>Odometer</TableHead>
                <TableHead>Updated</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {data.items.map((row) => (
                <TableRow key={row.id}>
                  <TableCell>
                    <div>
                      <p className="font-medium text-foreground">{row.fleet_code}</p>
                      <p className="text-xs text-muted-foreground">{row.vehicle_name}</p>
                    </div>
                  </TableCell>
                  <TableCell className="text-muted-foreground">
                    {row.depot_name ?? "Unassigned"}
                  </TableCell>
                  <TableCell>
                    <Badge variant={STATUS_BADGE_VARIANT[row.status]}>
                      {row.status.replace("_", " ")}
                    </Badge>
                  </TableCell>
                  <TableCell>
                    <div className="flex items-center gap-2">
                      <div className="h-2 w-16 overflow-hidden rounded-full bg-secondary">
                        <div
                          className={`h-full rounded-full ${
                            row.current_soc_pct <= 25
                              ? "bg-red-500"
                              : row.current_soc_pct <= 50
                                ? "bg-amber-400"
                                : "bg-emerald-400"
                          }`}
                          style={{ width: `${Math.min(Math.max(row.current_soc_pct, 0), 100)}%` }}
                        />
                      </div>
                      <span className="text-xs font-medium tabular-nums">
                        {row.current_soc_pct.toFixed(0)}%
                      </span>
                    </div>
                  </TableCell>
                  <TableCell className="tabular-nums">
                    {row.stored_energy_kwh.toFixed(1)} kWh
                  </TableCell>
                  <TableCell className="tabular-nums">{row.active_delivery_count}</TableCell>
                  <TableCell className="tabular-nums text-muted-foreground">
                    {row.odometer_km.toLocaleString()} km
                  </TableCell>
                  <TableCell className="text-xs text-muted-foreground whitespace-nowrap">
                    {formatUtcTimestamp(row.updated_at)}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        )}
      </CardContent>
    </Card>
  );
}
