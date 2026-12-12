import { httpClient } from "@/infrastructure/api/http-client";
import type { CalendarRow, Series, SeriesSchedule, Visibility } from "./video-series-service";

export type Destination = { platform: string; target_id: string };
export type MarketAccount = Destination & { account_alias: string; display_name: string; status: string };
export type Destinations = {
  category: string; markets: { locale: string; name: string }[];
  assignments: Record<string, Destination[]>; accounts: MarketAccount[];
};
export type LanguageRecording = { job_id: string; locale: string; formats: ("9x16" | "16x9")[]; title: string };
export type LanguageCandidates = Destinations & { locales: string[]; recordings: LanguageRecording[] };
export type LanguageDelivery = SeriesSchedule & Destination & {
  job_id: string; format: "9x16" | "16x9"; split: boolean; count?: number;
  first: string; privacy: Visibility; series_id?: string;
};
export type LanguagePreview = { locale: string; draft: Series; calendar: CalendarRow[] };
export type TimelineDelivery = {
  entry_id: string; series_id: string; scheduled_at: string; locale: string | null;
  platform: string; account_alias: string; part: number | null; total: number | null;
  status: string; url: string | null;
};

const base = "/api/v1/schedule";
export const destinationKey = ["language-destinations"] as const;
export const destinationUrl = (category: string) => `${base}/language-destinations/${encodeURIComponent(category)}`;
export const languageUrl = `${base}/language-publications`;
export function runLanguagePlan(job_id: string, deliveries: LanguageDelivery[], action: "/preview" | "/prepare") {
  return httpClient<LanguagePreview[]>(`${languageUrl}${action}`,
    { method: "POST", body: { job_id, deliveries }, timeoutMs: 90_000 });
}
export function invalidateAgenda(client: { invalidateQueries: (filters: { queryKey: readonly string[] }) => Promise<unknown> }) {
  return Promise.all(["scheduleAgenda", "scheduleTimeline", "scheduleEpisode"].map(
    (key) => client.invalidateQueries({ queryKey: [key] }),
  ));
}
