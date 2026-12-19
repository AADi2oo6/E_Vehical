import { useEffect } from "react";
import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { X } from "lucide-react";
import { z } from "zod";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import type { DeliveryPayload, DeliveryRecord } from "@/types/fleet";

const deliverySchema = z
  .object({
    reference_code: z.string().trim().max(48).optional(),
    customer_name: z.string().trim().min(1, "Required").max(160),
    pickup_address: z.string().trim().min(1, "Required").max(255),
    dropoff_address: z.string().trim().min(1, "Required").max(255),
    pickup_lat: z.number().min(-90).max(90),
    pickup_lon: z.number().min(-180).max(180),
    dropoff_lat: z.number().min(-90).max(90),
    dropoff_lon: z.number().min(-180).max(180),
    package_weight_kg: z.number().min(0).max(50000),
    service_time_minutes: z.number().int().min(0).max(480),
    earliest_delivery: z.string().min(1, "Required"),
    latest_delivery: z.string().min(1, "Required"),
    priority: z.enum(["low", "normal", "high", "critical"]),
    status: z.enum(["pending", "assigned", "in_transit", "delivered", "cancelled"]),
    notes: z.string().optional(),
  })
  .refine((v) => new Date(v.latest_delivery).getTime() > new Date(v.earliest_delivery).getTime(), {
    message: "Latest delivery must be after earliest delivery",
    path: ["latest_delivery"],
  });

type DeliveryFormValues = z.infer<typeof deliverySchema>;

