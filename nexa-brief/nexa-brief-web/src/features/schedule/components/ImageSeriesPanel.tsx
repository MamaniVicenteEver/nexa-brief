"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import { useState } from "react";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/shared/components/ui/dialog";
import {
  getImageScheduleCategories, getImageSeries, getImageSeriesAccounts, saveImageSeries, setImageSeriesEnabled,
  type ImageSeries, type ImageSeriesInput,
} from "../api/image-agenda-service";
import { boliviaLocal } from "../api/workflow-service";

const DAYS = [0, 1, 2, 3, 4, 5, 6];
const categoryKey = ["scheduleImageCategories"];
const seriesKey = ["scheduleImageSeries"];

function dayName(locale: string, day: number) {
  return new Intl.DateTimeFormat(locale, { timeZone: "UTC", weekday: "short" })
    .format(new Date(Date.UTC(2024, 0, day + 1)));
}

export function ImageSeriesPanel() {
  const t = useTranslations("schedule.v3.imageSeries");
  const locale = useLocale();
  const client = useQueryClient();
  const [editing, setEditing] = useState<ImageSeries | "new" | null>(null);
  const categories = useQuery({ queryKey: categoryKey, queryFn: ({ signal }) => getImageScheduleCategories(signal) });
  const series = useQuery({ queryKey: seriesKey, queryFn: ({ signal }) => getImageSeries(signal) });
  const toggle = useMutation({
    mutationFn: (item: ImageSeries) => setImageSeriesEnabled(item.slot_id, !item.enabled),
    onSuccess: () => client.invalidateQueries({ queryKey: seriesKey }),
  });
  return (
    <section className="sc-panel">
      <header className="sc-panel-head sc-row sc-between">
        <div><h3>{t("title")}</h3><p className="sc-meta">{t("description")}</p></div>
        <button type="button" className="sc-btn sc-dark" onClick={() => setEditing("new")}><Plus size={15} />{t("new")}</button>
      </header>
      {series.isPending && <p className="sc-empty" role="status">{t("loading")}</p>}
      {(series.isError || toggle.isError) && <p className="sc-empty" role="alert">{series.error?.message ?? toggle.error?.message}</p>}
      {series.isSuccess && !series.data.length && <p className="sc-empty">{t("empty")}</p>}
      {series.data?.map((item) => (
        <article key={item.slot_id} className="sc-panel-body sc-row sc-between border-b border-nb-line last:border-0">
          <div>
            <strong>{item.name || categories.data?.categories.find(({ id }) => id === item.category_id)?.name || item.category_id}</strong>
            <p className="sc-meta">{item.platform} · {item.account_alias} · {t(item.content_kind)}</p>
            <p className="sc-meta">{item.days.map((day) => dayName(locale, day)).join(" · ")} · {item.times.join(", ")} · {item.timezone}</p>
          </div>
          <div className="sc-row">
            <span className={`sc-state ${item.enabled ? "sc-tone-pub" : ""}`}>{t(item.enabled ? "active" : "paused")}</span>
            <button type="button" className="sc-chip" onClick={() => setEditing(item)}>{t("edit")}</button>
            <button type="button" className="sc-chip" disabled={toggle.isPending} onClick={() => toggle.mutate(item)}>
              {t(item.enabled ? "pause" : "resume")}
            </button>
          </div>
        </article>
      ))}
      {editing && <ImageSeriesDialog key={editing === "new" ? editing : editing.slot_id}
        item={editing === "new" ? undefined : editing} onClose={() => setEditing(null)} />}
    </section>
  );
}

