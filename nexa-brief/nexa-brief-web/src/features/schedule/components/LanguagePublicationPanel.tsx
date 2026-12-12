"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { useState } from "react";
import { httpClient } from "@/infrastructure/api/http-client";
import {
  invalidateAgenda, languageUrl, runLanguagePlan,
  type LanguageCandidates, type LanguageDelivery, type LanguagePreview, type LanguageRecording, type MarketAccount,
} from "../api/language-publications";
import { getSeries, seriesMedia, type Visibility } from "../api/video-series-service";
import { boliviaLocal } from "../api/workflow-service";

const input = "rounded-lg border border-nb-line bg-nb-surface px-2 py-1 text-sm";
const button = "nb-btn-pill px-3 py-1.5 text-sm disabled:opacity-50";

function initial(record: LanguageRecording, account: MarketAccount): LanguageDelivery {
  const preferred = account.platform === "facebook" ? "16x9" : "9x16";
  return {
    job_id: record.job_id, target_id: account.target_id, platform: account.platform,
    format: record.formats.includes(preferred) ? preferred : record.formats[0],
    privacy: account.platform === "youtube" ? "private" : "public", split: false,
    first: boliviaLocal(Date.now() + 86400000), timezone: "America/La_Paz",
    interval_minutes: 120, overrides: {},
  };
}

