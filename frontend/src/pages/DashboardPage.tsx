import { useEffect, useState } from "react";
import { Activity, BatteryCharging, MapPin, Package, RefreshCw, Truck } from "lucide-react";
import { EmptyState } from "@/components/common/EmptyState";
import { LoadingState } from "@/components/common/LoadingState";
import { PageHeader } from "@/components/common/PageHeader";
import { StatCard } from "@/components/common/StatCard";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { fetchHealth } from "@/lib/api";
import type { HealthResponse } from "@/types/domain";

export function DashboardPage() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadHealth = () => {
    setLoading(true);
    setError(null);
    fetchHealth(false)
      .then((data) => setHealth(data))
      .catch(() => setError("Backend API is currently unreachable. Start FastAPI to verify live health."))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadHealth();
  }, []);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Command Center"
        description="Enterprise overview of EV fleet readiness, charging infrastructure, and platform health."
        badge="Section 1 Foundation"
        actions={
          <Button variant="outline" size="sm" onClick={loadHealth}>
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh Status
          </Button>
        }
      />

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard
          label="Active EV Fleet"
          value="—"
          hint="Connect database and run seed script"
          icon={Truck}
        />
        <StatCard
          label="Open Deliveries"
          value="—"
          hint="Awaiting fleet & dispatch API"
          icon={Package}
        />
        <StatCard
          label="Charging Stations"
          value="—"
          hint="PostGIS spatial schema ready"
          icon={MapPin}
        />
        <StatCard
          label="Avg Fleet SoC"
          value="—"
          hint="Telemetry ingestion in next section"
          icon={BatteryCharging}
        />
      </div>

      {loading ? (
        <LoadingState rows={3} title="Checking backend platform health…" />
      ) : (
        <Card>
          <CardHeader>
            <div className="flex items-center justify-between gap-2">
              <div>
                <CardTitle>Platform Service Status</CardTitle>
                <CardDescription>
                  Live response from <code>/api/v1/health</code>
                </CardDescription>
              </div>
              <Badge variant={health?.status === "ok" ? "success" : "warning"}>
                {health ? health.status.toUpperCase() : "UNREACHABLE"}
              </Badge>
            </div>
          </CardHeader>
          <CardContent>
            {error ? (
              <p className="text-sm text-amber-300">{error}</p>
            ) : (
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Component</TableHead>
                    <TableHead>Status</TableHead>
                    <TableHead>Detail</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {health &&
                    Object.entries(health.checks).map(([name, check]) => (
                      <TableRow key={name}>
                        <TableCell className="font-medium capitalize">{name}</TableCell>
                        <TableCell>
                          <Badge
                            variant={
                              check.status === "ok"
                                ? "success"
                                : check.status === "not_configured"
                                  ? "secondary"
                                  : "warning"
                            }
                          >
                            {check.status}
                          </Badge>
                        </TableCell>
                        <TableCell className="text-muted-foreground">
                          {check.detail ?? "Ready"}
                        </TableCell>
                      </TableRow>
                    ))}
                </TableBody>
              </Table>
            )}
          </CardContent>
        </Card>
      )}

      <EmptyState
        icon={Activity}
        title="No optimization runs yet"
        description="The optimization_runs database model and Alembic migration are ready. Allocation, routing, and charging optimization engines are intentionally deferred beyond Section 1."
      />
    </div>
  );
}
