"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { useState } from "react";
import { invalidateAgenda, type TimelineDelivery } from "../api/language-publications";
import { moveSeriesPart, videoSeriesKey } from "../api/video-series-service";
import { boliviaInstant } from "../api/workflow-service";
import { dateInZone } from "./VideoSeriesEditor";

export function DeliveryDetails({ events, focus }: { events: TimelineDelivery[]; focus?: string }) {
  const t = useTranslations("schedule.language");
  const status = useTranslations("schedule.videoSeries");
  const client = useQueryClient();
  const [editing, setEditing] = useState<string>();
  const [at, setAt] = useState("");
  const save = useMutation({
    mutationFn: (event: TimelineDelivery) => moveSeriesPart(event.series_id, event.part ?? 1, boliviaInstant(at)),
    onSuccess: () => {
      setEditing(undefined);
      void invalidateAgenda(client);
      void client.invalidateQueries({ queryKey: videoSeriesKey });
    },
  });
  const grouped = new Map<string, TimelineDelivery[]>();
  for (const event of events) {
    const key = event.locale || t("original");
    grouped.set(key, [...(grouped.get(key) ?? []), event]);
  }
  return <div className="mt-3 grid gap-3">
    {[...grouped].map(([locale, group]) => (
      <section key={locale} className="rounded-lg border border-nb-line p-2">
        <h3 className="text-sm font-semibold">{locale}</h3>
        {group.map((event) => (
          <div key={event.entry_id} data-selected={focus === event.entry_id}
            className="grid gap-1 border-t border-nb-line py-2 text-xs data-[selected=true]:bg-nb-bg-2">
            <strong>{event.part ? t("part", { number: event.part, total: event.total ?? 1 }) : t("full")} · {event.platform} · {event.account_alias}</strong>
            <span>{dateInZone(new Date(event.scheduled_at)).replace("T", " ")} · {status(`status.${event.status}`)}</span>
            {event.url && <a href={event.url} target="_blank" rel="noreferrer" className="underline">{status("open")}</a>}
            {event.status === "queued" && (
              editing === event.entry_id ? <div className="flex flex-wrap items-center gap-1">
                <input type="datetime-local" aria-label={t("date")} value={at} onChange={(e) => setAt(e.target.value)} />
                <button type="button" className="sc-btn" disabled={!at || save.isPending} onClick={() => save.mutate(event)}>{t("schedule")}</button>
              </div> : <button type="button" className="w-fit underline" onClick={() => {
                setEditing(event.entry_id);
                setAt(dateInZone(new Date(event.scheduled_at)));
              }}>{status("edit")}</button>
            )}
          </div>
        ))}
      </section>
    ))}
    {save.error && <p role="alert">{save.error.message}</p>}
  </div>;
}