export function LanguagePublicationPanel({ jobId, onClose }: { jobId: string; onClose: () => void }) {
  const t = useTranslations("schedule.language");
  const cache = useQueryClient();
  const [selected, setSelected] = useState<Record<string, LanguageDelivery>>({});
  const [review, setReview] = useState<LanguagePreview[]>();
  const [lastCalendars, setLastCalendars] = useState<Record<string, LanguagePreview["calendar"]>>({});
  const [prepared, setPrepared] = useState<LanguagePreview[]>();
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState("");
  const [saved, setSaved] = useState(false);
  const [watch, setWatch] = useState<string>();
  const list = useQuery({
    queryKey: ["language-publications", jobId],
    queryFn: ({ signal }) => httpClient<LanguageCandidates>(`${languageUrl}/${encodeURIComponent(jobId)}`, { signal }),
  });
  const statuses = useQuery({
    queryKey: ["language-publication-assets", prepared?.map((r) => r.draft.id)],
    enabled: Boolean(prepared), retry: false,
    queryFn: ({ signal }) => Promise.all(prepared!.map((row) => getSeries(row.draft.id, signal))),
    refetchInterval: (query) => query.state.data?.some((row) => row.state === "preparing") ? 2200 : false,
  });
  const deliveries = Object.values(selected);
  const issues = review?.flatMap((row) => row.draft.issues) ?? [];
  function update(key: string, value?: LanguageDelivery) {
    setSelected((existing) => {
      const next = { ...existing };
      if (value) next[key] = value;
      else delete next[key];
      return next;
    });
    setReview(undefined);
    setPrepared(undefined);
    setWatch(undefined);
    setFailure("");
  }
  async function action(mode: "preview" | "prepare" | "save") {
    setBusy(true);
    setFailure("");
    try {
      if (mode === "save" && prepared) {
        await httpClient(languageUrl, {
          method: "POST", timeoutMs: 90_000,
          body: { job_id: jobId, deliveries: deliveries.map((row, index) => ({ ...row, series_id: prepared[index].draft.id })) },
        });
        await Promise.all([invalidateAgenda(cache), cache.invalidateQueries({ queryKey: ["schedule", "video-series"] })]);
        setSaved(true);
      } else {
        const result = await runLanguagePlan(jobId, deliveries, mode === "prepare" ? "/prepare" : "/preview");
        setReview(result);
        setLastCalendars(Object.fromEntries(Object.keys(selected).map((key, index) => [key, result[index].calendar])));
        if (mode === "prepare") setPrepared(result);
      }
    } catch (error) {
      setFailure(error instanceof Error ? error.message : t("error"));
    } finally {
      setBusy(false);
    }
  }
  if (saved) return <p role="status" className="py-2 text-sm">{t("saved")}</p>;
  return (
    <section className="grid gap-3" aria-label={t("plan")}>
      {list.isLoading && <p role="status">{t("loading")}</p>}
      {list.data?.locales.map((locale) => {
        const recording = list.data!.recordings.find((item) => item.locale === locale);
        const label = list.data!.markets.find((market) => market.locale === locale)?.name ?? locale;
        const accounts = (list.data!.assignments[locale] ?? []).map((group) => list.data!.accounts.find(
          (account) => account.platform === group.platform && account.target_id === group.target_id,
        )).filter((account): account is MarketAccount => Boolean(account));
        return (
          <fieldset key={locale} className="grid gap-2 rounded-xl border border-nb-line p-3">
            <legend className="px-1 text-sm font-semibold">{label} · {locale}</legend>
            {!recording && <p className="text-sm">{t("awaitingRecording")}</p>}
            {recording && accounts.length === 0 && <p className="text-sm">{t("noAccounts")}</p>}
            {recording && accounts.map((account) => {
              const key = `${locale}:${account.platform}:${account.target_id}`;
              const value = selected[key];
              const patch = (fields: Partial<LanguageDelivery>) => value && update(key, { ...value, ...fields });
              const index = value ? deliveries.indexOf(value) : -1;
              const row = review?.[index];
              const calendar = row?.calendar ?? lastCalendars[key];
              const canSplit = ["youtube", "tiktok"].includes(account.platform);
              return <div key={key} className="rounded-lg bg-nb-bg-2 px-3 py-2">
                <label className="flex gap-2 text-sm">
                  <input type="checkbox" disabled={busy || account.status !== "ok"} checked={Boolean(value)}
                    onChange={(e) => update(key, e.target.checked ? initial(recording, account) : undefined)} />
                  {account.display_name} · {account.platform}
                </label>
                {value && <div className="mt-2 flex flex-wrap items-end gap-2 text-xs">
                  <label className="grid gap-1">{t("date")}<input type="datetime-local" className={input} disabled={busy}
                    value={value.first} onChange={(e) => patch({ first: e.target.value })} /></label>
                  <label className="grid gap-1">{t("format")}<select className={input} disabled={busy}
                    value={value.format} onChange={(e) => patch({ format: e.target.value as LanguageDelivery["format"] })}>
                    {recording.formats.map((f) => <option key={f} value={f}>{f.replace("x", ":")}</option>)}
                  </select></label>
                  <label className="grid gap-1">{t("privacy")}<select className={input} disabled={busy}
                    value={value.privacy} onChange={(e) => patch({ privacy: e.target.value as Visibility })}>
                    {(account.platform === "youtube" ? ["private", "unlisted", "public"]
                      : account.platform === "tiktok" ? ["public", "private", "friends_only"] : ["public"]).map(
                      (option) => <option key={option} value={option}>{t(option)}</option>)}
                  </select></label>
                  {canSplit && <label className="flex gap-1"><input type="checkbox" disabled={busy} checked={value.split}
                    onChange={(e) => patch({ split: e.target.checked, overrides: {} })} />{t("split")}</label>}
                  {value.split && <><label className="grid gap-1">{t("count")}<input type="number" className={input} min={2} max={60}
                    value={value.count ?? ""} disabled={busy} placeholder={t("auto")} onChange={(e) => patch({
                      count: e.target.value ? Number(e.target.value) : undefined, overrides: {},
                    })} /></label><label className="grid gap-1">{t("interval")}
                    <input type="number" className={input} min={1} max={10080} value={value.interval_minutes} disabled={busy}
                      onChange={(e) => patch({ interval_minutes: Number(e.target.value) })} /></label></>}
                </div>}
                {value && value.split && (calendar || Object.keys(value.overrides).length > 0) && <div className="mt-2 flex flex-wrap gap-2">
                  {(calendar ?? Object.keys(value.overrides).map((n) => ({ number: Number(n), local: value.overrides[Number(n)] }))).slice(calendar ? 1 : 0).map((part) => (
                    <div key={part.number} className="flex flex-wrap items-end gap-1">
                      <label className="grid gap-1 text-xs">{t("part", { number: part.number, total: calendar?.length ?? value.count ?? "" })}
                        <input className={input} type="datetime-local" disabled={busy}
                          value={value.overrides[part.number] ?? part.local.slice(0, 16)}
                          onChange={(e) => patch({ overrides: { ...value.overrides, [part.number]: e.target.value } })} />
                      </label>
                      {part.number in value.overrides && <button type="button" className="text-xs underline" disabled={busy}
                        onClick={() => patch({ overrides: Object.fromEntries(
                          Object.entries(value.overrides).filter(([number]) => Number(number) !== part.number),
                        ) })}>{t("reset")}</button>}
                      {prepared?.[index] && statuses.data?.[index]?.state === "ready" && (
                        <button type="button" className="text-xs underline" onClick={() => setWatch(
                          seriesMedia(prepared[index].draft.id, part.number),
                        )}>{t("watch")}</button>
                      )}
                    </div>
                  ))}
                </div>}
              </div>;
            })}
          </fieldset>
        );
      })}
      {watch && <video controls preload="metadata" className="max-h-48" src={watch} />}
      {(failure || list.error || statuses.error || statuses.data?.some((row) => row.state === "failed") || issues.length > 0) && (
        <p role="alert" className="text-sm text-nb-accent-coral">
          {failure || list.error?.message || statuses.error?.message || statuses.data?.find((row) => row.state === "failed")?.error || issues.join(" ")}
        </p>
      )}
      <div className="flex flex-wrap gap-2">
        <button type="button" className={input} disabled={busy} onClick={onClose}>{t("back")}</button>
        <button type="button" className={button} disabled={busy || !deliveries.length} onClick={() => void action("preview")}>{t("preview")}</button>
        <button type="button" className={button} disabled={busy || !review || !!issues.length} onClick={() => void action("prepare")}>{t("prepare")}</button>
        <button type="button" className={button} disabled={busy || !prepared || !statuses.data?.every((row) => row.state === "ready")}
          onClick={() => void action("save")}>{t("schedule")}</button>
      </div>
      {(busy || statuses.data?.some((row) => row.state === "preparing")) && <p role="status">{t("loading")}</p>}
    </section>
  );
}
