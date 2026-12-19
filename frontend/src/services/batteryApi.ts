import { httpClient } from "@/lib/http";
import type {
  BatteryOverviewResponse,
  BatteryPredictRequest,
  BatteryPredictResponse,
  BatteryTrainResponse,
  BatteryTrendsResponse,
} from "@/types/battery";

export const batteryApi = {
  getOverview: async () => {
    const { data } = await httpClient.get<BatteryOverviewResponse>("/battery/overview");
    return data;
  },
  getTrends: async (vehicleId?: string) => {
    const { data } = await httpClient.get<BatteryTrendsResponse>("/battery/trends", {
      params: vehicleId ? { vehicle_id: vehicleId } : undefined,
    });
    return data;
  },
  predict: async (payload: BatteryPredictRequest) => {
    const { data } = await httpClient.post<BatteryPredictResponse>("/battery/predict", payload);
    return data;
  },
  trainModel: async () => {
    const { data } = await httpClient.post<BatteryTrainResponse>("/battery/train");
    return data;
  },
};
