"use client";
import { newScheduleRequestId } from "../lib/request-id";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { useRef, useState } from "react";
import { httpClient } from "@/infrastructure/api/http-client";
import { CategoryReadinessRow } from "./CategoryReadinessRow";
import { categoryReadinessKey } from "../hooks/useCategoryReadiness";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/shared/components/ui/dialog";
import { boliviaInstant, boliviaLocal } from "../api/workflow-service";

type Candidate = {
  candidate_id: string;
  video_id: string;
  title: string;
  category: string;
  design_id: string;
  eligible: boolean;
  demo?: boolean;
  reason: string | null;
  formats: string[];
};
type Page = {
  candidates: Candidate[];
  total: number;
  offset: number;
  limit: number;
};
type PreviewItem = {
  candidate_id: string;
  eligible?: boolean;
  reason?: string | null;
  status?: string;
  reusable_job_id?: string | null;
};
type Preview = {
  items: PreviewItem[];
  eligible_count: number;
  excluded_count: number;
};
type Input = {
  request_id: string;
  candidate_ids: string[];
  record_at: string;
  timezone: string;
  formats: string[];
};
const BASE = "/api/v1/schedule";
const FIELD = "rounded-xl border border-nb-line bg-white px-3 py-2 text-sm";

export function RecordingInventory({ onClose, inline = false }: { onClose: () => void; inline?: boolean }) {
  const v = useTranslations("schedule.v3");
  const t = useTranslations("schedule.recordInventory");
  const client = useQueryClient();
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState("");
  const [readyOnly, setReadyOnly] = useState(false);
  const [offset, setOffset] = useState(0);
  const [selected, setSelected] = useState<Record<string, Candidate>>({});
  const [at, setAt] = useState(() => boliviaLocal(Date.now() + 3600_000));
  const [formats, setFormats] = useState<string[]>(["9x16"]);
  const [preview, setPreview] = useState<{
    result: Preview;
    fingerprint: string;
  } | null>(null);
  const [error, setError] = useState("");
  const [loadingAll, setLoadingAll] = useState(false);
  const attempt = useRef<{ fingerprint: string; id: string } | null>(null);
  const params = (start: number) => {
    const value = new URLSearchParams({
      include_blocked: "true",
      offset: String(start),
      limit: "50",
    });
    if (query.trim()) value.set("query", query.trim());
    if (category.trim()) value.set("category", category.trim());
    if (readyOnly) value.set("ready_only", "true");
    return value;
  };
  const results = useQuery({
    queryKey: ["scheduleCandidates", query, category, offset, readyOnly],
    queryFn: ({ signal }) =>
      httpClient<Page>(`${BASE}/render-candidates?${params(offset)}`, {
        signal,
      }),
  });
  const candidates = results.data?.candidates ?? [];
  const ids = Object.keys(selected);
  const input = (): Input => {
    const payload = {
      candidate_ids: ids,
      record_at: boliviaInstant(at),
      timezone: "America/La_Paz",
      formats,
    };
    const fingerprint = JSON.stringify(payload);
    if (attempt.current?.fingerprint !== fingerprint)
      attempt.current = { fingerprint, id: newScheduleRequestId() };
    return { ...payload, request_id: attempt.current.id };
  };
  const previewMutation = useMutation({
    mutationFn: (body: Input) =>
      httpClient<Preview>(`${BASE}/render-batches/preview`, {
        method: "POST",
        body,
      }),
    onSuccess: (value, body) => {
      setPreview({
        result: value,
        fingerprint: JSON.stringify({
          candidate_ids: body.candidate_ids,
          record_at: body.record_at,
          timezone: body.timezone,
          formats: body.formats,
        }),
      });
      setError("");
    },
    onError: (e) => setError(e instanceof Error ? e.message : t("error")),
  });
  const saveMutation = useMutation({
    mutationFn: (body: Input) =>
      httpClient(`${BASE}/render-batches`, {
        method: "POST",
        body,
        timeoutMs: 30000,
      }),
    onSuccess: async () => {
      await Promise.all([
        client.invalidateQueries({ queryKey: ["scheduleCandidates"] }),
        client.invalidateQueries({ queryKey: ["scheduleAgenda"] }),
        client.invalidateQueries({ queryKey: categoryReadinessKey }),
        client.invalidateQueries({ queryKey: ["scheduleWorkflows"] }),
      ]);
      onClose();
    },
    onError: (e) => setError(e instanceof Error ? e.message : t("error")),
  });
  const change = () => {
    setPreview(null);
    setError("");
  };
  const selectAll = async () => {
    setLoadingAll(true);
    setError("");
    try {
      let start = 0;
      const all: Candidate[] = [];
      while (true) {
        const page = await httpClient<Page>(`${BASE}/render-candidates?${params(start)}`);
        all.push(...page.candidates.filter((c) => c.eligible));
        start += page.candidates.length;
        if (!page.candidates.length || start >= page.total) break;
      }
      setSelected((current) => ({
        ...current,
        ...Object.fromEntries(all.map((c) => [c.candidate_id, c])),
      }));
      change();
    } catch (e) {
      setError(e instanceof Error ? e.message : t("error"));
    } finally {
      setLoadingAll(false);
    }
  };
  const content = (
    <>
      <CategoryReadinessRow mode="ready_record" category={category} onSelect={(value) => {
        setCategory(value);
        setReadyOnly(Boolean(value));
        setQuery("");
        setOffset(0);
      }} />
      <div className="flex flex-wrap gap-2">
        <label className="grow">
          <span className="sr-only">{t("search")}</span>
          <input
            className={`${FIELD} w-full`}
            value={query}
            placeholder={t("search")}
            onChange={(e) => {
              setQuery(e.target.value);
              setOffset(0);
            }}
          />
        </label>
        <label>
          <span className="sr-only">{t("category")}</span>
          <input
            className={FIELD}
            value={category}
            placeholder={t("category")}
            onChange={(e) => {
              setCategory(e.target.value);
              setReadyOnly(false);
              setOffset(0);
            }}
          />
        </label>
      </div>
      <div className="flex flex-wrap gap-2 text-xs">
        <button
          type="button"
          className={FIELD}
          onClick={() => {
            setSelected((current) => ({
              ...current,
              ...Object.fromEntries(
                candidates.filter((c) => c.eligible).map((c) => [c.candidate_id, c]),
              ),
            }));
            change();
          }}
        >
          {t("selectVisible")}
        </button>
        <button
          type="button"
          className={FIELD}
          disabled={loadingAll || results.isError}
          onClick={selectAll}
        >
          {loadingAll ? t("loading") : t("selectAll")}
        </button>
        <button
          type="button"
          className={FIELD}
          onClick={() => {
            setSelected({});
            change();
          }}
        >
          {t("clear")}
        </button>
        <span className="self-center">{t("selected", { count: ids.length })}</span>
      </div>
      {results.isLoading && <p role="status">{t("loading")}</p>}
      {results.isError && (
        <p role="alert" className="text-red-700">
          {t("loadError")}
        </p>
      )}
      {!results.isLoading && !results.isError && !candidates.length && <p>{t("empty")}</p>}
      <div className="grid gap-2 sm:grid-cols-2">
        {candidates.map((c) => (
          <label
            key={c.candidate_id}
            className="flex items-start gap-3 rounded-2xl border border-nb-line bg-white p-4"
          >
            <input
              type="checkbox"
              disabled={!c.eligible}
              checked={!!selected[c.candidate_id]}
              onChange={(e) => {
                setSelected((current) => {
                  const next = { ...current };
                  if (e.target.checked) next[c.candidate_id] = c;
                  else delete next[c.candidate_id];
                  return next;
                });
                change();
              }}
            />
            <span>
              <strong className="block text-sm">{c.title}</strong>
              <span className="text-xs text-stone-500">
                {c.category} · {c.design_id}{c.demo ? ` · ${v("demo")}` : ""}
              </span>
              {!c.eligible && (
                <span className="block text-xs text-amber-800">
                  {c.reason || t("ineligible")}
                </span>
              )}
            </span>
          </label>
        ))}
      </div>
      <div className="flex items-center gap-3 text-xs">
        <button
          type="button"
          className={FIELD}
          disabled={!offset}
          onClick={() => setOffset(Math.max(0, offset - 50))}
        >
          {t("previous")}
        </button>
        <span>
          {t("page", {
            start: results.data?.total ? offset + 1 : 0,
            end: Math.min(offset + candidates.length, results.data?.total ?? 0),
            total: results.data?.total ?? 0,
          })}
        </span>
        <button
          type="button"
          className={FIELD}
          disabled={offset + candidates.length >= (results.data?.total ?? 0)}
          onClick={() => setOffset(offset + candidates.length)}
        >
          {t("next")}
        </button>
      </div>
      <div className="grid gap-3 rounded-2xl border border-nb-line p-4 sm:grid-cols-2">
        <label className="text-sm font-semibold">
          {t("time")}
          <input
            type="datetime-local"
            className={`${FIELD} mt-1 block w-full`}
            value={at}
            onChange={(e) => {
              setAt(e.target.value);
              change();
            }}
          />
        </label>
        <fieldset>
          <legend className="text-sm font-semibold">{t("formats")}</legend>
          {["9x16", "16x9"].map((format) => (
            <label key={format} className="mr-4 inline-flex gap-2 text-sm">
              <input
                type="checkbox"
                checked={formats.includes(format)}
                onChange={(e) => {
                  setFormats((current) =>
                    e.target.checked ? [...current, format] : current.filter((f) => f !== format),
                  );
                  change();
                }}
              />
              {format}
            </label>
          ))}
        </fieldset>
      </div>
      {preview && (
        <div className="rounded-2xl border border-nb-line bg-white p-4">
          <p className="font-semibold">
            {t("previewCounts", {
              eligible: preview.result.eligible_count,
              excluded: preview.result.excluded_count,
            })}
          </p>
          <ul className="mt-2 space-y-1 text-sm">
            {preview.result.items.map((item) => (
              <li key={item.candidate_id}>
                {selected[item.candidate_id]?.title ?? item.candidate_id} ·{" "}
                {item.reason || (item.eligible === false ? t("ineligible") : t("eligible"))}
                {item.reusable_job_id && ` · ${t("reusable")}`}
              </li>
            ))}
          </ul>
        </div>
      )}
      {ids.length > 100 && (
        <p role="alert" className="text-sm text-amber-800">
          {t("tooMany")}
        </p>
      )}
      {error && (
        <p role="alert" className="text-sm text-red-700">
          {error}
        </p>
      )}
      <div className="flex justify-end gap-2">
        <button type="button" className={FIELD} onClick={onClose}>
          {t("cancel")}
        </button>
        <button
          type="button"
          className="nb-btn-pill px-4 py-2 text-sm disabled:opacity-50"
          disabled={
            !ids.length ||
            ids.length > 100 ||
            !at ||
            !formats.length ||
            previewMutation.isPending ||
            saveMutation.isPending
          }
          onClick={() => previewMutation.mutate(input())}
        >
          {t("preview")}
        </button>
        <button
          type="button"
          className="nb-btn-pill px-4 py-2 text-sm disabled:opacity-50"
          disabled={
            !preview ||
            preview.fingerprint !==
              JSON.stringify({
                candidate_ids: ids,
                record_at: boliviaInstant(at),
                timezone: "America/La_Paz",
                formats,
              }) ||
            preview.result.eligible_count === 0 ||
            saveMutation.isPending
          }
          onClick={() => saveMutation.mutate(input())}
        >
          {saveMutation.isPending ? t("saving") : t("save")}
        </button>
      </div>
    </>
  );
  if (inline) return (
    <section className="sc-panel" aria-label={t("title")}>
      <header className="sc-panel-head"><h3>{t("title")}</h3><p className="sc-meta">{t("description")}</p></header>
      <div className="sc-panel-body grid gap-4">{content}</div>
    </section>
  );
  return (
    <Dialog open onOpenChange={(open) => !open && !saveMutation.isPending && onClose()}>
      <DialogContent className="max-h-[92dvh] overflow-y-auto rounded-3xl bg-nb-surface p-6 sm:max-w-[900px]">
        <DialogHeader>
          <DialogTitle>{t("title")}</DialogTitle>
          <DialogDescription>{t("description")}</DialogDescription>
        </DialogHeader>
        {content}
      </DialogContent>
    </Dialog>
  );
}
