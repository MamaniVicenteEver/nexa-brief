"use client";
import { useQuery } from "@tanstack/react-query";
import { useLocale, useTranslations } from "next-intl";
import { useState } from "react";
import { httpClient } from "@/infrastructure/api/http-client";
import { dateInZone, shiftDay } from "../lib/agenda";

type Episode = {
  episode_id: string;
  title: string;
  prepare_at: string | null;
  record_at: string | null;
  publish_at: string | null;
};
type Page = { episodes: Episode[]; total: number };
const FIELD = "rounded-xl border border-nb-line bg-white px-3 py-2 text-sm";
export function AgendaCalendar({
  day,
  onDay,
  query,
  category,
  status,
}: {
  day: string;
  onDay: (day: string) => void;
  query: string;
  category: string;
  status: string;
}) {
  const t = useTranslations("schedule.episodeAgenda");
  const locale = useLocale();
  const [mode, setMode] = useState<"day" | "week" | "month">("month");
  const first = mode === "month" ? `${day.slice(0, 7)}-01` : day;
  const weekday = new Date(`${first}T12:00:00Z`).getUTCDay();
  const start = mode === "day" ? day : shiftDay(first, -((weekday + 6) % 7));
  const count = mode === "day" ? 1 : mode === "week" ? 7 : 42;
  const end = shiftDay(start, count);
  const data = useQuery({
    queryKey: ["scheduleCalendar", start, end, query, category, status],
    queryFn: async ({ signal }) => {
      let offset = 0;
      const all: Episode[] = [];
      while (true) {
        const params = new URLSearchParams({
          from: `${start}T00:00:00-04:00`,
          to: `${end}T00:00:00-04:00`,
          offset: String(offset),
          limit: "50",
        });
        if (query.trim()) params.set("query", query.trim());
        if (category.trim()) params.set("category", category.trim());
        if (status) params.set("status", status);
        const page = await httpClient<Page>(`/api/v1/schedule/agenda?${params}`, { signal });
        all.push(...page.episodes);
        offset += page.episodes.length;
        if (!page.episodes.length || offset >= page.total) break;
      }
      return all;
    },
    refetchInterval: 15000,
    refetchIntervalInBackground: false,
  });
  const dates = Array.from({ length: count }, (_, i) => shiftDay(start, i));
  const move = (delta: number) => {
    if (mode !== "month") {
      onDay(shiftDay(day, delta * (mode === "week" ? 7 : 1)));
      return;
    }
    const [y, m, d] = day.split("-").map(Number);
    const target = new Date(Date.UTC(y, m - 1 + delta, 1));
    const last = new Date(
      Date.UTC(target.getUTCFullYear(), target.getUTCMonth() + 1, 0),
    ).getUTCDate();
    onDay(
      `${target.getUTCFullYear()}-${String(target.getUTCMonth() + 1).padStart(2, "0")}-${String(Math.min(d, last)).padStart(2, "0")}`,
    );
  };
  return (
    <div className="mt-4 rounded-2xl border border-nb-line bg-white p-4">
      <div className="flex flex-wrap items-center gap-2">
        <button type="button" className={FIELD} onClick={() => move(-1)} aria-label={t("previous")}>
          ‹
        </button>
        <strong className="grow">
          {new Intl.DateTimeFormat(locale, {
            month: "long",
            year: "numeric",
            timeZone: "UTC",
          }).format(new Date(`${day}T12:00:00Z`))}
        </strong>
        <button type="button" className={FIELD} onClick={() => move(1)} aria-label={t("next")}>
          ›
        </button>
        {(["day", "week", "month"] as const).map((value) => (
          <button
            key={value}
            type="button"
            className={FIELD}
            aria-pressed={mode === value}
            onClick={() => setMode(value)}
          >
            {t(`calendar.${value}`)}
          </button>
        ))}
      </div>
      {data.isLoading && <p role="status">{t("loading")}</p>}
      {data.isError && <p role="alert">{t("error")}</p>}
      <div className={`mt-3 grid gap-1 ${mode === "day" ? "grid-cols-1" : "grid-cols-7"}`}>
        {dates.map((date) => {
          const matches =
            data.data?.filter((e) =>
              [e.prepare_at, e.record_at, e.publish_at].some(
                (v) => v && dateInZone(v, "America/La_Paz") === date,
              ),
            ) ?? [];
          return (
            <button
              type="button"
              key={date}
              aria-pressed={date === day}
              aria-label={t("calendar.dateCount", { date, count: matches.length })}
              className={`min-h-16 rounded-xl border p-2 text-left text-xs ${date === day ? "border-nb-green-dark bg-nb-green/15" : "border-nb-line"} ${mode === "month" && date.slice(0, 7) !== day.slice(0, 7) ? "opacity-50" : ""}`}
              onClick={() => onDay(date)}
            >
              <b>
                {new Intl.DateTimeFormat(locale, {
                  weekday: mode === "day" ? "long" : "short",
                  day: "numeric",
                  timeZone: "UTC",
                }).format(new Date(`${date}T12:00:00Z`))}
              </b>
              <span className="mt-1 block">
                {matches.length ? t("calendar.count", { count: matches.length }) : " "}
              </span>
            </button>
          );
        })}
      </div>
    </div>
  );
}
