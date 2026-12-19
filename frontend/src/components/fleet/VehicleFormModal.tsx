import { useEffect } from "react";
import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { X } from "lucide-react";
import { z } from "zod";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import type { VehiclePayload, VehicleRecord } from "@/types/fleet";

const vehicleSchema = z.object({
  registration: z.string().trim().min(2, "Required (min 2 chars)").max(40),
  make: z.string().trim().min(1, "Required").max(80),
  model: z.string().trim().min(1, "Required").max(80),
  model_year: z.number().int().min(2010).max(2035),
  battery_capacity_kwh: z.number().gt(0, "Must be > 0").max(2000),
  consumption_kwh_per_km: z.number().gt(0, "Must be > 0").max(10),
  soc_pct: z.number().min(0, "0–100").max(100, "0–100"),
  soh_pct: z.number().min(0, "0–100").max(100, "0–100"),
  payload_capacity_kg: z.number().min(0, "Must be >= 0").max(100000),
  connector_type: z.string().trim().min(1, "Required").max(40),
  depot_name: z.string().trim().max(120).optional(),
  status: z.enum(["available", "en_route", "charging", "maintenance", "offline"]),
  latitude: z.string().optional(),
  longitude: z.string().optional(),
});

type VehicleFormValues = z.infer<typeof vehicleSchema>;

interface VehicleFormModalProps {
  open: boolean;
  editing: VehicleRecord | null;
  onClose: () => void;
  onSubmit: (payload: VehiclePayload) => Promise<void>;
  serverError?: string | null;
}