function toLocalInputValue(iso: string) {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "";
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getUTCFullYear()}-${pad(d.getUTCMonth() + 1)}-${pad(d.getUTCDate())}T${pad(
    d.getUTCHours(),
  )}:${pad(d.getUTCMinutes())}`;
}

function toUtcIso(value: string) {
  if (!value) return "";
  if (value.endsWith("Z") || /[+-]\d{2}:\d{2}$/.test(value)) return value;
  return `${value}:00Z`;
}

interface DeliveryFormModalProps {
  open: boolean;
  editing: DeliveryRecord | null;
  onClose: () => void;
  onSubmit: (payload: DeliveryPayload) => Promise<void>;
  serverError?: string | null;
}

export function DeliveryFormModal({
  open,
  editing,
  onClose,
  onSubmit,
  serverError,
}: DeliveryFormModalProps) {
  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isSubmitting },
  } = useForm<DeliveryFormValues>({
    resolver: zodResolver(deliverySchema),
  });

  useEffect(() => {
    if (!open) return;
    if (editing) {
      reset({
        reference_code: editing.reference_code,
        customer_name: editing.customer_name,
        pickup_address: editing.pickup_address,
        dropoff_address: editing.dropoff_address,
        pickup_lat: editing.pickup_coordinates?.latitude ?? 12.9716,
        pickup_lon: editing.pickup_coordinates?.longitude ?? 77.5946,
        dropoff_lat: editing.dropoff_coordinates?.latitude ?? 12.9784,
        dropoff_lon: editing.dropoff_coordinates?.longitude ?? 77.6408,
        package_weight_kg: editing.package_weight_kg,
        service_time_minutes: editing.service_time_minutes,
        earliest_delivery: toLocalInputValue(editing.earliest_delivery),
        latest_delivery: toLocalInputValue(editing.latest_delivery),
        priority: editing.priority,
        status: editing.status,
        notes: editing.notes ?? "",
      });
    } else {
      reset({
        reference_code: "",
        customer_name: "",
        pickup_address: "North Hub Depot",
        dropoff_address: "",
        pickup_lat: 12.9716,
        pickup_lon: 77.5946,
        dropoff_lat: 12.9784,
        dropoff_lon: 77.6408,
        package_weight_kg: 100,
        service_time_minutes: 15,
        earliest_delivery: "2026-12-21T09:00",
        latest_delivery: "2026-12-21T12:00",
        priority: "normal",
        status: "pending",
        notes: "",
      });
    }
  }, [editing, open, reset]);

  if (!open) return null;

  const submitForm = async (values: DeliveryFormValues) => {
    await onSubmit({
      reference_code: values.reference_code || undefined,
      customer_name: values.customer_name,
      pickup_address: values.pickup_address,
      dropoff_address: values.dropoff_address,
      pickup_coordinates: { latitude: values.pickup_lat, longitude: values.pickup_lon },
      dropoff_coordinates: { latitude: values.dropoff_lat, longitude: values.dropoff_lon },
      package_weight_kg: values.package_weight_kg,
      service_time_minutes: values.service_time_minutes,
      earliest_delivery: toUtcIso(values.earliest_delivery),
      latest_delivery: toUtcIso(values.latest_delivery),
      priority: values.priority,
      status: values.status,
      notes: values.notes || null,
    });
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-xs"
      role="dialog"
      aria-modal="true"
      aria-label={editing ? "Edit Delivery" : "Create Delivery"}
    >
      <Card className="max-h-[90vh] w-full max-w-2xl overflow-y-auto">
        <CardHeader className="flex flex-row items-start justify-between gap-4">
          <div>
            <CardTitle>{editing ? `Edit ${editing.reference_code}` : "Create Delivery"}</CardTitle>
            <CardDescription>
              Coordinates use WGS84 (EPSG:4326). Time windows are saved in UTC.
            </CardDescription>
          </div>
          <Button variant="ghost" size="icon" onClick={onClose} aria-label="Close form">
            <X className="h-4 w-4" />
          </Button>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleSubmit(submitForm)} className="grid gap-4 sm:grid-cols-2">
            {serverError && (
              <div className="sm:col-span-2 rounded-md border border-red-500/40 bg-red-500/10 p-3 text-sm text-red-200">
                {serverError}
              </div>
            )}

            <div className="space-y-1">
              <Label htmlFor="d-ref">Reference Code</Label>
              <Input
                id="d-ref"
                {...register("reference_code")}
                placeholder="Auto-generated if blank"
                disabled={Boolean(editing)}
              />
            </div>

            <div className="space-y-1">
              <Label htmlFor="d-cust">Customer Name *</Label>
              <Input id="d-cust" {...register("customer_name")} />
              {errors.customer_name && (
                <p className="text-xs text-red-300">{errors.customer_name.message}</p>
              )}
            </div>

            <div className="space-y-1">
              <Label htmlFor="d-paddr">Pickup Address *</Label>
              <Input id="d-paddr" {...register("pickup_address")} />
            </div>

            <div className="space-y-1">
              <Label htmlFor="d-daddr">Dropoff Address *</Label>
              <Input id="d-daddr" {...register("dropoff_address")} />
            </div>

            <div className="space-y-1">
              <Label htmlFor="d-plat">Pickup Lat *</Label>
              <Input
                id="d-plat"
                type="number"
                step="0.0001"
                {...register("pickup_lat", { valueAsNumber: true })}
              />
            </div>

            <div className="space-y-1">
              <Label htmlFor="d-plon">Pickup Lon *</Label>
              <Input
                id="d-plon"
                type="number"
                step="0.0001"
                {...register("pickup_lon", { valueAsNumber: true })}
              />
            </div>

            <div className="space-y-1">
              <Label htmlFor="d-dlat">Dropoff Lat *</Label>
              <Input
                id="d-dlat"
                type="number"
                step="0.0001"
                {...register("dropoff_lat", { valueAsNumber: true })}
              />
            </div>

            <div className="space-y-1">
              <Label htmlFor="d-dlon">Dropoff Lon *</Label>
              <Input
                id="d-dlon"
                type="number"
                step="0.0001"
                {...register("dropoff_lon", { valueAsNumber: true })}
              />
            </div>

            <div className="space-y-1">
              <Label htmlFor="d-weight">Package Weight (kg) *</Label>
              <Input
                id="d-weight"
                type="number"
                step="0.1"
                {...register("package_weight_kg", { valueAsNumber: true })}
              />
            </div>

            <div className="space-y-1">
              <Label htmlFor="d-svc">Service Time (min) *</Label>
              <Input
                id="d-svc"
                type="number"
                {...register("service_time_minutes", { valueAsNumber: true })}
              />
            </div>

            <div className="space-y-1">
              <Label htmlFor="d-start">Earliest Delivery (UTC) *</Label>
              <Input id="d-start" type="datetime-local" {...register("earliest_delivery")} />
            </div>

            <div className="space-y-1">
              <Label htmlFor="d-end">Latest Delivery (UTC) *</Label>
              <Input id="d-end" type="datetime-local" {...register("latest_delivery")} />
              {errors.latest_delivery && (
                <p className="text-xs text-red-300">{errors.latest_delivery.message}</p>
              )}
            </div>

            <div className="space-y-1">
              <Label htmlFor="d-prio">Priority *</Label>
              <select
                id="d-prio"
                {...register("priority")}
                className="flex h-9 w-full rounded-md border border-input bg-background/60 px-3 py-1 text-sm text-foreground"
              >
                <option value="low">Low</option>
                <option value="normal">Normal</option>
                <option value="high">High</option>
                <option value="critical">Critical</option>
              </select>
            </div>

            <div className="space-y-1">
              <Label htmlFor="d-status">Status *</Label>
              <select
                id="d-status"
                {...register("status")}
                className="flex h-9 w-full rounded-md border border-input bg-background/60 px-3 py-1 text-sm text-foreground"
              >
                <option value="pending">Pending</option>
                <option value="assigned">Assigned</option>
                <option value="in_transit">In Transit</option>
                <option value="delivered">Delivered</option>
                <option value="cancelled">Cancelled</option>
              </select>
            </div>

            <div className="sm:col-span-2 flex justify-end gap-2 pt-2">
              <Button type="button" variant="outline" onClick={onClose}>
                Cancel
              </Button>
              <Button type="submit" disabled={isSubmitting}>
                {isSubmitting ? "Saving…" : editing ? "Save Changes" : "Create Delivery"}
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>
    </div>
  );
}
