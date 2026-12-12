"use client";

import { useTranslations } from "next-intl";
import { Fragment } from "react";
import type { ScheduleCategoryCount, ScheduleReadiness } from "../api/schedule-service";
import { useCategoryReadiness } from "../hooks/useCategoryReadiness";

const counterColor: Record<ScheduleReadiness, string> = {
  ready_record: "text-amber-800",
  ready_publish: "text-green-800",
  pending_preparation: "text-blue-800",
};

export function CategoryReadinessRow({ mode, category, status, onSelect }: {
  mode: "agenda" | "ready_record" | "ready_publish";
  category: string;
  status?: string;
  onSelect: (category: string, readiness?: ScheduleReadiness) => void;
}) {
  const t = useTranslations("schedule.v3");
  const data = useCategoryReadiness();
  const counters: ScheduleReadiness[] = mode === "agenda" ? ["pending_preparation", "ready_record", "ready_publish"] : [mode];

  const categories = data.data?.categories ?? [];
  const parent = categories.find((item) => category === item.category || category.startsWith(item.category + "/"));
  const children = parent?.children ?? [];

  function categoryChip(item: ScheduleCategoryCount) {
    const active = category === item.category || category.startsWith(item.category + "/");
    return (
      <div key={item.category} className={`inline-flex items-center gap-1 rounded-full border px-1 ${active ? "border-current" : "border-nb-line"}`}>
        {mode === "agenda" && (
          <button type="button" className="px-2 py-1 text-xs font-medium"
            aria-pressed={category === item.category && !counters.includes(status as ScheduleReadiness)}
            onClick={() => onSelect(item.category)}>
            {item.name}
          </button>
        )}
        {counters.map((key, index) => (
          <Fragment key={key}>
            {index > 0 && <span aria-hidden="true" className="select-none text-xs text-nb-mute">|</span>}
            <button type="button"
              className={`inline-flex items-center gap-1 px-1.5 py-1 text-xs font-semibold ${counterColor[key]}`}
              aria-pressed={category === item.category && (mode !== "agenda" || status === key)}
              aria-label={`${item.name}, ${item[key] ?? 0} ${t(`videoStates.${key}`)}`}
              title={t(`videoStates.${key}`)}
              onClick={() => onSelect(item.category, key)}>
              {mode !== "agenda" && <span className="text-foreground">{item.name}</span>}
              <span>{item[key] ?? 0}</span>
            </button>
          </Fragment>
        ))}
      </div>
    );
  }

  return (
    <div className="space-y-2">
      <div className="flex flex-wrap items-center gap-2" role="group" aria-label={t("categoryReadiness.label")}>
        <button type="button" className="sc-chip" aria-pressed={!category} onClick={() => onSelect("")}>
          {t("categoryReadiness.all")}
        </button>
        {categories.map(categoryChip)}
      </div>
      {parent && children.length > 0 && (
        <div className="flex flex-wrap items-center gap-2" role="group"
          aria-label={`${parent.name} · ${t("categoryReadiness.subcategories")}`}>
          <span className="sc-meta">{parent.name}</span>
          {children.map(categoryChip)}
        </div>
      )}
      {data.isError && <small className="sc-meta" role="status">{t("categoryReadiness.unavailable")}</small>}
    </div>
  );
}
