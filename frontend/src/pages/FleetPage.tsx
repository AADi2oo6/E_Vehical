import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowUpDown,
  Pencil,
  Plus,
  Search,
  Trash2,
  Truck,
  Upload,
} from "lucide-react";
import { CsvImportModal } from "@/components/common/CsvImportModal";
import { EmptyState } from "@/components/common/EmptyState";
import { LoadingState } from "@/components/common/LoadingState";
import { PageHeader } from "@/components/common/PageHeader";
import { VehicleFormModal } from "@/components/fleet/VehicleFormModal";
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
import { fleetApi } from "@/services/fleetApi";
import type { VehicleStatus } from "@/types/dashboard";
import type { VehiclePayload, VehicleRecord } from "@/types/fleet";

const STATUS_VARIANTS: Record<
  VehicleStatus,
  "success" | "default" | "warning" | "destructive" | "secondary"
> = {
  available: "success",
  en_route: "default",
  charging: "warning",
  maintenance: "destructive",
  offline: "secondary",
};

const PAGE_SIZE = 10;

export function FleetPage() {
  const queryClient = useQueryClient();
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState<VehicleStatus | "">("");
  const [sortBy, setSortBy] = useState("updated_at");
  const [sortOrder, setSortOrder] = useState<"asc" | "desc">("desc");
  const [offset, setOffset] = useState(0);
  const [selected, setSelected] = useState<VehicleRecord | null>(null);
  const [formOpen, setFormOpen] = useState(false);
  const [editing, setEditing] = useState<VehicleRecord | null>(null);
  const [importOpen, setImportOpen] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);

  const listQuery = useQuery({
    queryKey: ["vehicles", search, status, sortBy, sortOrder, offset],
    queryFn: () =>
      fleetApi.list({
        search: search || undefined,
        status: status || undefined,
        sort_by: sortBy,
        sort_order: sortOrder,
        limit: PAGE_SIZE,
        offset,
      }),
  });

  const saveMutation = useMutation({
    mutationFn: async (payload: VehiclePayload) =>
      editing ? fleetApi.update(editing.id, payload) : fleetApi.create(payload),
    onSuccess: (saved) => {
      setActionError(null);
      setFormOpen(false);
      setEditing(null);
      setSelected(saved);
      void queryClient.invalidateQueries({ queryKey: ["vehicles"] });
      void queryClient.invalidateQueries({ queryKey: ["dashboard"] });
    },
    onError: (err) => setActionError((err as Error).message),
  });

  const deleteMutation = useMutation({
    mutationFn: (id: string) => fleetApi.remove(id),
    onSuccess: () => {
      setActionError(null);
      setSelected(null);
      void queryClient.invalidateQueries({ queryKey: ["vehicles"] });
      void queryClient.invalidateQueries({ queryKey: ["dashboard"] });
    },
    onError: (err) => setActionError((err as Error).message),
  });

  const toggleSort = (col: string) => {
    if (sortBy === col) {
      setSortOrder((prev) => (prev === "asc" ? "desc" : "asc"));
    } else {
      setSortBy(col);
      setSortOrder("asc");
    }
    setOffset(0);
  };

  const total = listQuery.data?.total ?? 0;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Fleet Management"
        description="Manage electric vehicles, battery packs, SoC/SoH constraints, WGS84 locations, and CSV bulk imports."
        badge="Section 3"
        actions={
          <>
            <Button variant="outline" size="sm" onClick={() => setImportOpen(true)}>
              <Upload className="h-4 w-4" />
              Import CSV
            </Button>
            <Button
              size="sm"
              onClick={() => {
                setEditing(null);
                setActionError(null);
                setFormOpen(true);
              }}
            >
              <Plus className="h-4 w-4" />
              Add Vehicle
            </Button>
          </>
        }
      />

      {actionError && !formOpen && (
        <div
          role="alert"
          className="rounded-lg border border-red-500/40 bg-red-500/10 p-3 text-sm text-red-200"
        >
          {actionError}
        </div>
      )}

      <Card>
        <CardHeader className="pb-3">
          <CardTitle className="text-sm">Search & Filter</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="grid gap-4 sm:grid-cols-3">
            <div className="space-y-1">
              <Label htmlFor="fleet-search">Search registration, model, or VIN</Label>
              <div className="relative">
                <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
                <Input
                  id="fleet-search"
                  value={search}
                  onChange={(e) => {
                    setSearch(e.target.value);
                    setOffset(0);
                  }}
                  placeholder="KA-01-EV-2001"
                  className="pl-9"
                />
              </div>
            </div>
            <div className="space-y-1">
              <Label htmlFor="fleet-status">Status</Label>
              <select
                id="fleet-status"
                value={status}
                onChange={(e) => {
                  setStatus(e.target.value as VehicleStatus | "");
                  setOffset(0);
                }}
                className="flex h-9 w-full rounded-md border border-input bg-background/60 px-3 py-1 text-sm text-foreground"
              >
                <option value="">All statuses</option>
                <option value="available">Available</option>
                <option value="en_route">En Route</option>
                <option value="charging">Charging</option>
                <option value="maintenance">Maintenance</option>
                <option value="offline">Offline</option>
              </select>
            </div>
            <div className="flex items-end">
              <Button
                variant="secondary"
                onClick={() => {
                  setSearch("");
                  setStatus("");
                  setOffset(0);
                }}
              >
                Reset
              </Button>
            </div>
          </div>
        </CardContent>
      </Card>

      {listQuery.isLoading ? (
        <LoadingState rows={5} title="Loading fleet vehicles…" />
      ) : (
        <div className="grid gap-4 xl:grid-cols-3">
          <Card className={selected ? "xl:col-span-2" : "xl:col-span-3"}>
            <CardHeader>
              <div className="flex items-center justify-between">
                <CardTitle>Registered EVs</CardTitle>
                <Badge variant="secondary">{total} total</Badge>
              </div>
            </CardHeader>
            <CardContent>
              {!listQuery.data || listQuery.data.items.length === 0 ? (
                <EmptyState
                  icon={Truck}
                  title="No vehicles found"
                  description="Add a vehicle manually or import data/sample_vehicles.csv."
                />
              ) : (
                <>
                  <Table>
                    <TableHeader>
                      <TableRow>
                        <TableHead>
                          <button
                            type="button"
                            className="inline-flex items-center gap-1"
                            onClick={() => toggleSort("registration")}
                          >
                            Registration <ArrowUpDown className="h-3 w-3" />
                          </button>
                        </TableHead>
                        <TableHead>
                          <button
                            type="button"
                            className="inline-flex items-center gap-1"
                            onClick={() => toggleSort("model")}
                          >
                            Model <ArrowUpDown className="h-3 w-3" />
                          </button>
                        </TableHead>
                        <TableHead>
                          <button
                            type="button"
                            className="inline-flex items-center gap-1"
                            onClick={() => toggleSort("soc_pct")}
                          >
                            SoC / SoH <ArrowUpDown className="h-3 w-3" />
                          </button>
                        </TableHead>
                        <TableHead>Payload</TableHead>
                        <TableHead>Connector</TableHead>
                        <TableHead>Status</TableHead>
                        <TableHead>Actions</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {listQuery.data.items.map((v) => (
                        <TableRow
                          key={v.id}
                          className="cursor-pointer"
                          onClick={() => setSelected(v)}
                        >
                          <TableCell className="font-medium">{v.registration}</TableCell>
                          <TableCell>
                            {v.make} {v.model}
                          </TableCell>
                          <TableCell className="tabular-nums">
                            {v.soc_pct.toFixed(0)}% / {v.soh_pct.toFixed(0)}%
                          </TableCell>
                          <TableCell className="tabular-nums">{v.payload_capacity_kg} kg</TableCell>
                          <TableCell>{v.connector_type}</TableCell>
                          <TableCell>
                            <Badge variant={STATUS_VARIANTS[v.status]}>
                              {v.status.replace("_", " ")}
                            </Badge>
                          </TableCell>
                          <TableCell onClick={(e) => e.stopPropagation()}>
                            <div className="flex gap-1">
                              <Button
                                variant="ghost"
                                size="icon"
                                aria-label={`Edit ${v.registration}`}
                                onClick={() => {
                                  setEditing(v);
                                  setActionError(null);
                                  setFormOpen(true);
                                }}
                              >
                                <Pencil className="h-3.5 w-3.5" />
                              </Button>
                              <Button
                                variant="ghost"
                                size="icon"
                                aria-label={`Delete ${v.registration}`}
                                onClick={() => deleteMutation.mutate(v.id)}
                                disabled={deleteMutation.isPending}
                              >
                                <Trash2 className="h-3.5 w-3.5 text-red-400" />
                              </Button>
                            </div>
                          </TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>

                  <div className="mt-4 flex items-center justify-between text-xs text-muted-foreground">
                    <span>
                      Showing {offset + 1}–{Math.min(offset + PAGE_SIZE, total)} of {total}
                    </span>
                    <div className="flex gap-2">
                      <Button
                        variant="outline"
                        size="sm"
                        disabled={offset === 0}
                        onClick={() => setOffset((o) => Math.max(0, o - PAGE_SIZE))}
                      >
                        Previous
                      </Button>
                      <Button
                        variant="outline"
                        size="sm"
                        disabled={offset + PAGE_SIZE >= total}
                        onClick={() => setOffset((o) => o + PAGE_SIZE)}
                      >
                        Next
                      </Button>
                    </div>
                  </div>
                </>
              )}
            </CardContent>
          </Card>

          {selected && (
            <Card>
              <CardHeader>
                <CardTitle>{selected.registration}</CardTitle>
                <CardDescription>
                  {selected.make} {selected.model} ({selected.model_year})
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-2 text-sm">
                <p>
                  <span className="text-muted-foreground">Battery:</span>{" "}
                  {selected.battery_capacity_kwh} kWh ({selected.consumption_kwh_per_km} kWh/km)
                </p>
                <p>
                  <span className="text-muted-foreground">SoC / SoH:</span> {selected.soc_pct}% /{" "}
                  {selected.soh_pct}%
                </p>
                <p>
                  <span className="text-muted-foreground">Payload:</span>{" "}
                  {selected.payload_capacity_kg} kg
                </p>
                <p>
                  <span className="text-muted-foreground">Connector:</span>{" "}
                  {selected.connector_type}
                </p>
                <p>
                  <span className="text-muted-foreground">Location (WGS84):</span>{" "}
                  {selected.current_location
                    ? `${selected.current_location.latitude.toFixed(4)}, ${selected.current_location.longitude.toFixed(4)}`
                    : "Not set"}
                </p>
                <p>
                  <span className="text-muted-foreground">Active deliveries:</span>{" "}
                  {selected.active_delivery_count}
                </p>
              </CardContent>
            </Card>
          )}
        </div>
      )}

      <VehicleFormModal
        open={formOpen}
        editing={editing}
        onClose={() => {
          setFormOpen(false);
          setEditing(null);
        }}
        onSubmit={async (payload) => {
          await saveMutation.mutateAsync(payload);
        }}
        serverError={formOpen ? actionError : null}
      />

      <CsvImportModal
        title="Import Vehicles CSV"
        description="Upload a CSV following docs/data-dictionary.md (see data/sample_vehicles.csv)."
        open={importOpen}
        onClose={() => setImportOpen(false)}
        onPreview={(file) => fleetApi.previewCsv(file)}
        onCommit={(file) => fleetApi.commitCsv(file)}
        onSuccess={() => {
          void queryClient.invalidateQueries({ queryKey: ["vehicles"] });
          void queryClient.invalidateQueries({ queryKey: ["dashboard"] });
        }}
      />
    </div>
  );
}
