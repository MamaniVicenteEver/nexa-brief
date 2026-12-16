"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useLocale, useTranslations } from "next-intl";
import { CalendarPlus, ChevronRight, CircleAlert, Film, Search } from "lucide-react";
import { useEffect, useState, type ReactNode } from "react";
import { useRealtimeEvent } from "@/features/realtime";
import { httpClient } from "@/infrastructure/api/http-client";
import { CategoryReadinessRow } from "./CategoryReadinessRow";
import { categoryReadinessKey } from "../hooks/useCategoryReadiness";
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
} from "@/shared/components/ui/sheet";
import { boliviaLocal, type ScheduleWorkflow } from "../api/workflow-service";
import { shiftDay } from "../lib/agenda";
import { ScheduleHeader } from "./ScheduleHeader";
import { ScheduleTimeline, SCHEDULE_ZONE, timelineStages, timelineWindow, type TimelineMode } from "./ScheduleTimeline";
import { PublicationPlanner } from "./PublicationPlanner";
import { RecordingInventory } from "./RecordingInventory";
import { SeriesPlanner } from "./SeriesPlanner";
import { DeliveryDetails } from "./DeliveryDetails";
import type { TimelineDelivery } from "../api/language-publications";
import { WorkflowDetails } from "./WorkflowDetails";
import { WorkflowDialog } from "./WorkflowDialog";

type Stage = {
  state: string;
  scheduled_at: string | null;
  error?: string | null;
};
type Episode = {
  episode_id: string;
  title: string;
  category: string;
  design_id: string;
  status: string;
  demo?: boolean;
  origin: string;
  version: number;
  prepare_at: string | null;
  record_at: string | null;
  publish_at: string | null;
  stages: Record<string, Stage>;
  workflow: ScheduleWorkflow | null;
  publication_events?: TimelineDelivery[];
};
type Page = {
  episodes: Episode[];
  total: number;
  offset: number;
  limit: number;
  status_counts?: Record<string, number>;
};
const BASE = "/api/v1/schedule";
const IDLE_REFRESH_MS = 120_000;
const ACTIVE_STATUSES = new Set(["preparing", "recording", "publishing", "running", "active"]);

function hasActiveEpisodes(page?: Page) {
  return page?.episodes.some((episode) => ACTIVE_STATUSES.has(episode.status)) ?? false;
}
const FIELD = "sc-btn";
const VIDEO_STAGES = [
  ["preparation", "prepare", "prepare_at"], ["recording", "record", "record_at"], ["publication", "publish", "publish_at"],
] as const;
type Tab = "agenda" | "recording" | "publication" | "series" | "guide";
const KPI = [
  ["scheduled", "prepare", "prep"], ["ready_record", "record", "rec"],
  ["ready_publish", "publish", "pub"], ["attention", "review", "att"],
] as const;