function ImageSeriesDialog({ item, onClose }: { item?: ImageSeries; onClose: () => void }) {
  const t = useTranslations("schedule.v3.imageSeries");
  const locale = useLocale();
  const client = useQueryClient();
  const [name, setName] = useState(item?.name ?? "");
  const [category, setCategory] = useState(item?.category_id ?? "");
  const [account, setAccount] = useState(item ? `${item.platform}:${item.account_alias}` : "");
  const [kind, setKind] = useState<ImageSeriesInput["content_kind"]>(item?.content_kind ?? "image");
  const [days, setDays] = useState<number[]>(item?.days ?? []);
  const [times, setTimes] = useState<string[]>(item?.times.length ? item.times : ["07:00"]);
  const [start, setStart] = useState(item?.starts_on ?? boliviaLocal().slice(0, 10));
  const [end, setEnd] = useState(item?.ends_on ?? "");
  const categories = useQuery({ queryKey: categoryKey, queryFn: ({ signal }) => getImageScheduleCategories(signal) });
  const accounts = useQuery({
    queryKey: ["scheduleImageSeriesAccounts", category], enabled: Boolean(category),
    queryFn: ({ signal }) => getImageSeriesAccounts(category, signal),
  });
  const accountOptions = accounts.data?.accounts ?? [];
  const selected = accountOptions.find(({ alias, platform }) => `${platform}:${alias}` === account);
  const save = useMutation({
    mutationFn: () => {
      if (!selected) throw new Error(t("chooseAccount"));
      return saveImageSeries({
        name: name.trim(), category_id: category, platform: selected.platform, account_alias: selected.alias,
        content_kind: kind, days, times, enabled: item?.enabled ?? true, starts_on: start || null, ends_on: end || null,
      }, item?.slot_id);
    },
    onSuccess: async () => { await client.invalidateQueries({ queryKey: seriesKey }); onClose(); },
  });
  const valid = name.trim() && selected && (selected.can_publish || item?.enabled === false) && days.length > 0 &&
    times.every(Boolean) && (!start || !end || end >= start);
  return (
    <Dialog open onOpenChange={(open) => !open && !save.isPending && onClose()}>
      <DialogContent className="schedule-v3-modal max-h-[92dvh] overflow-auto">
        <DialogHeader>
          <DialogTitle>{t(item ? "edit" : "new")}</DialogTitle>
          <DialogDescription>{t("description")}</DialogDescription>
        </DialogHeader>
        <form className="grid gap-3" onSubmit={(event) => { event.preventDefault(); if (valid && !save.isPending) save.mutate(); }}>
          <label className="grid gap-1">{t("name")}<input className="sc-field" required maxLength={100} value={name} onChange={(event) => setName(event.target.value)} /></label>
          <div className="grid gap-3 sm:grid-cols-2">
            <label className="grid gap-1">{t("category")}<select className="sc-field" required value={category} onChange={(event) => { setCategory(event.target.value); setAccount(""); }}>
              <option value="">{t("chooseCategory")}</option>
              {categories.data?.categories.map(({ id, name: label }) => <option key={id} value={id}>{label}</option>)}
            </select></label>
            <label className="grid gap-1">{t("account")}<select className="sc-field" required value={account} onChange={(event) => setAccount(event.target.value)}>
              <option value="">{t("chooseAccount")}</option>
              {accountOptions.map(({ platform, alias, name: label, can_publish }) => <option key={`${platform}:${alias}`} value={`${platform}:${alias}`} disabled={!can_publish}>
                {platform} · {label || alias}
              </option>)}
            </select></label>
          </div>
          <label className="grid gap-1">{t("kind")}<select className="sc-field" value={kind} onChange={(event) => setKind(event.target.value as ImageSeriesInput["content_kind"])}>
            <option value="image">{t("image")}</option><option value="carousel">{t("carousel")}</option>
          </select></label>
          <fieldset>
            <legend className="mb-1">{t("days")}</legend>
            <div className="sc-row">
              {DAYS.map((day) => <button type="button" className="sc-chip" key={day} aria-pressed={days.includes(day)} onClick={() => setDays((values) =>
                values.includes(day) ? values.filter((value) => value !== day) : [...values, day])}>{dayName(locale, day)}</button>)}
              <button type="button" className="sc-chip" onClick={() => setDays(DAYS)}>{t("everyDay")}</button>
            </div>
          </fieldset>
          <fieldset>
            <legend className="mb-1">{t("time")}</legend>
            <div className="sc-row">
              {times.map((value, index) => <div className="sc-row" key={index}>
                <input className="sc-field !w-auto" required aria-label={t("timeIndex", { number: index + 1 })} type="time" value={value} onChange={(event) =>
                  setTimes((values) => values.map((previous, entry) => entry === index ? event.target.value : previous))} />
                {times.length > 1 && <button className="sc-chip" type="button" onClick={() => setTimes((values) => values.filter((_, entry) => entry !== index))}>{t("removeTime")}</button>}
              </div>)}
              {times.length < 4 && <button className="sc-chip" type="button" onClick={() => setTimes((values) => [...values, ""])}>{t("addTime")}</button>}
            </div>
          </fieldset>
          <div className="grid gap-3 sm:grid-cols-2">
            <label className="grid gap-1">{t("start")}<input className="sc-field" type="date" value={start} onChange={(event) => setStart(event.target.value)} /></label>
            <label className="grid gap-1">{t("end")}<input className="sc-field" type="date" min={start} value={end} onChange={(event) => setEnd(event.target.value)} /></label>
          </div>
          {(categories.error || accounts.error || save.error) && <p role="alert" className="text-red-700">{save.error?.message ?? accounts.error?.message ?? categories.error?.message}</p>}
          <button type="submit" className="sc-btn sc-dark justify-self-end" disabled={!valid || save.isPending}>{t("save")}</button>
        </form>
      </DialogContent>
    </Dialog>
  );
}
