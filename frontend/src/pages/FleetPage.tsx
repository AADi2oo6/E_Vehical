import { Plus, Search, Truck } from "lucide-react";
import { EmptyState } from "@/components/common/EmptyState";
import { PageHeader } from "@/components/common/PageHeader";
import { Button } from "@/components/ui/button";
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

export function FleetPage() {
  return (
    <div className="space-y-6">
      <PageHeader
        title="Fleet Management"
        description="Monitor electric vehicles, battery specifications, state of charge, and depot assignments."
        badge="Schema Ready"
        actions={
          <Button size="sm" disabled>
            <Plus className="h-4 w-4" />
            Add Vehicle
          </Button>
        }
      />

      <Card>
        <CardHeader>
          <CardTitle>Filter Fleet</CardTitle>
        </CardHeader>
        <CardContent>
          <form className="grid gap-4 sm:grid-cols-3" onSubmit={(e) => e.preventDefault()}>
            <div className="space-y-1.5">
              <Label htmlFor="fleet-search">Search fleet code or VIN</Label>
              <div className="relative">
                <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
                <Input id="fleet-search" placeholder="EV-101" className="pl-9" />
              </div>
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="fleet-depot">Depot</Label>
              <Input id="fleet-depot" placeholder="All depots" />
            </div>
            <div className="flex items-end">
              <Button type="submit" variant="secondary" className="w-full sm:w-auto">
                Apply Filters
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Registered EVs</CardTitle>
        </CardHeader>
        <CardContent>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Fleet Code</TableHead>
                <TableHead>Vehicle</TableHead>
                <TableHead>Battery Spec</TableHead>
                <TableHead>SoC / SoH</TableHead>
                <TableHead>Status</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody />
          </Table>
          <div className="pt-6">
            <EmptyState
              icon={Truck}
              title="No vehicles loaded"
              description="Seed PostgreSQL with data/seed.py and wire fleet CRUD endpoints in the next section to populate this table."
            />
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
