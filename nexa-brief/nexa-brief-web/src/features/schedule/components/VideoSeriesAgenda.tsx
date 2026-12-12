"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { useState } from "react";
import {
  listVideoSeries, moveSeriesPart, retrySeriesPart, videoSeriesKey, type Delivery, type Series,
} from "../api/video-series-service";
import { QUEUE_QUERY_KEY } from "../hooks/useQueueEntries";
import { dateInZone } from "./VideoSeriesEditor";

const button = "rounded-md border border-nb-line px-2 py-1 text-[12px] disabled:opacity-50";

function DeliveryRow({ series, entry }: { series: Series; entry: Delivery }) {
  const t = useTranslations("schedule.videoSeries");
  const cache = useQueryClient();
  const [editing, setEditing] = useState(false);
  const [at, setAt] = useState("");
  const mutation = useMutation({
    mutationFn: async (action: "move" | "reset" | "retry") => {
      if (action === "retry") await retrySeriesPart(series.id, entry.series_part);
      else await moveSeriesPart(series.id, entry.series_part, action === "reset" ? null : at);
    },
    onSuccess: () => {
      setEditing(false);
      void cache.invalidateQueries({ queryKey: videoSeriesKey });
      void cache.invalidateQueries({ queryKey: QUEUE_QUERY_KEY });
    },
  });
  const previous = series.entries?.find((item) => item.series_part === entry.series_part - 1);
  const waiting = entry.status === "queued" && previous && (
    ["failed", "outcome_unknown", "cancelled", "removed"].includes(previous.status)
    || (entry.series_manual_time && previous.processed_at &&
      Date.parse(previous.processed_at) > Date.parse(entry.scheduled_at))
  );
  return (
    <li className="flex flex-wrap items-center gap-2 border-t border-nb-line py-2 text-[12px]">
      <span>{t("part", { number: entry.series_part, total: series.parts.length })}</span>
      <time dateTime={entry.scheduled_at}>
        {dateInZone(new Date(entry.scheduled_at), entry.series_timezone).replace("T", " ")}
      </time>
      <span>{waiting ? t("waiting") : t(`status.${entry.status}`)}</span>
      {entry.url && <a href={entry.url} className="underline" target="_blank" rel="noreferrer">{t("open")}</a>}
      {entry.status === "queued" && !editing && (
        <button className={button} type="button" onClick={() => {
          setAt(dateInZone(new Date(entry.scheduled_at), entry.series_timezone));
          setEditing(true);
        }}>{t("edit")}</button>
      )}
      {editing && entry.status === "queued" && (
        <>
          <input aria-label={t("edit")} type="datetime-local" className={button} value={at}
            onChange={(e) => setAt(e.target.value)} />
          <button type="button" className={button} disabled={!at || mutation.isPending}
            onClick={() => mutation.mutate("move")}>{t("save")}</button>
          {entry.series_part > 1 && entry.series_manual_time && (
            <button type="button" className={button} disabled={mutation.isPending}
              onClick={() => mutation.mutate("reset")}>{t("resetTime")}</button>
          )}
          <button type="button" className={button} onClick={() => setEditing(false)}>{t("cancel")}</button>
        </>
      )}
      {entry.status === "failed" && (
        <button type="button" className={button} disabled={mutation.isPending}
          onClick={() => mutation.mutate("retry")}>{t("retry")}</button>
      )}
      {mutation.error && <p role="alert">{mutation.error.message}</p>}
      {entry.error && <details className="basis-full"><summary>{t("detail")}</summary><p>{entry.error}</p></details>}
    </li>
  );
}

export function VideoSeriesAgenda() {
  const t = useTranslations("schedule.videoSeries");
  const [open, setOpen] = useState(false);
  const query = useQuery({
    queryKey: [...videoSeriesKey, "agenda"], enabled: open,
    queryFn: ({ signal }) => listVideoSeries(signal),
    refetchInterval: open ? 15_000 : false,
  });

  return (
    <details className="rounded-xl border border-nb-line px-4 py-3"
      onToggle={(event) => setOpen(event.currentTarget.open)}>
      <summary className="cursor-pointer text-sm font-semibold">{t("agenda")}</summary>
      {query.isPending && open && <p role="status" className="mt-2 text-xs">{t("working")}</p>}
      {query.error && <p role="alert" className="mt-2 text-xs">{query.error.message}</p>}
      {query.data?.length === 0 && <p className="mt-2 text-xs">{t("empty")}</p>}
      {query.data?.map((series) => (
        <div key={series.id} className="mt-3">
          <p className="pb-1 text-sm font-semibold">
            {series.title || series.job_id} · {series.short ? "YouTube Shorts" : series.platform} · {series.account_alias}
          </p>
          <ul>{series.entries?.map((entry) => <DeliveryRow key={entry.entry_id} series={series} entry={entry} />)}</ul>
        </div>
      ))}
    </details>
  );
}
