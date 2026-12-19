import {
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
} from "recharts";
import { Package } from "lucide-react";
import { EmptyState } from "@/components/common/EmptyState";
import { LoadingState } from "@/components/common/LoadingState";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import type { DeliveryStatus, DeliveryStatusResponse } from "@/types/dashboard";

const STATUS_META: Record<DeliveryStatus, { label: string; color: string }> = {
  pending: { label: "Pending", color: "#94a3b8" },
  assigned: { label: "Assigned", color: "#38bdf8" },
  in_transit: { label: "In Transit", color: "#818cf8" },
  delivered: { label: "Delivered", color: "#10b981" },
  cancelled: { label: "Cancelled", color: "#ef4444" },
};

interface DeliveryStatusChartProps {
  data?: DeliveryStatusResponse;
  isLoading: boolean;
}

export function DeliveryStatusChart({ data, isLoading }: DeliveryStatusChartProps) {
  if (isLoading) {
    return <LoadingState rows={4} title="Loading delivery status breakdown…" />;
  }

  const chartData = (data?.items ?? [])
    .filter((item) => item.count > 0)
    .map((item) => ({
      name: STATUS_META[item.status].label,
      value: item.count,
      color: STATUS_META[item.status].color,
    }));

  return (
    <Card className="h-full">
      <CardHeader>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <CardTitle>Delivery Status</CardTitle>
            <CardDescription>Distribution of persisted delivery jobs.</CardDescription>
          </div>
          {data && <Badge variant="secondary">{data.total_deliveries} total</Badge>}
        </div>
      </CardHeader>
      <CardContent>
        {!data || !data.has_data || chartData.length === 0 ? (
          <EmptyState
            icon={Package}
            title="No deliveries recorded"
            description="No deliveries match the current filters."
          />
        ) : (
          <div className="h-64 w-full" aria-label="Delivery status distribution chart">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={chartData}
                  dataKey="value"
                  nameKey="name"
                  cx="50%"
                  cy="45%"
                  innerRadius={52}
                  outerRadius={80}
                  paddingAngle={3}
                >
                  {chartData.map((entry) => (
                    <Cell key={entry.name} fill={entry.color} />
                  ))}
                </Pie>
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#0c1527",
                    borderColor: "#1e3152",
                    borderRadius: "8px",
                    color: "#e6edf7",
                  }}
                />
                <Legend wrapperStyle={{ fontSize: "12px", color: "#8fa3c0" }} />
              </PieChart>
            </ResponsiveContainer>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