export function EpisodeAgenda({ showLegacy, active = true, media }: {
  showLegacy: () => void; active?: boolean; media?: ReactNode;
}) {
  const v = useTranslations("schedule.v3");
  const [tab, setTab] = useState<Tab>("agenda");
  const [timelineMode, setTimelineMode] = useState<TimelineMode>("day");
  const t = useTranslations("schedule.episodeAgenda");
  const workflowTranslations = useTranslations("schedule.workflow");
  const stageLabel = (state?: string) =>
    state && workflowTranslations.has(`states.${state}`) ? workflowTranslations(`states.${state}`) : state ?? "";
  const locale = useLocale();
  const client = useQueryClient();
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState("");
  const [motionFilter, setMotionFilter] = useState<"all" | "projects" | "demos">("all");
  const isMotion = category === "node_motion" || category.startsWith("node_motion/");
  const [status, setStatus] = useState("");
  const [offset, setOffset] = useState(0);
  const [range, setRange] = useState<"today" | "week" | "history" | "all">("today");
  const [day, setDay] = useState(() => boliviaLocal().slice(0, 10));
  const [selected, setSelected] = useState<string | null>(null);
  const [selectedDelivery, setSelectedDelivery] = useState<string>();
  const language = useTranslations("schedule.language");
  function openEpisode(id: string, delivery?: string) {
    setSelectedDelivery(delivery);
    setSelected(id);
  }
  const [newOpen, setNewOpen] = useState(false);
  const [recordOpen, setRecordOpen] = useState(false);
  function applyStatus(next: string) {
    setStatus(next);
    setOffset(0);
    if (next === "ready_record" || next === "ready_publish" || next === "pending_preparation") setRange("all");
  }
  const params = new URLSearchParams({ offset: String(offset), limit: "50" });
  if (query.trim()) params.set("query", query.trim());
  if (category.trim()) params.set("category", category.trim());
  if (status) params.set("status", status);
  if (isMotion && motionFilter !== "all") params.set("demo", String(motionFilter === "demos"));
  if (status === "ready_publish") params.set("actionable", "true");
  if (range !== "all") {
    if (range !== "history") params.set("from", `${day}T00:00:00-04:00`);
    params.set(
      "to",
      `${shiftDay(day, range === "week" ? 7 : range === "today" ? 1 : 0)}T00:00:00-04:00`,
    );
  }
  const agenda = useQuery({
    queryKey: ["scheduleAgenda", query, category, status, offset, range, day, motionFilter],
    enabled: active && tab === "agenda",
    queryFn: ({ signal }) => httpClient<Page>(`${BASE}/agenda?${params}`, { signal }),
    staleTime: 5_000,
    refetchInterval: (q) => hasActiveEpisodes(q.state.data) ? 5_000 : IDLE_REFRESH_MS,
    refetchIntervalInBackground: false,
  });
  const window = timelineWindow(day, timelineMode);
  const timeline = useQuery({
    queryKey: ["scheduleTimeline", window.start, window.end, query, category],
    enabled: active && tab === "agenda",
    queryFn: ({ signal }) => {
      const search = new URLSearchParams({
        from: `${window.start}T00:00:00-04:00`,
        to: `${window.end}T00:00:00-04:00`,
        limit: "100",
      });
      if (query.trim()) search.set("query", query.trim());
      if (category.trim()) search.set("category", category.trim());
      return httpClient<Pick<Page, "episodes" | "total">>(`${BASE}/timeline?${search}`, { signal });
    },
    staleTime: 15_000,
    refetchInterval: hasActiveEpisodes(agenda.data) ? 15_000 : IDLE_REFRESH_MS,
    refetchIntervalInBackground: false,
  });
  const refreshSchedule = () => {
    if (!active || tab !== "agenda") return;
    void client.invalidateQueries({ queryKey: ["scheduleAgenda"] }, { cancelRefetch: false });
    void client.invalidateQueries({ queryKey: ["scheduleTimeline"] }, { cancelRefetch: false });
  };
  useRealtimeEvent("job_stage_changed", refreshSchedule);
  useRealtimeEvent("queue_entry_changed", refreshSchedule);
  const detail = useQuery({
    queryKey: ["scheduleEpisode", selected],
    enabled: active && !!selected,
    queryFn: ({ signal }) =>
      httpClient<Episode>(`${BASE}/episodes/${encodeURIComponent(selected ?? "")}`, { signal }),
  });
  useEffect(() => {
    if (!active || selected || newOpen || recordOpen) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.defaultPrevented || (event.target instanceof HTMLElement && event.target.closest("input,select,textarea,[contenteditable],button,[role=dialog]"))) return;
      const key = event.key.toLowerCase();
      if (key === "k" && (event.ctrlKey || event.metaKey) || key === "/" && !event.ctrlKey && !event.metaKey) {
        event.preventDefault();
        setTab("agenda");
        requestAnimationFrame(() => document.getElementById("schedule-video-search")?.focus());
      } else if (!event.ctrlKey && !event.metaKey && !event.altKey && key === "n") {
        event.preventDefault();
        setNewOpen(true);
      }
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [active, selected, newOpen, recordOpen]);
  const stamp = (value: string | null) =>
    value
      ? new Intl.DateTimeFormat(locale, {
          timeZone: SCHEDULE_ZONE,
          dateStyle: "medium",
          timeStyle: "short",
        }).format(new Date(value))
      : t("noTime");
  return (
    <div data-schedule-workspace hidden={!active}>
      {newOpen && (
        <WorkflowDialog
          initialMode="new"
          onClose={() => {
            setNewOpen(false);
            void client.invalidateQueries({ queryKey: ["scheduleAgenda"] });
            void client.invalidateQueries({ queryKey: ["scheduleTimeline"] });
          }}
        />
      )}
      {recordOpen && <RecordingInventory onClose={() => setRecordOpen(false)} />}
      {selected && detail.data?.workflow && !selectedDelivery && (
        <WorkflowDetails
          workflow={detail.data.workflow}
          version={detail.data.version}
          onClose={() => {
            setSelected(null);
            void client.invalidateQueries({ queryKey: ["scheduleAgenda"] });
            void client.invalidateQueries({ queryKey: ["scheduleTimeline"] });
          }}
        />
      )}
      {selected && detail.data && (!detail.data.workflow || selectedDelivery) && (
        <Sheet open onOpenChange={(open) => !open && setSelected(null)}>
          <SheetContent className="schedule-v3-drawer">
            <SheetHeader>
              <SheetTitle>{detail.data.title}</SheetTitle>
              <SheetDescription>
                {detail.data.category} · {detail.data.origin}
              </SheetDescription>
            </SheetHeader>
            <div className="space-y-3">
              {(["preparation", "recording", "publication"] as const).map((key) => (
                <div key={key} className="sc-drawer-card">
                  <strong>
                    {t(
                      key === "preparation"
                        ? "prepare"
                        : key === "recording"
                          ? "record"
                          : "publish",
                    )}
                  </strong>
                  <p>{stamp(detail.data?.stages?.[key]?.scheduled_at ?? null)}</p>
                  <p>{stageLabel(detail.data?.stages?.[key]?.state)}</p>
                  {detail.data?.stages?.[key]?.error && (
                    <p role="alert">{detail.data.stages[key].error}</p>
                  )}
                </div>
              ))}
            </div>
            {detail.data.publication_events?.length ? <DeliveryDetails events={detail.data.publication_events} focus={selectedDelivery} /> : null}
            {["ready", "ready_record"].includes(detail.data.status) && (
              <button
                type="button"
                className="nb-btn-pill px-4 py-2"
                onClick={() => {
                  setSelected(null);
                  setRecordOpen(true);
                }}
              >
                {t("recordAction")}
              </button>
            )}
          </SheetContent>
        </Sheet>
      )}
      <ScheduleHeader media={media} active={active} actions={
        <>
          <button type="button" className={FIELD} onClick={() => {
            setTab("agenda");
            requestAnimationFrame(() => document.getElementById("schedule-video-search")?.focus());
          }}><Search size={15} />{v("search")} <kbd className="sc-key">Ctrl K</kbd></button>
          <button type="button" className={FIELD} onClick={() => setTab("recording")}><Film size={15} />{t("recordAction")}</button>
          <button type="button" className="sc-btn sc-dark" onClick={() => setNewOpen(true)}><CalendarPlus size={15} />{t("new")} <kbd className="sc-key">N</kbd></button>
        </>
      } />
      <div className="sc-row sc-between sc-tabbar">
        <nav className="sc-tabs" aria-label={v("videoAreas")}>
          {(["agenda", "recording", "publication", "series", "guide"] as const).map((value) => (
            <button type="button" key={value} className="sc-tab" aria-current={tab === value ? "page" : undefined} onClick={() => setTab(value)}>
              {v(`tabs.${value}`)}
            </button>
          ))}
        </nav>
        {tab === "agenda" && <button type="button" className={FIELD} onClick={() => { void agenda.refetch(); void timeline.refetch(); void client.invalidateQueries({ queryKey: categoryReadinessKey }); }}>{t("refresh")}</button>}
      </div>
      {active && tab === "recording" && <RecordingInventory inline onClose={() => setTab("agenda")} />}
      {active && tab === "publication" && <PublicationPlanner inline onClose={() => setTab("agenda")} />}
      {active && tab === "series" && <SeriesPlanner inline onClose={() => setTab("agenda")} />}
      {tab === "guide" && (
        <section className="sc-panel">
          <header className="sc-panel-head"><h3>{v("tabs.guide")}</h3></header>
          <div className="sc-panel-body space-y-4">
            <ol className="grid gap-3 sm:grid-cols-3">
              {VIDEO_STAGES.map(([, key]) => {
                const { icon: Icon, tone } = timelineStages[key];
                return <li key={key}><span className={`sc-state sc-tone-${tone}`}><Icon size={15} />{t(key)}</span><p className="mt-1">{v(`guide.${key}`)}</p></li>;
              })}
            </ol>
            <button type="button" className={FIELD} onClick={showLegacy}>{t("legacy")}</button>
          </div>
        </section>
      )}
      {tab === "agenda" && (
        <>
          <ScheduleTimeline day={day} mode={timelineMode} stages={["prepare", "record", "publish"]}
            onChange={(date, mode) => { setDay(date); setTimelineMode(mode); setRange("today"); setOffset(0); }}
            onItem={openEpisode} truncated={(timeline.data?.total ?? 0) > 100}
            items={(timeline.data?.episodes ?? []).map((episode) => ({
              id: episode.episode_id, title: episode.title,
              events: [
                ...VIDEO_STAGES.flatMap(([, stage, key]) => {
                  const at = episode[key];
                  return at ? [{ stage, at }] : [];
                }),
                ...(episode.publication_events ?? []).map((event) => ({
                  stage: "publish" as const, at: event.scheduled_at, id: event.entry_id,
                  label: [event.locale, event.part ? language("part", { number: event.part, total: event.total ?? 1 }) : language("full"),
                    event.platform, event.account_alias].filter(Boolean).join(" · "),
                })),
              ],
            }))} />
          {timeline.isError && <p role="alert" className="sc-meta my-2">{t("error")}</p>}
          <div className="sc-kpis">
            {KPI.map(([value, stage, tone]) => {
              const Icon = value === "attention" ? CircleAlert : timelineStages[stage].icon;
              return <button className={`sc-kpi sc-tone-${tone}`} type="button" key={value} aria-pressed={status === value}
                onClick={() => applyStatus(status === value ? "" : value)}>
                <span className={`sc-state sc-tone-${tone}`}><Icon size={17} /></span>
                <span><strong>{agenda.data?.status_counts ? agenda.data.status_counts[value] ?? 0 : "–"}</strong><small>{v(`videoStates.${value}`)}</small></span>
              </button>;
            })}
          </div>
          <section className="sc-panel">
            <div className="sc-panel-head sc-row sc-between">
              <div className="sc-row">
                <h3>{v("episodes")}</h3>
                {(["today", "week", "history", "all"] as const).map((value) => (
                  <button type="button" key={value} aria-pressed={range === value} className="sc-chip"
                    onClick={() => { setRange(value); setOffset(0); }}>{t(`ranges.${value}`)}</button>
                ))}
              </div>
              <label className="sc-search"><Search size={16} /><span className="sr-only">{t("search")}</span>
                <input id="schedule-video-search" type="search" className="sc-field" placeholder={t("search")} value={query}
                  onChange={(event) => { setQuery(event.target.value); setOffset(0); }} />
              </label>
            </div>
            <div className="px-4 pt-2">
              <CategoryReadinessRow mode="agenda" category={category} status={status}
                onSelect={(value, readiness) => {
                  setCategory(value);
                  if (readiness) {
                    setQuery("");
                    setMotionFilter("all");
                  }
                  if (value) setRange("all");
                  applyStatus(readiness ?? "");
                }} />
            </div>
            {isMotion && (
              <div className="sc-row px-4 pt-2" role="group" aria-label={v("motionFilter.label")}>
                {(["all", "projects", "demos"] as const).map((value) => (
                  <button key={value} type="button" className="sc-chip" aria-pressed={motionFilter === value}
                    onClick={() => { setMotionFilter(value); setRange("all"); applyStatus(""); }}>
                    {v(`motionFilter.${value}`)}
                  </button>
                ))}
              </div>
            )}
            <div className="sc-row px-4 py-2">
              <input type="date" className="sc-field !h-8 !w-auto" aria-label={t("date")} value={day}
                onChange={(event) => { if (event.target.value) { setDay(event.target.value); setOffset(0); } }} />
              <input className="sc-field !h-8 !w-auto" aria-label={t("category")} placeholder={t("category")} value={category}
                onChange={(event) => { setCategory(event.target.value); setOffset(0); }} />
              <select className="sc-field !h-8 !w-auto" aria-label={t("status")} value={status}
                onChange={(event) => applyStatus(event.target.value)}>
                <option value="">{t("allStatuses")}</option>
                {["scheduled", "ready_record", "ready_publish", "pending_preparation", "awaiting_review", "attention", "done", "cancelled"].map((value) => (
                  <option key={value} value={value}>{v.has(`videoStates.${value}`) ? v(`videoStates.${value}`) : t(`states.${value}`)}</option>
                ))}
              </select>
            </div>
            {agenda.isLoading && <p role="status" className="sc-empty">{t("loading")}</p>}
            {agenda.isError && <p role="alert" className="sc-empty">{t("error")}</p>}
            {agenda.isSuccess && !agenda.data.episodes.length && <p className="sc-empty">{t("empty")}</p>}
            {agenda.data?.episodes.map((episode) => {
              const upcoming = VIDEO_STAGES.find(([, , key]) => episode[key] && Date.parse(episode[key] ?? "") >= Date.now());
              return (
                <button type="button" key={episode.episode_id} onClick={() => openEpisode(episode.episode_id)} className="sc-entry">
                  <span className="sc-orb" aria-hidden="true"><Film size={17} /></span>
                  <span className="min-w-0"><strong className="sc-entry-title">{episode.title}</strong>
                    <span className="sc-meta">{episode.category} · {episode.design_id} · {episode.demo ? v("demo") : episode.origin.toUpperCase()}</span>
                    {episode.status === "awaiting_review" && episode.stages?.preparation?.error && (
                      <span className="sc-meta block">{episode.stages.preparation.error}</span>
                    )}
                  </span>
                  <span className="sc-steps">
                    {VIDEO_STAGES.map(([key, stage, field]) => {
                      const { icon: Icon, tone } = timelineStages[stage];
                      return <span key={key} className={`sc-step sc-tone-${tone}`}
                        data-done={["done", "ready", "completed", "published", "recorded"].includes(episode.stages?.[key]?.state)}
                        title={`${t(stage)} · ${stamp(episode[field])} · ${stageLabel(episode.stages?.[key]?.state)}`}><Icon size={12} /></span>;
                    })}
                  </span>
                  <span className="sc-next"><span className={`sc-state sc-tone-${KPI.find(([status]) => status === episode.status)?.[2] ?? ""}`}>
                    {v.has(`videoStates.${episode.status}`) ? v(`videoStates.${episode.status}`) : t.has(`states.${episode.status}`) ? t(`states.${episode.status}`) : episode.status}
                  </span>{upcoming && <span className="sc-meta ml-2">{stamp(episode[upcoming[2]])}</span>}</span>
                  <ChevronRight size={16} className="sc-meta" />
                </button>
              );
            })}
            {detail.isLoading && <p role="status" className="sc-empty">{t("loading")}</p>}
            {detail.isError && <p role="alert" className="sc-empty">{t("detailError")} <button type="button" className="sc-chip" onClick={() => setSelected(null)}>{t("close")}</button></p>}
            <footer className="sc-panel-foot sc-row sc-between">
              <span>{t("page", { start: agenda.data?.total ? offset + 1 : 0, end: offset + (agenda.data?.episodes.length ?? 0), total: agenda.data?.total ?? 0 })}</span>
              <div className="sc-row">
                <button type="button" className="sc-chip" disabled={!offset} onClick={() => setOffset(Math.max(0, offset - 50))}>{t("previous")}</button>
                <button type="button" className="sc-chip" disabled={offset + 50 >= (agenda.data?.total ?? 0)} onClick={() => setOffset(offset + 50)}>{t("next")}</button>
              </div>
            </footer>
          </section>
        </>
      )}
    </div>
  );
}
