import { Package, Search } from "lucide-react";
import { EmptyState } from "@/components/common/EmptyState";
import { PageHeader } from "@/components/common/PageHeader";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Table,
  TableBody,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";

export function DeliveriesPage() {
  return (
    <div className="space-y-6">
      <PageHeader
        title="Deliveries"
        description="Manage delivery jobs, payload constraints, pickup/dropoff coordinates, and time windows."
        badge="Schema Ready"
      />

      <Card>
        <CardHeader>
          <CardTitle>Delivery Search</CardTitle>
        </CardHeader>
        <CardContent>
          <form className="grid gap-4 sm:grid-cols-2" onSubmit={(e) => e.preventDefault()}>
            <div className="space-y-1.5">
              <Label htmlFor="delivery-ref">Reference or customer</Label>
              <div className="relative">
                <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
                <Input id="delivery-ref" placeholder="DEL-2026-001" className="pl-9" />
              </div>
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="delivery-priority">Priority</Label>
              <Input id="delivery-priority" placeholder="normal, high, critical" />
            </div>
          </form>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Delivery Queue</CardTitle>
        </CardHeader>
        <CardContent>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Reference</TableHead>
                <TableHead>Customer</TableHead>
                <TableHead>Load (kg)</TableHead>
                <TableHead>Time Window</TableHead>
                <TableHead>Priority</TableHead>
                <TableHead>Status</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody />
          </Table>
          <div className="pt-6">
            <EmptyState
              icon={Package}
              title="No deliveries in queue"
              description="The deliveries table supports PostGIS pickup/dropoff points and foreign-key vehicle assignments."
            />
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
