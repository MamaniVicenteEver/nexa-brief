import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useRealtimeEvent } from "@/features/realtime";
import { getScheduleCategoryCounts } from "../api/schedule-service";

export const categoryReadinessKey = ["scheduleCategoryCounts"] as const;

export function useCategoryReadiness() {
  const client = useQueryClient();
  useRealtimeEvent("queue_entry_changed", () => {
    void client.invalidateQueries({ queryKey: categoryReadinessKey });
  });
  useRealtimeEvent("job_stage_changed", () => {
    void client.invalidateQueries({ queryKey: categoryReadinessKey });
  });
  return useQuery({
    queryKey: categoryReadinessKey,
    queryFn: ({ signal }) => getScheduleCategoryCounts(signal),
    staleTime: 15_000,
    refetchInterval: 30_000,
    refetchIntervalInBackground: false,
  });
}
