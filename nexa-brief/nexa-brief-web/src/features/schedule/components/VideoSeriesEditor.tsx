"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { useState } from "react";
import {
  getSeries, inspectSeries, prepareSeries, queueVideoSeries, seriesCalendar, seriesMedia, videoSeriesKey,
  type Draft, type Series, type SeriesSchedule, type Visibility,
} from "../api/video-series-service";
import { QUEUE_QUERY_KEY } from "../hooks/useQueueEntries";

const input = "min-w-0 rounded-md border border-nb-line bg-nb-surface px-2 py-1 text-[12px]";
const button = "rounded-md border border-nb-line px-2.5 py-1 text-[12px] font-semibold disabled:opacity-50";
const zone = "America/La_Paz";

export function dateInZone(date = new Date(Date.now() + 60 * 60_000), timeZone = zone) {
  const parts = Object.fromEntries(new Intl.DateTimeFormat("en-CA", {
    timeZone, year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit",
    minute: "2-digit", hourCycle: "h23",
  }).formatToParts(date).map(({ type, value }) => [type, value]));
  return `${parts.year}-${parts.month}-${parts.day}T${parts.hour}:${parts.minute}`;
}

function time(ms: number) {
  const seconds = Math.floor(ms / 1000);
  return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")}`;
}

