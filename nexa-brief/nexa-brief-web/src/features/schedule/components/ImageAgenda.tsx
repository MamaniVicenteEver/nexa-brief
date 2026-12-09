"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CalendarPlus, ChevronRight, Image as ImageIcon, Layers, Search } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import { useEffect, useState, type ReactNode } from "react";
import { imagePostAssetUrl } from "@/features/image-posts/api/image-posts-api";
import { getImageAgenda, startImageRenderBatch, type ImageAgendaItem, type ImageAgendaState, type ImageRenderItem } from "../api/image-agenda-service";
import { boliviaLocal } from "../api/workflow-service";
import { ImageAgendaDetails } from "./ImageAgendaDetails";
import { ImageRequestDialog } from "./ImageRequestDialog";
import { ImageSeriesPanel } from "./ImageSeriesPanel";
import { ScheduleHeader } from "./ScheduleHeader";
import { ScheduleTimeline, SCHEDULE_ZONE, timelineStages, timelineWindow, type TimelineItem, type TimelineMode } from "./ScheduleTimeline";

const PAGE = 24;
const STATES = {
  preparing: "prep", ready_render: "rec", rendering: "rec", review: "rev", ready: "pub", scheduled: "pub",
  published: "pub", publishing: "pub", attention: "att", cancelled: "",
} satisfies Record<ImageAgendaState, string>;
const KPI = [
  ["preparing", "prepare"], ["review", "review"], ["scheduled", "publish"], ["attention", "review"],
] as const;
const TABS = ["agenda", "preparation", "render", "publication", "series", "guide"] as const;
type Tab = (typeof TABS)[number];

function imageTimeline(row: ImageAgendaItem): TimelineItem {
  return {
    id: row.id, title: row.title,
    events: [
      { stage: "prepare", at: row.created_at },
      ...(row.state === "rendering" ? [{ stage: "render" as const, at: row.updated_at }] : []),
      ...(row.state === "review" ? [{ stage: "review" as const, at: row.updated_at }] : []),
      ...[...new Set(row.deliveries.filter((delivery) => delivery.status !== "cancelled")
        .map((delivery) => delivery.published_at ?? delivery.scheduled_at)
        .filter((at): at is string => !!at))]
        .map((at) => ({ stage: "publish" as const, at })),
    ],
  };
}

