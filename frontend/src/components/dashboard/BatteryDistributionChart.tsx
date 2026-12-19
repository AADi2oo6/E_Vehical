import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { BatteryCharging } from "lucide-react";
import { EmptyState } from "@/components/common/EmptyState";
import { LoadingState } from "@/components/common/LoadingState";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import type { BatteryDistributionResponse } from "@/types/dashboard";

const BUCKET_COLORS = ["#ef4444", "#f59e0b", "#eab308", "#38bdf8", "#10b981"];

interface BatteryDistributionChartProps {
  data?: BatteryDistributionResponse;
  isLoading: boolean;
}

export function BatteryDistributionChart({ data, isLoading }: BatteryDistributionChartProps) {
  if (isLoading) {
    return <LoadingState rows={4} title="Loading battery SoC distribution…" />;
  }

  return (
    <Card className="h-full">
      <CardHeader>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <CardTitle>Fleet Battery SoC Distribution</CardTitle>
            <CardDescription>Vehicle counts grouped by state of charge (%).</CardDescription>
          </div>
          {data?.average_soc_pct !== null && data?.average_soc_pct !== undefined && (
            <Badge variant="secondary">Avg {data.average_soc_pct.toFixed(1)}% SoC</Badge>
          )}
        </div>
      </CardHeader>
      <CardContent>
        {!data || !data.has_data ? (
          <EmptyState
            icon={BatteryCharging}
            title="No battery data"
            description="Add or seed fleet vehicles to inspect state-of-charge distribution."
          />
        ) : (
          <div className="h-64 w-full" aria-label="Fleet battery SoC distribution chart">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.buckets} margin={{ top: 10, right: 12, left: 0, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e3152" vertical={false} />
                <XAxis dataKey="bucket" stroke="#8fa3c0" fontSize={12} tickLine={false} />
                <YAxis
                  allowDecimals={false}
                  stroke="#8fa3c0"
                  fontSize={12}
                  tickLine={false}
                  width={36}
                />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#0c1527",
                    borderColor: "#1e3152",
                    borderRadius: "8px",
                    color: "#e6edf7",
                  }}
                  formatter={(value) => [Number(value ?? 0), "Vehicles"]}
                />
                <Bar dataKey="count" radius={[6, 6, 0, 0]}>
                  {data.buckets.map((entry, idx) => (
                    <Cell
                      key={entry.bucket}
                      fill={BUCKET_COLORS[idx % BUCKET_COLORS.length]}
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