export function VideoSeriesEditor({ draft, horizontalAvailable }: { draft: Draft; horizontalAvailable: boolean }) {
  const t = useTranslations("schedule.videoSeries");
  const cache = useQueryClient();
  const [mode, setMode] = useState<"target" | "count">("target");
  const [count, setCount] = useState(4);
  const [target, setTarget] = useState(90);
  const [boundaries, setBoundaries] = useState<number[]>();
  const [preview, setPreview] = useState<Series>();
  const [prepared, setPrepared] = useState<Series>();
  const [showPart, setShowPart] = useState<number>();
  const [scheduled, setScheduled] = useState(true);
  const [first, setFirst] = useState(() => dateInZone());
  const [interval, setInterval] = useState(120);
  const [overrides, setOverrides] = useState<Record<number, string>>({});
  const [privacy, setPrivacy] = useState<Visibility | "">("");
  const [full, setFull] = useState(false);
  const [fullAt, setFullAt] = useState(() => dateInZone(new Date(Date.now() + 30 * 60_000)));
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [saved, setSaved] = useState(false);
  const request: Draft = {
    ...draft, count: mode === "count" ? count : undefined,
    target_seconds: target, boundaries_ms: boundaries,
  };
  const schedule: SeriesSchedule = {
    first: scheduled ? first : undefined, timezone: zone,
    interval_minutes: draft.split ? interval : 120, overrides: scheduled ? overrides : {},
  };
  const id = prepared?.id;
  const preparation = useQuery({
    queryKey: [...videoSeriesKey, id], enabled: Boolean(id),
    queryFn: ({ signal }) => getSeries(id!, signal),
    initialData: prepared,
    refetchInterval: (query) => query.state.data?.state === "preparing" ? 2000 : false,
  });
  const series = preparation.data;
  const dates = useQuery({
    queryKey: [...videoSeriesKey, id, "calendar", schedule],
    queryFn: ({ signal }) => seriesCalendar(id!, schedule, signal),
    enabled: Boolean(id && scheduled && first && schedule.interval_minutes > 0 && !saved),
    retry: false,
    placeholderData: (previous) => previous,
  });

  function resetCuts() {
    setPreview(undefined);
    setPrepared(undefined);
    setBoundaries(undefined);
    setOverrides({});
    setError("");
  }

  async function run(action: () => Promise<void>) {
    setBusy(true);
    setError("");
    try {
      await action();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : t("error"));
    } finally {
      setBusy(false);
    }
  }

  function analyze() {
    void run(async () => {
      setPrepared(undefined);
      const result = await inspectSeries(request);
      setPreview(result);
      setOverrides({});
    });
  }

  function prepare() {
    void run(async () => {
      const result = await prepareSeries(request);
      cache.setQueryData([...videoSeriesKey, result.id], result);
      setPrepared(result);
      setShowPart(undefined);
    });
  }

  function submit() {
    if (!series || !privacy) return;
    void run(async () => {
      if (full) {
        const complete = await prepareSeries({ ...draft, split: false, format: "16x9" });
        await queueVideoSeries(complete.id, {
          first: scheduled ? fullAt : undefined, timezone: zone, interval_minutes: 120,
          overrides: {}, privacy,
        });
        void cache.invalidateQueries({ queryKey: videoSeriesKey });
      }
      await queueVideoSeries(series.id, { ...schedule, privacy });
      setSaved(true);
      void cache.invalidateQueries({ queryKey: videoSeriesKey });
      void cache.invalidateQueries({ queryKey: QUEUE_QUERY_KEY });
    });
  }

  if (saved) return <p role="status" className="py-2 text-[12px]">{t("saved")}</p>;

  const cuts = series?.parts ?? preview?.parts;
  return (
    <div className="mt-2 flex flex-col gap-2 rounded-lg border border-nb-line p-3 text-[12px]">
      {draft.split && (
        <div className="flex flex-wrap items-center gap-2">
          <select className={input} aria-label={t("divideBy")} value={mode}
            disabled={busy} onChange={(e) => { setMode(e.target.value as typeof mode); resetCuts(); }}>
            <option value="target">{t("target")}</option>
            <option value="count">{t("count")}</option>
          </select>
          {mode === "target" ? (
            <input className={input} type="number" min={1} max={600} aria-label={t("target")}
              disabled={busy} value={target} onChange={(e) => { setTarget(Number(e.target.value)); resetCuts(); }} />
          ) : (
            <input className={input} type="number" min={2} max={60} aria-label={t("count")}
              disabled={busy} value={count} onChange={(e) => { setCount(Number(e.target.value)); resetCuts(); }} />
          )}
        </div>
      )}
      <div className="flex flex-wrap gap-2">
        <button className={button} type="button" onClick={analyze} disabled={busy}>{t("analyze")}</button>
        {preview && !series && (!preview.issues.length || boundaries) && (
          <button className={button} type="button" onClick={prepare} disabled={busy}>
            {draft.split ? t("prepare") : t("useFull")}
          </button>
        )}
      </div>
      {preview?.issues.length ? <p role="status">{preview.issues.join(" ")}</p> : null}
      {(series ?? preview)?.short && <p>{t("shorts")}</p>}
      {cuts && (
        <ol className="space-y-1">
          {cuts.map((part, index) => (
            <li key={part.number} className="flex flex-wrap items-center gap-2">
              <span>{t("part", { number: part.number, total: cuts.length })}</span>
              <span>{time(part.start_ms)} → {time(part.end_ms)}</span>
              {draft.split && !series && index < cuts.length - 1 && (
                <label className="flex items-center gap-1">
                  {t("cutSecond")}
                  <input className={input} type="number" min={1} max={preview!.duration_ms / 1000 - 1}
                    step={0.1} disabled={busy} value={(boundaries?.[index] ?? part.end_ms) / 1000}
                    onChange={(event) => {
                      const next = boundaries ?? cuts.slice(0, -1).map((cut) => cut.end_ms);
                      setBoundaries(next.map((ms, i) => i === index ? Math.round(Number(event.target.value) * 1000) : ms));
                    }} />
                </label>
              )}
              {series?.state === "ready" && draft.split && (
                <button className={button} type="button" onClick={() => setShowPart(part.number)}>{t("watch")}</button>
              )}
            </li>
          ))}
        </ol>
      )}
      {series?.state === "preparing" && <p role="status">{t("preparing")}</p>}
      {series?.state === "failed" && (
        <button className={button} type="button" onClick={prepare} disabled={busy}>{t("retry")}</button>
      )}
      {series?.state === "ready" && (
        <>
          {showPart && <video key={showPart} className="max-h-48 w-full" controls preload="metadata"
            aria-label={t("watch")} src={seriesMedia(series.id, showPart)} />}
          <label className="flex items-center gap-2">
            {t("visibility")}
            <select className={input} value={privacy} disabled={busy} onChange={(e) => setPrivacy(e.target.value as Visibility)}>
              <option value="">{t("choose")}</option>
              {series.capabilities.privacy.map((value) => <option key={value} value={value}>{t(value)}</option>)}
            </select>
          </label>
          {draft.split && (
            <label><input type="checkbox" checked={scheduled} disabled={busy}
              onChange={(e) => setScheduled(e.target.checked)} /> {t("schedule")}</label>
          )}
          {scheduled && (
            <>
              <label className="flex flex-wrap items-center gap-2">
                {t("first")} ({zone})
                <input className={input} type="datetime-local" value={first} disabled={busy}
                  onChange={(e) => setFirst(e.target.value)} />
              </label>
              {draft.split && (
                <label className="flex items-center gap-2">
                  {t("interval")}
                  <input className={input} type="number" min={1} max={10080} value={interval} disabled={busy}
                    onChange={(e) => setInterval(Number(e.target.value))} />
                </label>
              )}
              {series.parts.slice(1).map(({ number }) => {
                const row = dates.data?.find((part) => part.number === number);
                return (
                  <div key={number} className="flex flex-wrap items-center gap-2">
                    <label className="flex flex-wrap items-center gap-2">
                      {t("part", { number, total: series.parts.length })}
                      <input className={input} type="datetime-local" disabled={busy}
                        value={overrides[number] ?? row?.local.slice(0, 16) ?? ""}
                        onChange={(e) => setOverrides((old) => ({ ...old, [number]: e.target.value }))} />
                    </label>
                    {number in overrides && (
                      <button type="button" className={button} disabled={busy} onClick={() => setOverrides((old) => {
                        const next = { ...old };
                        delete next[number];
                        return next;
                      })}>{t("resetTime")}</button>
                    )}
                  </div>
                );
              })}
            </>
          )}
          {draft.split && draft.platform === "youtube" && horizontalAvailable && (
            <label className="flex flex-wrap items-center gap-2">
              <input type="checkbox" checked={full} disabled={busy} onChange={(e) => setFull(e.target.checked)} />
              {t("alsoFull")}
              {full && scheduled && <input className={input} type="datetime-local" aria-label={t("alsoFull")}
                disabled={busy} value={fullAt} onChange={(e) => setFullAt(e.target.value)} />}
            </label>
          )}
          <button className="nb-btn-pill self-start px-3 py-1.5 disabled:opacity-50" type="button"
            disabled={busy || !privacy || (scheduled && (!dates.data || dates.isError || dates.isFetching || (full && !fullAt)))}
            onClick={submit}>
            {scheduled ? t("save") : t("send")}
          </button>
        </>
      )}
      {busy && <p role="status">{t("working")}</p>}
      {(error || series?.error || preparation.error || dates.error) && (
        <p role="alert" className="text-nb-accent-coral">
          {error || series?.error || preparation.error?.message || dates.error?.message}
        </p>
      )}
    </div>
  );
}