export function ImageAgenda({ active, media }: { active: boolean; media: ReactNode }) {
  const t = useTranslations("schedule.v3");
  const locale = useLocale();
  const client = useQueryClient();
  const [tab, setTab] = useState<Tab>("agenda");
  const [mode, setMode] = useState<TimelineMode>("day");
  const [day, setDay] = useState(() => boliviaLocal().slice(0, 10));
  const [state, setState] = useState<ImageAgendaState | "">("");
  const [query, setQuery] = useState("");
  const [offset, setOffset] = useState(0);
  const [selected, setSelected] = useState<ImageAgendaItem | null>(null);
  const [newOpen, setNewOpen] = useState(false);
  const [batch, setBatch] = useState<ImageRenderItem[]>([]);
  const listVisible = tab !== "series" && tab !== "guide";
  const render = useMutation({
    mutationFn: startImageRenderBatch,
    onSuccess: async ({ items }) => {
      const handled = new Set(items.filter((item) => item.state !== "rejected").map(({ id }) => id));
      setBatch((current) => current.filter((item) => !handled.has(item.id)));
      await client.invalidateQueries({ queryKey: ["scheduleImageAgenda"] });
    },
  });
  const { start, end } = timelineWindow(day, mode);
  const dateParams: Record<string, string> = tab === "agenda" ? { from: `${start}T00:00:00-04:00`, to: `${end}T00:00:00-04:00` } : {};
  const list = useQuery({
    queryKey: ["scheduleImageAgenda", tab, day, mode, state, query, offset],
    enabled: active && listVisible,
    queryFn: ({ signal }) => {
      const params = new URLSearchParams({ ...dateParams, limit: String(PAGE), offset: String(offset), query });
      if (state) params.set("state", state);
      return getImageAgenda(params, signal);
    },
    refetchInterval: (result) => result.state.data?.counts.preparing || result.state.data?.counts.rendering || result.state.data?.counts.publishing ? 5000 : 15000,
    refetchIntervalInBackground: false,
  });
  const timeline = useQuery({
    queryKey: ["scheduleImageAgenda", "timeline", start, end, query],
    enabled: active && tab === "agenda",
    queryFn: ({ signal }) => getImageAgenda(new URLSearchParams({ ...dateParams, limit: "100", query }), signal),
    refetchInterval: 15000,
    refetchIntervalInBackground: false,
  });
  const date = new Intl.DateTimeFormat(locale, { timeZone: SCHEDULE_ZONE, dateStyle: "short", timeStyle: "short" });
  const selectState = (value: ImageAgendaState | "") => {
    setState(value);
    setOffset(0);
  };
  function go(next: Tab) {
    setTab(next);
    selectState(next === "preparation" ? "preparing" : next === "render" ? "ready_render" : next === "publication" ? "ready" : "");
  }
  function focusSearch() {
    setTab("agenda");
    selectState("");
    requestAnimationFrame(() => document.getElementById("schedule-image-search")?.focus());
  }
  useEffect(() => {
    if (!active || selected || newOpen) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.defaultPrevented || (event.target instanceof HTMLElement && event.target.closest("[role=dialog]"))) return;
      const key = event.key.toLowerCase();
      if (key === "k" && (event.ctrlKey || event.metaKey)) {
        event.preventDefault();
        setTab("agenda");
        setState("");
        setOffset(0);
        requestAnimationFrame(() => document.getElementById("schedule-image-search")?.focus());
      } else if (key === "n" && !event.ctrlKey && !event.metaKey && !event.altKey &&
        !(event.target instanceof HTMLElement && event.target.closest("input,select,textarea,[contenteditable],button"))) {
        event.preventDefault();
        setNewOpen(true);
      }
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [active, selected, newOpen]);
  return (
    <div hidden={!active}>
      <ScheduleHeader active={active} images media={media} actions={
        <>
          <button type="button" className="sc-btn" onClick={focusSearch}><Search size={15} />{t("search")} <kbd className="sc-key">Ctrl K</kbd></button>
          <button type="button" className="sc-btn" onClick={() => go("render")}><Layers size={15} />{t("renderTogether")}</button>
          <button type="button" className="sc-btn sc-dark" onClick={() => setNewOpen(true)}><CalendarPlus size={15} />{t("imageRequest.title")} <kbd className="sc-key">N</kbd></button>
        </>
      } />
      {active && newOpen && <ImageRequestDialog onClose={() => setNewOpen(false)} onCreated={() => {
        setNewOpen(false);
        go("render");
        void client.invalidateQueries({ queryKey: ["scheduleImageAgenda"] });
      }} />}

      <div className="sc-row sc-between sc-tabbar">
        <nav className="sc-tabs" aria-label={t("imageAreas")}>
          {TABS.map((value) => <button type="button" className="sc-tab" aria-current={tab === value ? "page" : undefined} key={value}
            onClick={() => go(value)}>{t(`tabs.${value}`)}</button>)}
        </nav>
        {listVisible && <button type="button" className="sc-btn" onClick={() => {
          void list.refetch();
          if (tab === "agenda") void timeline.refetch();
        }}>{t("refresh")}</button>}
      </div>
      {active && tab === "series" && <ImageSeriesPanel />}
      {tab === "guide" && <section className="sc-panel">
        <header className="sc-panel-head"><h3>{t("tabs.guide")}</h3></header>
        <ol className="sc-panel-body grid gap-3 sm:grid-cols-3">
          {(["prepare", "render", "publish"] as const).map((stage) => {
            const { icon: Icon, tone } = timelineStages[stage];
            return <li key={stage}><span className={`sc-state sc-tone-${tone}`}><Icon size={15} />{t(`stages.${stage}`)}</span>
              <p className="mt-1">{t(`imageGuide.${stage}`)}</p></li>;
          })}
        </ol>
      </section>}
      {tab === "agenda" && (
        <>
          <ScheduleTimeline day={day} mode={mode} onChange={(value, nextMode) => {
            setDay(value); setMode(nextMode); setOffset(0);
          }} items={(timeline.data?.items ?? []).map(imageTimeline)}
          stages={["prepare", "render", "review", "publish"]} truncated={(timeline.data?.total ?? 0) > 100}
          onItem={(id) => setSelected(timeline.data?.items.find((item) => item.id === id) ?? null)} />
          {timeline.isError && <p role="alert" className="sc-meta my-2">{t("imageTimelineError")}</p>}
          <div className="sc-kpis">
            {KPI.map(([value, stage]) => {
              const Icon = timelineStages[stage].icon;
              const tone = STATES[value];
              return <button type="button" className={`sc-kpi sc-tone-${tone}`} key={value} aria-pressed={state === value} onClick={() => selectState(state === value ? "" : value)}>
                <span className={`sc-state sc-tone-${tone}`}><Icon size={17} /></span>
                <span><strong>{list.data ? list.data.counts[value] ?? 0 : "–"}</strong><small>{t(`states.${value}`)}</small></span>
              </button>;
            })}
          </div>
        </>
      )}
      {listVisible && <section className="sc-panel" aria-label={t("images")}>
        <div className="sc-panel-head sc-row sc-between">
          <div className="sc-row">
            <h3>{t(tab === "render" ? "renderInventory" : "images")}</h3>
            <select className="sc-field !h-8 !w-auto" aria-label={t("status")} value={state}
              onChange={(event) => selectState(event.target.value as ImageAgendaState | "")}>
              <option value="">{t("allStatuses")}</option>
              {(Object.keys(STATES) as ImageAgendaState[]).map((value) => <option key={value} value={value}>{t(`states.${value}`)}</option>)}
            </select>
            {tab === "agenda" && <input type="date" className="sc-field !h-8 !w-auto" aria-label={t("day")}
              value={day} onChange={(event) => { if (event.target.value) { setDay(event.target.value); setOffset(0); } }} />}
          </div>
          <label className="sc-search">
            <Search size={16} />
            <span className="sr-only">{t("searchImages")}</span>
            <input id="schedule-image-search" type="search" className="sc-field" maxLength={200} value={query} placeholder={t("searchImages")}
              onChange={(event) => { setQuery(event.target.value); setOffset(0); }} />
          </label>
        </div>
        {tab === "render" && (
          <div className="sc-panel-foot sc-row sc-between">
            <span>{t("renderSelection", { count: batch.length })}</span>
            <div className="sc-row">
              <button className="sc-chip" type="button" disabled={!batch.length || render.isPending} onClick={() => { setBatch([]); render.reset(); }}>{t("clearRenderSelection")}</button>
              <button className="sc-btn sc-dark" type="button" disabled={!batch.length || render.isPending} onClick={() => render.mutate(batch)}>{t("startRender")}</button>
            </div>
            {render.error && <p role="alert" className="w-full text-red-700">{render.error.message}</p>}
            {render.data && <p role="status" className="w-full">{t("renderResult", {
              accepted: render.data.items.filter((item) => item.state !== "rejected").length,
              rejected: render.data.items.filter((item) => item.state === "rejected").length,
            })}</p>}
          </div>
        )}
        {list.isPending && <p className="sc-empty" role="status">{t("loading")}</p>}
        {list.isError && <p className="sc-empty" role="alert">{list.error.message}</p>}
        {list.isSuccess && !list.data.items.length && <p className="sc-empty">{t("emptyImages")}</p>}
        {list.data?.items.map((row) => {
          const next = row.deliveries.filter((delivery) => delivery.status === "queued" && delivery.scheduled_at)
            .sort((left, right) => Date.parse(left.scheduled_at ?? "") - Date.parse(right.scheduled_at ?? ""))[0];
          const picked = batch.some((item) => item.id === row.id);
          return <div className={tab === "render" ? "sc-render-row" : undefined} key={row.id}>
            {tab === "render" && <input type="checkbox" aria-label={t("selectForRender", { title: row.title })}
              checked={picked} disabled={render.isPending || (!picked && (batch.length >= 8 || row.state !== "ready_render"))}
              onChange={() => {
                render.reset();
                setBatch((items) => picked ? items.filter((item) => item.id !== row.id) :
                  [...items, { id: row.id, publication_id: row.publication_id, revision: row.revision }]);
              }} />}
            <button type="button" className="sc-entry" onClick={() => setSelected(row)}>
            <span className="sc-orb" aria-hidden="true">{row.cover_asset_id && row.publication_id ? (
              // eslint-disable-next-line @next/next/no-img-element
              <img loading="lazy" alt="" src={imagePostAssetUrl(row.publication_id, row.cover_asset_id)} />
            ) : <ImageIcon size={17} />}</span>
            <span className="min-w-0"><span className="sc-entry-title">{row.title}</span>
              <span className="sc-meta">{row.category_id} · {t(row.kind)} · {row.origin.toUpperCase()}</span></span>
            <span className="sc-steps">
              {(["prepare", "review", "publish"] as const).map((stage) => {
                const { icon: Icon, tone } = timelineStages[stage];
                return <span key={stage} className={`sc-step sc-tone-${tone}`} title={t(`stages.${stage}`)}><Icon size={12} /></span>;
              })}
            </span>
            <span className="sc-next"><span className={`sc-state sc-tone-${STATES[row.state]}`}>{t(`states.${row.state}`)}</span>
              {next?.scheduled_at && <span className="sc-meta ml-2">{date.format(new Date(next.scheduled_at))} · {next.platform}</span>}</span>
            <ChevronRight size={16} className="sc-meta" />
            </button>
          </div>;
        })}
        <footer className="sc-panel-foot sc-row sc-between">
          <span>{t("imageTotal", { count: list.data?.total ?? 0 })}</span>
          <div className="sc-row">
            <button type="button" className="sc-chip" disabled={!offset} onClick={() => setOffset(Math.max(0, offset - PAGE))}>{t("previous")}</button>
            <button type="button" className="sc-chip" disabled={offset + PAGE >= (list.data?.total ?? 0)} onClick={() => setOffset(offset + PAGE)}>{t("next")}</button>
          </div>
        </footer>
      </section>}
      {active && selected && <ImageAgendaDetails key={selected.id} item={selected} onClose={() => setSelected(null)} />}
    </div>
  );
}
