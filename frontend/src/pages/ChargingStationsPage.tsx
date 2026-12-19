import { useQuery } from "@tanstack/react-query";
import { MapPin } from "lucide-react";
import { CircleMarker, MapContainer, Popup, TileLayer } from "react-leaflet";
import "leaflet/dist/leaflet.css";
import { EmptyState } from "@/components/common/EmptyState";
import { LoadingState } from "@/components/common/LoadingState";
import { PageHeader } from "@/components/common/PageHeader";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { chargingApi } from "@/services/chargingApi";

const DEFAULT_CENTER: [number, number] = [12.9716, 77.5946];

export function ChargingStationsPage() {
  const stationsQuery = useQuery({
    queryKey: ["charging-stations"],
    queryFn: () => chargingApi.listStations(),
  });

  const stations = stationsQuery.data?.items ?? [];
  const firstLoc = stations.find((s) => s.location)?.location;
  const center: [number, number] = firstLoc
    ? [firstLoc.latitude, firstLoc.longitude]
    : DEFAULT_CENTER;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Charging Stations"
        description="Interactive map of depot and public stations with power capacity, connector compatibility, hours, and tariffs."
        badge="Section 7"
      />

      <Card>
        <CardHeader>
          <CardTitle>Station Map (OpenStreetMap)</CardTitle>
          <CardDescription>{stations.length} registered station(s)</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="h-[380px] w-full overflow-hidden rounded-lg border border-border">
            <MapContainer
              center={center}
              zoom={11}
              style={{ height: "100%", width: "100%" }}
              scrollWheelZoom
            >
              <TileLayer
                attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
                url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
              />
              {stations.map(
                (st) =>
                  st.location && (
                    <CircleMarker
                      key={st.id}
                      center={[st.location.latitude, st.location.longitude]}
                      radius={8}
                      pathOptions={{
                        color: st.status === "operational" ? "#10b981" : "#f59e0b",
                        fillColor: st.status === "operational" ? "#10b981" : "#f59e0b",
                        fillOpacity: 0.85,
                      }}
                    >
                      <Popup>
                        <div className="text-xs">
                          <p className="font-semibold">{st.name}</p>
                          <p>
                            {st.available_ports}/{st.total_ports} ports free · {st.max_power_kw} kW
                          </p>
                          <p>Grid cap: {st.station_power_capacity_kw} kW</p>
                          <p>Tariff: ${st.cost_per_kwh.toFixed(2)}/kWh</p>
                          <p>Connectors: {st.connector_types}</p>
                        </div>
                      </Popup>
                    </CircleMarker>
                  ),
              )}
            </MapContainer>
          </div>
        </CardContent>
      </Card>

      {stationsQuery.isLoading ? (
        <LoadingState rows={4} title="Loading charging stations…" />
      ) : stations.length === 0 ? (
        <EmptyState
          icon={MapPin}
          title="No charging stations loaded"
          description="Create stations via POST /api/v1/charging-stations or seed demo data from /dashboard."
        />
      ) : (
        <Card>
          <CardHeader>
            <CardTitle>Station Directory</CardTitle>
          </CardHeader>
          <CardContent>
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Code</TableHead>
                  <TableHead>Name</TableHead>
                  <TableHead>Connectors</TableHead>
                  <TableHead>Ports</TableHead>
                  <TableHead>Max / Grid kW</TableHead>
                  <TableHead>Tariff</TableHead>
                  <TableHead>Hours (UTC)</TableHead>
                  <TableHead>Status</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {stations.map((st) => (
                  <TableRow key={st.id}>
                    <TableCell className="font-medium">{st.station_code}</TableCell>
                    <TableCell>{st.name}</TableCell>
                    <TableCell>{st.connector_types}</TableCell>
                    <TableCell className="tabular-nums">
                      {st.available_ports}/{st.total_ports}
                    </TableCell>
                    <TableCell className="tabular-nums">
                      {st.max_power_kw} / {st.station_power_capacity_kw} kW
                    </TableCell>
                    <TableCell className="tabular-nums">${st.cost_per_kwh.toFixed(2)}/kWh</TableCell>
                    <TableCell className="tabular-nums">
                      {String(st.opening_hour_utc).padStart(2, "0")}:00–
                      {String(st.closing_hour_utc).padStart(2, "0")}:00
                    </TableCell>
                    <TableCell>
                      <Badge variant={st.status === "operational" ? "success" : "warning"}>
                        {st.status}
                      </Badge>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </CardContent>
        </Card>
      )}
    </div>
  );
}
