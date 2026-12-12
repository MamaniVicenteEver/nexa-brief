import { httpClient, resolveApiUrl } from "@/infrastructure/api/http-client";

const base = "/api/v1/schedule/video-series";
export const videoSeriesKey = ["schedule", "video-series"] as const;

export type Visibility = "public" | "private" | "unlisted" | "friends_only";
export type Cut = { number: number; start_ms: number; end_ms: number; duration_ms: number };
export type Delivery = {
  entry_id: string; series_part: number; status: string; scheduled_at: string;
  processed_at?: string | null; series_manual_time: boolean; series_timezone: string; url: string | null; error: string | null;
};
export type Draft = {
  job_id: string; platform: "youtube" | "tiktok"; account_alias: string;
  format: "9x16" | "16x9"; split: boolean; count?: number; target_seconds?: number; boundaries_ms?: number[];
};
export type Series = {
  id: string; job_id: string; platform: Draft["platform"]; account_alias: string; short: boolean;
  split: boolean; state: "preparing" | "ready" | "failed"; error?: string; issues: string[];
  duration_ms: number; parts: Cut[]; entries?: Delivery[];
  capabilities: { max_duration_ms: number | null; privacy: Visibility[]; account_name?: string };
  title?: string;
};
export type SeriesSchedule = {
  first?: string; timezone: string; interval_minutes: number; overrides: Record<number, string>;
};
export type CalendarRow = { number: number; local: string; at: string; manual: boolean };

export function inspectSeries(body: Draft, signal?: AbortSignal) {
  return httpClient<Series>(`${base}/preview`, { method: "POST", body, signal, timeoutMs: 30_000 });
}
export function prepareSeries(body: Draft) {
  return httpClient<Series>(base, { method: "POST", body, timeoutMs: 30_000 });
}
export function getSeries(id: string, signal?: AbortSignal) {
  return httpClient<Series>(`${base}/${id}`, { signal });
}
export function listVideoSeries(signal?: AbortSignal) {
  return httpClient<Series[]>(base, { signal });
}
export function seriesCalendar(id: string, body: SeriesSchedule, signal?: AbortSignal) {
  return httpClient<CalendarRow[]>(`${base}/${id}/calendar/preview`, { method: "POST", body, signal });
}
export function queueVideoSeries(id: string, body: SeriesSchedule & { privacy: Visibility }) {
  return httpClient<Delivery[]>(`${base}/${id}/deliveries`, { method: "POST", body, timeoutMs: 90_000 });
}
export function moveSeriesPart(id: string, part: number, at: string | null) {
  return httpClient<Delivery[]>(`${base}/${id}/parts/${part}`, { method: "PATCH", body: { at } });
}
export function retrySeriesPart(id: string, part: number) {
  return httpClient<Delivery>(`${base}/${id}/parts/${part}/retry`, { method: "POST" });
}
export function seriesMedia(id: string, part: number) {
  return resolveApiUrl(`${base}/${id}/parts/${part}/media`);
}
