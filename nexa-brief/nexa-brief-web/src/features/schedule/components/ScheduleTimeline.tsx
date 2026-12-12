"use client";

import { ChevronLeft, ChevronRight, Film, Layers, ScanEye, Sparkles, Upload } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import { dateInZone, shiftDay } from "../lib/agenda";

export const SCHEDULE_ZONE = "America/La_Paz";
export type TimelineMode = "day" | "week" | "month";
export type TimelineStage = "prepare" | "record" | "render" | "review" | "publish";
export type TimelineItem = {
  id: string;
  title: string;
  events: { stage: TimelineStage; at: string; id?: string; label?: string }[];
};
export const timelineStages = {
  prepare: { icon: Sparkles, tone: "prep" },
  record: { icon: Film, tone: "rec" },
  render: { icon: Layers, tone: "rec" },
  review: { icon: ScanEye, tone: "rev" },
  publish: { icon: Upload, tone: "pub" },
};

export function timelineWindow(day: string, mode: TimelineMode) {
  const first = mode === "month" ? `${day.slice(0, 7)}-01` : day;
  const weekday = new Date(`${first}T12:00:00Z`).getUTCDay();
  const start = mode === "day" ? day : shiftDay(first, -((weekday + 6) % 7));
  const days = mode === "day" ? 1 : mode === "week" ? 7 : 42;
  return { start, end: shiftDay(start, days), days };
}

export function ScheduleTimeline({ day, mode, onChange, items, stages, onItem, truncated }: {
  day: string;
  mode: TimelineMode;
  onChange: (day: string, mode: TimelineMode) => void;
  items: TimelineItem[];
  stages: TimelineStage[];
  onItem: (id: string, deliveryId?: string) => void;
  truncated: boolean;
}) {
  const t = useTranslations("schedule.v3");
  const locale = useLocale();
  const format = (date: string, options: Intl.DateTimeFormatOptions) =>
    new Intl.DateTimeFormat(locale, { ...options, timeZone: "UTC" }).format(new Date(`${date}T12:00:00Z`));
  const { start, days } = timelineWindow(day, mode);
  const dateOf = (at: string) => dateInZone(at, SCHEDULE_ZONE);
  const dayItems = items.map((item) => ({ ...item, events: item.events.filter(({ at }) => dateOf(at) === day) }))
    .filter((item) => item.events.length);
  function move(delta: number) {
    if (mode === "month") {
      const [year, month] = day.split("-").map(Number);
      onChange(new Date(Date.UTC(year, month - 1 + delta, 1)).toISOString().slice(0, 10), mode);
    } else {
      onChange(shiftDay(day, delta * days), mode);
    }
  }
  return (
    <section className="sc-timeline" aria-label={t("timeline")}>
      <div className="sc-row sc-between">
        <h2>{t("timeline")} <span className="sc-editorial">{format(day, mode === "month" ? { month: "long", year: "numeric" } : { day: "numeric", month: "long" })}</span></h2>
        <div className="sc-row sc-meta">
          {stages.map((stage) => <span key={stage}><i className={`sc-guide-dot sc-tone-${timelineStages[stage].tone}`} />{t(`stages.${stage}`)}</span>)}
        </div>
        <div className="sc-row">
          <div className="sc-time-nav">
            {(["day", "week", "month"] as const).map((value) => (
              <button key={value} type="button" aria-pressed={mode === value} onClick={() => onChange(day, value)}>{t(value)}</button>
            ))}
          </div>
          <div className="sc-time-nav">
            <button type="button" aria-label={t("previous")} onClick={() => move(-1)}><ChevronLeft size={15} /></button>
            <button type="button" aria-label={t("next")} onClick={() => move(1)}><ChevronRight size={15} /></button>
          </div>
        </div>
      </div>
      {mode === "day" ? (
        <div className="sc-tracks">
          <div className="sc-track"><span /><div className="sc-lane sc-hours">
            {["00:00", "04:00", "08:00", "12:00", "16:00", "20:00", "24:00"].map((time) => <span key={time}>{time}</span>)}
          </div></div>
          {dayItems.map((item) => <div className="sc-track" key={item.id}>
            <button type="button" className="sc-track-title text-left" onClick={() => onItem(item.id)}>{item.title}</button>
            <div className="sc-lane">
              {item.events.map(({ stage, at, id, label: caption }) => {
                const clock = new Intl.DateTimeFormat("en-GB", { timeZone: SCHEDULE_ZONE, hour: "2-digit", minute: "2-digit" }).format(new Date(at));
                const [hours, minutes] = clock.split(":").map(Number);
                const { icon: Icon, tone } = timelineStages[stage];
                const label = `${item.title} · ${caption ?? t(`stages.${stage}`)} · ${clock}`;
                return <button type="button" key={id ?? `${stage}-${at}`} onClick={() => onItem(item.id, id)} className={`sc-node sc-tone-${tone}`}
                  style={{ left: `clamp(14px, ${(hours * 60 + minutes) * 100 / 1440}%, calc(100% - 14px))` }} title={label} aria-label={label}><Icon size={12} /></button>;
              })}
            </div>
            {item.events.some((event) => event.label) && (
              <div className="sc-track-deliveries">
                {item.events.filter((event) => event.label).map((event) => (
                  <button key={event.id} type="button" className="sc-delivery"
                    onClick={() => onItem(item.id, event.id)}>
                    <time dateTime={event.at}>{new Intl.DateTimeFormat("en-GB", {
                      timeZone: SCHEDULE_ZONE, hour: "2-digit", minute: "2-digit",
                    }).format(new Date(event.at))}</time> {event.label}
                  </button>
                ))}
              </div>
            )}
          </div>)}
          {!dayItems.length && <p className="sc-meta py-2">{t("emptyTimeline")}</p>}
        </div>
      ) : (
        <div className="sc-month">
          {Array.from({ length: days }, (_, i) => {
            const date = shiftDay(start, i);
            const count = items.filter((item) => item.events.some(({ at }) => dateOf(at) === date)).length;
            return <button type="button" key={date} className="sc-day" aria-pressed={date === day} onClick={() => onChange(date, "day")}>
              <b>{format(date, { weekday: mode === "week" ? "short" : undefined, day: "numeric" })}</b>
              {!!count && <span>{t("calendarCount", { count })}</span>}
            </button>;
          })}
        </div>
      )}
      {truncated && <p className="sc-meta mt-2">{t("timelinePage")}</p>}
    </section>
  );
}
