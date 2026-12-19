import { httpClient } from "@/lib/http";
import type {
  ChargingScheduleResponse,
  CoordinateJobResponse,
  ReservationRecord,
  StationListResponse,
} from "@/types/charging";

export const chargingApi = {
  listStations: async () => {
    const { data } = await httpClient.get<StationListResponse>("/charging-stations");
    return data;
  },
  schedule: async (target_soc_pct: number, horizon_minutes = 240, slot_minutes = 15) => {
    const { data } = await httpClient.post<ChargingScheduleResponse>("/charging/schedule", {
      target_soc_pct,
      horizon_minutes,
      slot_minutes,
    });
    return data;
  },
  coordinate: async (target_soc_pct = 80, battery_reserve_pct = 15) => {
    const { data } = await httpClient.post<CoordinateJobResponse>("/charging/coordinate", {
      target_soc_pct,
      battery_reserve_pct,
    });
    return data;
  },
  listReservations: async () => {
    const { data } = await httpClient.get<ReservationRecord[]>("/charging/reservations");
    return data;
  },
};