export function VehicleFormModal({
  open,
  editing,
  onClose,
  onSubmit,
  serverError,
}: VehicleFormModalProps) {
  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isSubmitting },
  } = useForm<VehicleFormValues>({
    resolver: zodResolver(vehicleSchema),
    defaultValues: {
      registration: "",
      make: "Rivian",
      model: "EDV-500",
      model_year: 2025,
      battery_capacity_kwh: 75,
      consumption_kwh_per_km: 0.28,
      soc_pct: 100,
      soh_pct: 100,
      payload_capacity_kg: 1200,
      connector_type: "CCS2",
      depot_name: "",
      status: "available",
      latitude: "",
      longitude: "",
    },
  });

  useEffect(() => {
    if (!open) return;
    if (editing) {
      reset({
        registration: editing.registration,
        make: editing.make,
        model: editing.model,
        model_year: editing.model_year,
        battery_capacity_kwh: editing.battery_capacity_kwh,
        consumption_kwh_per_km: editing.consumption_kwh_per_km,
        soc_pct: editing.soc_pct,
        soh_pct: editing.soh_pct,
        payload_capacity_kg: editing.payload_capacity_kg,
        connector_type: editing.connector_type,
        depot_name: editing.depot_name ?? "",
        status: editing.status,
        latitude: editing.current_location ? String(editing.current_location.latitude) : "",
        longitude: editing.current_location ? String(editing.current_location.longitude) : "",
      });
    } else {
      reset({
        registration: "",
        make: "Rivian",
        model: "EDV-500",
        model_year: 2025,
        battery_capacity_kwh: 75,
        consumption_kwh_per_km: 0.28,
        soc_pct: 90,
        soh_pct: 99,
        payload_capacity_kg: 1200,
        connector_type: "CCS2",
        depot_name: "",
        status: "available",
        latitude: "",
        longitude: "",
      });
    }
  }, [editing, open, reset]);

  if (!open) return null;

  const submitForm = async (values: VehicleFormValues) => {
    const lat = values.latitude?.trim();
    const lon = values.longitude?.trim();
    const current_location =
      lat && lon ? { latitude: Number(lat), longitude: Number(lon) } : null;

    await onSubmit({
      registration: values.registration,
      make: values.make,
      model: values.model,
      model_year: values.model_year,
      battery_capacity_kwh: values.battery_capacity_kwh,
      consumption_kwh_per_km: values.consumption_kwh_per_km,
      soc_pct: values.soc_pct,
      soh_pct: values.soh_pct,
      payload_capacity_kg: values.payload_capacity_kg,
      connector_type: values.connector_type,
      depot_name: values.depot_name || null,
      status: values.status,
      current_location,
    });
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-xs"
      role="dialog"
      aria-modal="true"
      aria-label={editing ? "Edit Vehicle" : "Add Vehicle"}
    >
      <Card className="max-h-[90vh] w-full max-w-2xl overflow-y-auto">
        <CardHeader className="flex flex-row items-start justify-between gap-4">
          <div>
            <CardTitle>{editing ? `Edit ${editing.registration}` : "Add EV Vehicle"}</CardTitle>
            <CardDescription>
              Coordinates use WGS84 (EPSG:4326). SoC/SoH must be between 0 and 100%.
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
              <Label htmlFor="v-reg">Registration *</Label>
              <Input id="v-reg" {...register("registration")} placeholder="KA-01-EV-2001" />
              {errors.registration && (
                <p className="text-xs text-red-300">{errors.registration.message}</p>
              )}
            </div>

            <div className="space-y-1">
              <Label htmlFor="v-status">Status *</Label>
              <select
                id="v-status"
                {...register("status")}
                className="flex h-9 w-full rounded-md border border-input bg-background/60 px-3 py-1 text-sm text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              >
                <option value="available">Available</option>
                <option value="en_route">En Route</option>
                <option value="charging">Charging</option>
                <option value="maintenance">Maintenance</option>
                <option value="offline">Offline</option>
              </select>
            </div>

            <div className="space-y-1">
              <Label htmlFor="v-make">Make *</Label>
              <Input id="v-make" {...register("make")} />
            </div>

            <div className="space-y-1">
              <Label htmlFor="v-model">Model *</Label>
              <Input id="v-model" {...register("model")} />
              {errors.model && <p className="text-xs text-red-300">{errors.model.message}</p>}
            </div>

            <div className="space-y-1">
              <Label htmlFor="v-cap">Battery Capacity (kWh) *</Label>
              <Input
                id="v-cap"
                type="number"
                step="0.1"
                {...register("battery_capacity_kwh", { valueAsNumber: true })}
              />
              {errors.battery_capacity_kwh && (
                <p className="text-xs text-red-300">{errors.battery_capacity_kwh.message}</p>
              )}
            </div>

            <div className="space-y-1">
              <Label htmlFor="v-cons">Consumption (kWh/km) *</Label>
              <Input
                id="v-cons"
                type="number"
                step="0.01"
                {...register("consumption_kwh_per_km", { valueAsNumber: true })}
              />
              {errors.consumption_kwh_per_km && (
                <p className="text-xs text-red-300">{errors.consumption_kwh_per_km.message}</p>
              )}
            </div>

            <div className="space-y-1">
              <Label htmlFor="v-soc">SoC (%) *</Label>
              <Input
                id="v-soc"
                type="number"
                step="0.1"
                {...register("soc_pct", { valueAsNumber: true })}
              />
              {errors.soc_pct && <p className="text-xs text-red-300">{errors.soc_pct.message}</p>}
            </div>

            <div className="space-y-1">
              <Label htmlFor="v-soh">SoH (%) *</Label>
              <Input
                id="v-soh"
                type="number"
                step="0.1"
                {...register("soh_pct", { valueAsNumber: true })}
              />
              {errors.soh_pct && <p className="text-xs text-red-300">{errors.soh_pct.message}</p>}
            </div>

            <div className="space-y-1">
              <Label htmlFor="v-payload">Payload Capacity (kg) *</Label>
              <Input
                id="v-payload"
                type="number"
                step="1"
                {...register("payload_capacity_kg", { valueAsNumber: true })}
              />
            </div>

            <div className="space-y-1">
              <Label htmlFor="v-conn">Connector Type *</Label>
              <Input id="v-conn" {...register("connector_type")} placeholder="CCS2" />
            </div>

            <div className="space-y-1">
              <Label htmlFor="v-depot">Depot</Label>
              <Input id="v-depot" {...register("depot_name")} placeholder="North Hub Depot" />
            </div>

            <div className="space-y-1">
              <Label htmlFor="v-year">Model Year</Label>
              <Input id="v-year" type="number" {...register("model_year", { valueAsNumber: true })} />
            </div>

            <div className="space-y-1">
              <Label htmlFor="v-lat">Latitude (WGS84)</Label>
              <Input id="v-lat" {...register("latitude")} placeholder="12.9716" />
            </div>

            <div className="space-y-1">
              <Label htmlFor="v-lon">Longitude (WGS84)</Label>
              <Input id="v-lon" {...register("longitude")} placeholder="77.5946" />
            </div>

            <div className="sm:col-span-2 flex justify-end gap-2 pt-2">
              <Button type="button" variant="outline" onClick={onClose}>
                Cancel
              </Button>
              <Button type="submit" disabled={isSubmitting}>
                {isSubmitting ? "Saving…" : editing ? "Save Changes" : "Create Vehicle"}
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>
    </div>
  );
}
