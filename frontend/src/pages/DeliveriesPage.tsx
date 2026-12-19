import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowUpDown, Package, Pencil, Plus, Search, Trash2, Upload } from "lucide-react";
import { CsvImportModal } from "@/components/common/CsvImportModal";
import { EmptyState } from "@/components/common/EmptyState";
import { LoadingState } from "@/components/common/LoadingState";
import { PageHeader } from "@/components/common/PageHeader";
import { DeliveryFormModal } from "@/components/deliveries/DeliveryFormModal";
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
import { deliveryApi } from "@/services/deliveryApi";
import type { DeliveryStatus } from "@/types/dashboard";
import type { DeliveryPayload, DeliveryPriority, DeliveryRecord } from "@/types/fleet";

const PAGE_SIZE = 10;

export function DeliveriesPage() {
  const queryClient = useQueryClient();
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState<DeliveryStatus | "">("");
  const [priority, setPriority] = useState<DeliveryPriority | "">("");
  const [sortBy, setSortBy] = useState("earliest_delivery");
  const [sortOrder, setSortOrder] = useState<"asc" | "desc">("asc");
  const [offset, setOffset] = useState(0);
  const [selected, setSelected] = useState<DeliveryRecord | null>(null);
  const [formOpen, setFormOpen] = useState(false);
  const [editing, setEditing] = useState<DeliveryRecord | null>(null);
  const [importOpen, setImportOpen] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);

  const listQuery = useQuery({
    queryKey: ["deliveries", search, status, priority, sortBy, sortOrder, offset],
    queryFn: () =>
      deliveryApi.list({
        search: search || undefined,
        status: status || undefined,
        priority: priority || undefined,
        sort_by: sortBy,
        sort_order: sortOrder,
        limit: PAGE_SIZE,
        offset,
      }),
  });

  const saveMutation = useMutation({
    mutationFn: async (payload: DeliveryPayload) =>
      editing ? deliveryApi.update(editing.id, payload) : deliveryApi.create(payload),
    onSuccess: (saved) => {
      setActionError(null);
      setFormOpen(false);
      setEditing(null);
      setSelected(saved);
      void queryClient.invalidateQueries({ queryKey: ["deliveries"] });
      void queryClient.invalidateQueries({ queryKey: ["dashboard"] });
    },
    onError: (err) => setActionError((err as Error).message),
  });

  const deleteMutation = useMutation({
    mutationFn: (id: string) => deliveryApi.remove(id),
    onSuccess: () => {
      setActionError(null);
      setSelected(null);
      void queryClient.invalidateQueries({ queryKey: ["deliveries"] });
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
        title="Deliveries"
        description="Manage delivery jobs, WGS84 pickup/dropoff coordinates, timezone-aware time windows, and CSV imports."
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
              New Delivery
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
          <div className="grid gap-4 sm:grid-cols-4">
            <div className="space-y-1">
              <Label htmlFor="delivery-ref">Reference or customer</Label>
              <div className="relative">
                <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
                <Input
                  id="delivery-ref"
                  value={search}
                  onChange={(e) => {
                    setSearch(e.target.value);
                    setOffset(0);
                  }}
                  placeholder="DEL-CSV-1001"
                  className="pl-9"
                />
              </div>
            </div>
            <div className="space-y-1">
              <Label htmlFor="delivery-status">Status</Label>
              <select
                id="delivery-status"
                value={status}
                onChange={(e) => {
                  setStatus(e.target.value as DeliveryStatus | "");
                  setOffset(0);
                }}
                className="flex h-9 w-full rounded-md border border-input bg-background/60 px-3 py-1 text-sm text-foreground"
              >
                <option value="">All statuses</option>
                <option value="pending">Pending</option>
                <option value="assigned">Assigned</option>
                <option value="in_transit">In Transit</option>
                <option value="delivered">Delivered</option>
                <option value="cancelled">Cancelled</option>
              </select>
            </div>
            <div className="space-y-1">
              <Label htmlFor="delivery-priority">Priority</Label>
              <select
                id="delivery-priority"
                value={priority}
                onChange={(e) => {
                  setPriority(e.target.value as DeliveryPriority | "");
                  setOffset(0);
                }}
                className="flex h-9 w-full rounded-md border border-input bg-background/60 px-3 py-1 text-sm text-foreground"
              >
                <option value="">All priorities</option>
                <option value="low">Low</option>
                <option value="normal">Normal</option>
                <option value="high">High</option>
                <option value="critical">Critical</option>
              </select>
            </div>
            <div className="flex items-end">
              <Button
                variant="secondary"
                onClick={() => {
                  setSearch("");
                  setStatus("");
                  setPriority("");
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
        <LoadingState rows={5} title="Loading deliveries…" />
      ) : (
        <div className="grid gap-4 xl:grid-cols-3">
          <Card className={selected ? "xl:col-span-2" : "xl:col-span-3"}>
            <CardHeader>
              <div className="flex items-center justify-between">
                <CardTitle>Delivery Queue</CardTitle>
                <Badge variant="secondary">{total} total</Badge>
              </div>
            </CardHeader>
            <CardContent>
              {!listQuery.data || listQuery.data.items.length === 0 ? (
                <EmptyState
                  icon={Package}
                  title="No deliveries found"
                  description="Create a delivery manually or import data/sample_deliveries.csv."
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
                            onClick={() => toggleSort("reference_code")}
                          >
                            Reference <ArrowUpDown className="h-3 w-3" />
                          </button>
                        </TableHead>
                        <TableHead>Customer</TableHead>
                        <TableHead>
                          <button
                            type="button"
                            className="inline-flex items-center gap-1"
                            onClick={() => toggleSort("package_weight_kg")}
                          >
                            Weight <ArrowUpDown className="h-3 w-3" />
                          </button>
                        </TableHead>
                        <TableHead>Service</TableHead>
                        <TableHead>Priority</TableHead>
                        <TableHead>Status</TableHead>
                        <TableHead>Actions</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {listQuery.data.items.map((d) => (
                        <TableRow
                          key={d.id}
                          className="cursor-pointer"
                          onClick={() => setSelected(d)}
                        >
                          <TableCell className="font-medium">{d.reference_code}</TableCell>
                          <TableCell>{d.customer_name}</TableCell>
                          <TableCell className="tabular-nums">{d.package_weight_kg} kg</TableCell>
                          <TableCell className="tabular-nums">
                            {d.service_time_minutes} min
                          </TableCell>
                          <TableCell>
                            <Badge
                              variant={
                                d.priority === "critical"
                                  ? "destructive"
                                  : d.priority === "high"
                                    ? "warning"
                                    : "secondary"
                              }
                            >
                              {d.priority}
                            </Badge>
                          </TableCell>
                          <TableCell>
                            <Badge variant={d.status === "delivered" ? "success" : "default"}>
                              {d.status.replace("_", " ")}
                            </Badge>
                          </TableCell>
                          <TableCell onClick={(e) => e.stopPropagation()}>
                            <div className="flex gap-1">
                              <Button
                                variant="ghost"
                                size="icon"
                                aria-label={`Edit ${d.reference_code}`}
                                onClick={() => {
                                  setEditing(d);
                                  setActionError(null);
                                  setFormOpen(true);
                                }}
                              >
                                <Pencil className="h-3.5 w-3.5" />
                              </Button>
                              <Button
                                variant="ghost"
                                size="icon"
                                aria-label={`Delete ${d.reference_code}`}
                                onClick={() => deleteMutation.mutate(d.id)}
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
                <CardTitle>{selected.reference_code}</CardTitle>
                <CardDescription>{selected.customer_name}</CardDescription>
              </CardHeader>
              <CardContent className="space-y-2 text-sm">
                <p>
                  <span className="text-muted-foreground">Pickup:</span> {selected.pickup_address}
                </p>
                <p>
                  <span className="text-muted-foreground">Dropoff:</span> {selected.dropoff_address}
                </p>
                <p>
                  <span className="text-muted-foreground">Weight / Service:</span>{" "}
                  {selected.package_weight_kg} kg · {selected.service_time_minutes} min
                </p>
                <p>
                  <span className="text-muted-foreground">Window (UTC):</span>{" "}
                  {new Date(selected.earliest_delivery).toISOString().slice(0, 16)} →{" "}
                  {new Date(selected.latest_delivery).toISOString().slice(0, 16)}
                </p>
                <p>
                  <span className="text-muted-foreground">Assigned EV:</span>{" "}
                  {selected.assigned_vehicle_code ?? "Unassigned"}
                </p>
              </CardContent>
            </Card>
          )}
        </div>
      )}

      <DeliveryFormModal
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
        title="Import Deliveries CSV"
        description="Upload a CSV following docs/data-dictionary.md (see data/sample_deliveries.csv)."
        open={importOpen}
        onClose={() => setImportOpen(false)}
        onPreview={(file) => deliveryApi.previewCsv(file)}
        onCommit={(file) => deliveryApi.commitCsv(file)}
        onSuccess={() => {
          void queryClient.invalidateQueries({ queryKey: ["deliveries"] });
          void queryClient.invalidateQueries({ queryKey: ["dashboard"] });
        }}
      />
    </div>
  );
}
