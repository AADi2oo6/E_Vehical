import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Zap } from "lucide-react";
import { EmptyState } from "@/components/common/EmptyState";
import { LoadingState } from "@/components/common/LoadingState";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import type { EnergyTrendsResponse } from "@/types/dashboard";

interface EnergyTrendsChartProps {
  data?: EnergyTrendsResponse;
  isLoading: boolean;
}

export function EnergyTrendsChart({ data, isLoading }: EnergyTrendsChartProps) {
  if (isLoading) {
    return <LoadingState rows={4} title="Loading energy consumption trends…" />;
  }

  return (
    <Card className="h-full">
      <CardHeader>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <CardTitle>Energy Consumption Trend</CardTitle>
            <CardDescription>
              Daily estimated energy demand (kWh) derived from persisted deliveries.
            </CardDescription>
          </div>
          <Badge variant="outline">Estimated · Not Live Telemetry</Badge>
        </div>
      </CardHeader>
      <CardContent>
        {!data || !data.has_data ? (
          <EmptyState
            icon={Zap}
            title="No energy trend data"
            description="No deliveries matched the selected date and fleet filters."
          />
        ) : (
          <div className="space-y-3">
            <div className="h-64 w-full" aria-label="Energy consumption trend chart">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={data.points} margin={{ top: 10, right: 12, left: 0, bottom: 0 }}>
                  <defs>
                    <linearGradient id="energyFill" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#38bdf8" stopOpacity={0.35} />
                      <stop offset="95%" stopColor="#38bdf8" stopOpacity={0.0} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e3152" />
                  <XAxis dataKey="date" stroke="#8fa3c0" fontSize={12} tickLine={false} />
                  <YAxis
                    stroke="#8fa3c0"
                    fontSize={12}
                    tickLine={false}
                    tickFormatter={(v) => `${v} kWh`}
                    width={64}
                  />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: "#0c1527",
                      borderColor: "#1e3152",
                      borderRadius: "8px",
                      color: "#e6edf7",
                    }}
                    formatter={(value) => [
                      `${Number(value ?? 0).toFixed(2)} kWh`,
                      "Estimated Energy",
                    ]}
                  />
                  <Area
                    type="monotone"
                    dataKey="energy_kwh"
                    stroke="#38bdf8"
                    strokeWidth={2}
                    fillOpacity={1}
                    fill="url(#energyFill)"
                  />
                </AreaChart>
              </ResponsiveContainer>
            </div>
            <p className="text-xs text-muted-foreground">{data.note}</p>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
