import { AlertTriangle, BellOff, Info, ShieldAlert } from "lucide-react";
import { EmptyState } from "@/components/common/EmptyState";
import { LoadingState } from "@/components/common/LoadingState";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import type { DashboardAlertsResponse } from "@/types/dashboard";

interface AlertsPanelProps {
  data?: DashboardAlertsResponse;
  isLoading: boolean;
}

export function AlertsPanel({ data, isLoading }: AlertsPanelProps) {
  if (isLoading) {
    return <LoadingState rows={4} title="Loading recent alerts…" />;
  }

  return (
    <Card className="h-full">
      <CardHeader>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <CardTitle>Recent Alerts</CardTitle>
            <CardDescription>Derived from persisted battery, charger, and vehicle state.</CardDescription>
          </div>
          {data && (
            <Badge variant={data.total > 0 ? "warning" : "secondary"}>{data.total} active</Badge>
          )}
        </div>
      </CardHeader>
      <CardContent>
        {!data || data.items.length === 0 ? (
          <EmptyState
            icon={BellOff}
            title="No active alerts"
            description="No low-battery, maintenance, or charger issues detected."
          />
        ) : (
          <ul className="space-y-3" aria-label="Recent operational alerts">
            {data.items.map((alert) => {
              const Icon =
                alert.severity === "critical"
                  ? ShieldAlert
                  : alert.severity === "warning"
                    ? AlertTriangle
                    : Info;
              const badgeVariant =
                alert.severity === "critical"
                  ? "destructive"
                  : alert.severity === "warning"
                    ? "warning"
                    : "secondary";
              return (
                <li
                  key={alert.id}
                  className="flex items-start gap-3 rounded-lg border border-border/80 bg-background/40 p-3"
                >
                  <Icon
                    className={`mt-0.5 h-4 w-4 shrink-0 ${
                      alert.severity === "critical"
                        ? "text-red-400"
                        : alert.severity === "warning"
                          ? "text-amber-400"
                          : "text-primary"
                    }`}
                  />
                  <div className="min-w-0 flex-1 space-y-1">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <p className="text-sm font-medium text-foreground">{alert.title}</p>
                      <Badge variant={badgeVariant}>{alert.severity}</Badge>
                    </div>
                    <p className="text-xs text-muted-foreground">{alert.message}</p>
                    <p className="text-[11px] text-muted-foreground/80">
                      {alert.resource_code} ·{" "}
                      {new Date(alert.created_at).toLocaleString(undefined, {
                        month: "short",
                        day: "numeric",
                        hour: "2-digit",
                        minute: "2-digit",
                      })}
                    </p>
                  </div>
                </li>
              );
            })}
          </ul>
        )}
      </CardContent>
    </Card>
  );
}
