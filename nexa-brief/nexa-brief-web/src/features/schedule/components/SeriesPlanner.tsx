"use client";
import { newScheduleRequestId } from "../lib/request-id";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { useRef, useState } from "react";
import { httpClient } from "@/infrastructure/api/http-client";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/shared/components/ui/dialog";
import { boliviaLocal } from "../api/workflow-service";

type Category = {
  category_path: string;
  display_name: string;
  design_ids: string[];
};
type Design = { design_id: string; name: string; category_path: string };
type Target = { platform: string; account_alias: string; format: string; privacy?: string };
type SeriesInput = {
  request_id: string;
  name: string;
  timezone: string;
  weekdays: number[];
  start_date: string;
  end_date: string | null;
  preparation: {
    category_path: string;
    design: string;
    topic: string;
    description: string;
    agent: string;
    minutes: number;
  };
  prepare_time: string | null;
  record_time: string | null;
  publish_time: string | null;
  formats: string[];
  targets: Target[];
  grace_minutes: number | null;
  editorial_mode: "legacy" | "mcp_cli";
  agent_model: string | null;
  reasoning_effort: string | null;
  generate_images: boolean;
  privacy: string;
};
type Series = SeriesInput & {
  series_id: string;
  status: string;
  version: number;
  occurrences: {
    local_date: string;
    episode_id?: string | null;
    prepare_at: string | null;
    record_at: string | null;
    publish_at: string | null;
    state: string;
  }[];
};
const BASE = "/api/v1/schedule/series";
const FIELD = "rounded-xl border border-nb-line bg-white px-3 py-2 text-sm";
export function SeriesPlanner({ onClose, inline = false }: { onClose: () => void; inline?: boolean }) {
  const t = useTranslations("schedule.seriesPlanner");
  const client = useQueryClient();
  const [editing, setEditing] = useState<Series | null>(null);
  const [pausing, setPausing] = useState<Series | null>(null);
  const [cancelPending, setCancelPending] = useState(false);
  const [effectiveFrom, setEffectiveFrom] = useState("");
  const [name, setName] = useState("");
  const [category, setCategory] = useState("");
  const [design, setDesign] = useState("");
  const [topic, setTopic] = useState("");
  const [description, setDescription] = useState("");
  const [agent, setAgent] = useState("codex");
  const [mode, setMode] = useState<"legacy" | "mcp_cli">("mcp_cli");
  const [model, setModel] = useState("");
  const [effort, setEffort] = useState("");
  const [images, setImages] = useState(false);
  const [days, setDays] = useState<number[]>([0, 1, 2, 3, 4]);
  const [start, setStart] = useState(() => boliviaLocal().slice(0, 10));
  const [end, setEnd] = useState("");
  const [prepare, setPrepare] = useState("00:00");
  const [record, setRecord] = useState("");
  const [publish, setPublish] = useState("");
  const [formats, setFormats] = useState<string[]>(["9x16"]);
  const [targets, setTargets] = useState<Target[]>([]);
  const [privacy, setPrivacy] = useState("private");
  const [grace, setGrace] = useState("");
  const [preview, setPreview] = useState<{
    fingerprint: string;
    result: Series;
  } | null>(null);
  const [error, setError] = useState("");
  const attempt = useRef<{ fingerprint: string; id: string } | null>(null);
  const list = useQuery({
    queryKey: ["scheduleSeries"],
    queryFn: ({ signal }) => httpClient<{ series: Series[]; total: number }>(BASE, { signal }),
  });
  const caps = useQuery({
    queryKey: ["scheduleCapabilities"],
    queryFn: ({ signal }) =>
      httpClient<{
        categories: Category[];
        designs: Design[];
        editorial_categories?: Category[];
        editorial_designs?: Design[];
        agents: {
          provider: string;
          available: boolean;
          models: string[];
          reasoning_efforts: string[];
          reason?: string;
        }[];
        image_generation: { available: boolean; designs?: string[]; reason?: string };
        accounts: {
          platform: string;
          account_alias: string;
          display_name: string;
          status: string;
        }[];
      }>("/api/v1/schedule/capabilities", { signal }),
  });
  const categories = mode === "mcp_cli" ? caps.data?.editorial_categories ?? caps.data?.categories : caps.data?.categories;
  const designs = mode === "mcp_cli" ? caps.data?.editorial_designs ?? caps.data?.designs : caps.data?.designs;
  const canGenerateImages = agent === "codex" && caps.data?.image_generation.available
    && caps.data?.image_generation.designs?.includes(design);
  const payload = () => ({
    name: name.trim(),
    timezone: "America/La_Paz",
    weekdays: days,
    start_date: start,
    end_date: end || null,
    preparation: {
      ...editing?.preparation,
      category_path: category,
      design,
      topic: topic.trim(),
      description: description.trim(),
      agent,
      minutes: editing?.preparation.minutes ?? 5,
    },
    prepare_time: prepare || null,
    record_time: record || null,
    publish_time: publish || null,
    formats,
    targets,
    privacy,
    grace_minutes: grace === "" ? null : Number(grace),
    editorial_mode: mode,
    agent_model: mode === "mcp_cli" ? model : null,
    reasoning_effort: mode === "mcp_cli" ? effort : null,
    generate_images: mode === "mcp_cli" && images && !!canGenerateImages,
    ...(editing
      ? {
          expected_version: editing.version,
          ...(effectiveFrom ? { effective_from: effectiveFrom } : {}),
        }
      : {}),
  });
  const input = (): SeriesInput => {
    const data = payload(),
      fingerprint = JSON.stringify(data);
    if (attempt.current?.fingerprint !== fingerprint)
      attempt.current = { fingerprint, id: newScheduleRequestId() };
    return { ...data, request_id: editing?.request_id || attempt.current.id };
  };
  const review = useMutation({
    mutationFn: (body: SeriesInput) =>
      httpClient<Series>(
        editing ? `${BASE}/${encodeURIComponent(editing.series_id)}/preview` : `${BASE}/preview`,
        { method: "POST", body },
      ),
    onSuccess: (result, body) => {
      const { request_id: _, ...rest } = body;
      setPreview({ result, fingerprint: JSON.stringify(rest) });
      setError("");
    },
    onError: (e) => setError(e instanceof Error ? e.message : t("error")),
  });
  const save = useMutation({
    mutationFn: (body: SeriesInput) =>
      httpClient(editing ? `${BASE}/${encodeURIComponent(editing.series_id)}` : BASE, {
        method: editing ? "PATCH" : "POST",
        body,
      }),
    onSuccess: async () => {
      await client.invalidateQueries({ queryKey: ["scheduleSeries"] });
      setEditing(null);
      setName("");
      setPreview(null);
    },
    onError: (e) => setError(e instanceof Error ? e.message : t("error")),
  });
  const toggle = useMutation({
    mutationFn: ({
      series,
      action,
      cancel,
    }: {
      series: Series;
      action: string;
      cancel?: boolean;
    }) =>
      httpClient(`${BASE}/${encodeURIComponent(series.series_id)}/actions`, {
        method: "POST",
        body: { action, expected_version: series.version, cancel_pending: !!cancel },
      }),
    onSuccess: () => {
      setPausing(null);
      return client.invalidateQueries({ queryKey: ["scheduleSeries"] });
    },
    onError: (e) => setError(e instanceof Error ? e.message : t("error")),
  });
  const edit = (s: Series) => {
    setEditing(s);
    setEffectiveFrom(s.start_date);
    setName(s.name);
    setCategory(s.preparation.category_path);
    setDesign(s.preparation.design);
    setTopic(s.preparation.topic);
    setDescription(s.preparation.description || "");
    setAgent(s.preparation.agent);
    setMode(s.editorial_mode || "legacy");
    setModel(s.agent_model || "");
    setEffort(s.reasoning_effort || "");
    setImages(!!s.generate_images);
    setDays(s.weekdays);
    setStart(s.start_date);
    setEnd(s.end_date || "");
    setPrepare(s.prepare_time || "");
    setRecord(s.record_time || "");
    setPublish(s.publish_time || "");
    setFormats(s.formats);
    setTargets(s.targets);
    setPrivacy(s.privacy);
    setGrace(s.grace_minutes == null ? "" : String(s.grace_minutes));
    setPreview(null);
  };
  const change = () => setPreview(null);
  const content = (
    <>
      {list.isLoading && <p>{t("loading")}</p>}
      {list.isError && <p role="alert">{t("loadError")}</p>}
      {list.data?.series.map((s) => (
        <div
          key={s.series_id}
          className="flex flex-wrap items-center gap-2 rounded-xl border border-nb-line p-3"
        >
          <strong className="grow">{s.name}</strong>
          <span>{s.status}</span>
          <button type="button" className={FIELD} onClick={() => edit(s)}>
            {t("edit")}
          </button>
          <button
            type="button"
            className={FIELD}
            disabled={toggle.isPending}
            onClick={() => {
              if (s.status === "paused") toggle.mutate({ series: s, action: "resume" });
              else {
                setPausing(s);
                setCancelPending(false);
              }
            }}
          >
            {s.status === "paused" ? t("resume") : t("pause")}
          </button>
        </div>
      ))}
      {pausing && (
        <div className="rounded-xl border border-nb-line bg-white p-4">
          <p className="font-semibold">{t("pauseReview", { name: pausing.name })}</p>
          <p className="text-sm">
            {pausing.occurrences
              ?.filter((o) => !!o.episode_id)
              .map((o) => o.local_date)
              .join(", ") || t("noMaterialized")}
          </p>
          <label className="mt-2 flex gap-2">
            <input
              type="checkbox"
              checked={cancelPending}
              onChange={(e) => setCancelPending(e.target.checked)}
            />
            {t("cancelPending")}
          </label>
          <div className="mt-2 flex gap-2">
            <button type="button" className={FIELD} onClick={() => setPausing(null)}>
              {t("back")}
            </button>
            <button
              type="button"
              className={FIELD}
              disabled={toggle.isPending}
              onClick={() =>
                toggle.mutate({ series: pausing, action: "pause", cancel: cancelPending })
              }
            >
              {t("confirmPause")}
            </button>
          </div>
        </div>
      )}
      <p className="text-xs text-stone-600">{t("pauseHint")}</p>
      <h3 className="font-semibold">{editing ? t("edit") : t("new")}</h3>
      <div className="grid gap-3 sm:grid-cols-2">
        <label>
          {t("name")}
          <input
            className={`${FIELD} block w-full`}
            value={name}
            onChange={(e) => {
              setName(e.target.value);
              change();
            }}
          />
        </label>
        <label>
          {t("category")}
          <select
            className={`${FIELD} block w-full`}
            value={category}
            onChange={(e) => {
              setCategory(e.target.value);
              setDesign("");
              change();
            }}
          >
            <option value="">{t("choose")}</option>
            {categories?.map((c) => (
              <option key={c.category_path} value={c.category_path}>
                {c.display_name}
              </option>
            ))}
          </select>
        </label>
        <label>
          {t("design")}
          <select
            className={`${FIELD} block w-full`}
            value={design}
            onChange={(e) => {
              setDesign(e.target.value);
              change();
            }}
          >
            <option value="">{t("choose")}</option>
            {designs
              ?.filter((d) => d.category_path === category)
              .map((d) => (
                <option key={d.design_id} value={d.design_id}>
                  {d.name}
                </option>
              ))}
          </select>
        </label>
        <label>
          {t("agent")}
          <select
            className={`${FIELD} block w-full`}
            value={agent}
            onChange={(e) => {
              setAgent(e.target.value);
              setModel("");
              setEffort("");
              setImages(false);
              change();
            }}
          >
            {caps.data?.agents.map((a) => (
              <option key={a.provider} value={a.provider} disabled={!a.available}>
                {a.provider}
              </option>
            ))}
          </select>
        </label>
        {editing?.editorial_mode === "legacy" && (
          <label>
            {t("mode")}
            <select
              className={`${FIELD} block w-full`}
              value={mode}
              onChange={(e) => {
                setMode(e.target.value as "legacy" | "mcp_cli");
                change();
              }}
            >
              <option value="legacy">{t("legacy")}</option>
              <option value="mcp_cli">{t("cli")}</option>
            </select>
          </label>
        )}
        {mode === "mcp_cli" && (
          <>
            <label>
              {t("model")}
              <select
                className={`${FIELD} block w-full`}
                value={model}
                onChange={(e) => {
                  setModel(e.target.value);
                  change();
                }}
              >
                <option value="">{t("choose")}</option>
                {caps.data?.agents
                  .find((a) => a.provider === agent)
                  ?.models.map((m) => (
                    <option key={m} value={m}>
                      {m}
                    </option>
                  ))}
              </select>
            </label>
            <label>
              {t("effort")}
              <select
                className={`${FIELD} block w-full`}
                value={effort}
                onChange={(e) => {
                  setEffort(e.target.value);
                  change();
                }}
              >
                <option value="">{t("choose")}</option>
                {caps.data?.agents
                  .find((a) => a.provider === agent)
                  ?.reasoning_efforts.map((x) => (
                    <option key={x} value={x}>
                      {x}
                    </option>
                  ))}
              </select>
            </label>
            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={images && !!canGenerateImages}
                disabled={!canGenerateImages}
                onChange={(e) => {
                  setImages(e.target.checked);
                  change();
                }}
              />
              {t("images")}
            </label>
            {caps.data?.image_generation.reason && !caps.data.image_generation.available && (
              <p className="text-xs">{caps.data.image_generation.reason}</p>
            )}
          </>
        )}
        <label>
          {t("topic")}
          <input
            className={`${FIELD} block w-full`}
            value={topic}
            onChange={(e) => {
              setTopic(e.target.value);
              change();
            }}
          />
        </label>
        <label>
          {t("start")}
          <input
            className={`${FIELD} block w-full`}
            type="date"
            value={start}
            onChange={(e) => {
              setStart(e.target.value);
              change();
            }}
          />
        </label>
        <label>
          {t("end")}
          <input
            className={`${FIELD} block w-full`}
            type="date"
            value={end}
            onChange={(e) => {
              setEnd(e.target.value);
              change();
            }}
          />
        </label>
      </div>
      {editing && (
        <label>
          {t("effectiveFrom")}
          <input
            type="date"
            className={`${FIELD} block w-full`}
            value={effectiveFrom}
            onChange={(e) => {
              setEffectiveFrom(e.target.value);
              change();
            }}
          />
        </label>
      )}
      <label>
        {t("brief")}
        <textarea
          className={`${FIELD} block w-full`}
          value={description}
          onChange={(e) => {
            setDescription(e.target.value);
            change();
          }}
        />
      </label>
      <fieldset>
        <legend>{t("days")}</legend>
        <div className="flex flex-wrap gap-3">
          {[0, 1, 2, 3, 4, 5, 6].map((d) => (
            <label key={d} className="flex gap-1">
              <input
                type="checkbox"
                checked={days.includes(d)}
                onChange={(e) => {
                  setDays((v) => (e.target.checked ? [...v, d] : v.filter((x) => x !== d)));
                  change();
                }}
              />
              {t(`weekdays.${d}`)}
            </label>
          ))}
        </div>
      </fieldset>
      <div className="grid grid-cols-3 gap-2">
        {(
          [
            ["prepare", prepare, setPrepare],
            ["record", record, setRecord],
            ["publish", publish, setPublish],
          ] as const
        ).map(([key, value, set]) => (
          <label key={key}>
            {t(key)}
            <input
              type="time"
              className={`${FIELD} block w-full`}
              value={value}
              onChange={(e) => {
                set(e.target.value);
                change();
              }}
            />
          </label>
        ))}
      </div>
      <fieldset className="space-y-2 rounded-xl border border-nb-line p-4">
        <legend>{t("formats")}</legend>
        {["9x16", "16x9"].map((format) => (
          <label key={format} className="mr-4 inline-flex gap-2">
            <input
              type="checkbox"
              checked={formats.includes(format)}
              onChange={(e) => {
                setFormats((v) =>
                  e.target.checked ? [...v, format] : v.filter((x) => x !== format),
                );
                change();
              }}
            />
            {format}
          </label>
        ))}
      </fieldset>
      <label>
        {t("privacy")}
        <select
          className={`${FIELD} block w-full`}
          value={privacy}
          onChange={(e) => {
            setPrivacy(e.target.value);
            change();
          }}
        >
          {["private", "unlisted", "public"].map((x) => (
            <option key={x} value={x}>
              {t(`privacyOptions.${x}`)}
            </option>
          ))}
        </select>
      </label>
      <label>
        {t("grace")}
        <input
          type="number"
          min="0"
          className={`${FIELD} block w-full`}
          value={grace}
          onChange={(e) => {
            setGrace(e.target.value);
            change();
          }}
        />
      </label>
      <fieldset className="space-y-2">
        <legend>{t("accounts")}</legend>
        {caps.isError && <p role="alert">{t("loadError")}</p>}
        {caps.data?.accounts.map((account) => {
          const current = targets.find(
            (v) => v.platform === account.platform && v.account_alias === account.account_alias,
          );
          return (
            <div
              key={`${account.platform}:${account.account_alias}`}
              className="rounded-xl border border-nb-line p-3"
            >
              <label className="flex gap-2">
                <input
                  type="checkbox"
                  checked={!!current}
                  disabled={account.status !== "active"}
                  onChange={(e) => {
                    setTargets((v) =>
                      e.target.checked
                        ? [
                            ...v,
                            {
                              platform: account.platform,
                              account_alias: account.account_alias,
                              format: formats[0] || "9x16",
                            },
                          ]
                        : v.filter((x) => x !== current),
                    );
                    change();
                  }}
                />
                {account.display_name} · {account.platform}{" "}
                {account.status !== "active" && t("unavailable")}
              </label>
              {current && (
                <select
                  aria-label={`${t("format")} ${account.display_name}`}
                  className={FIELD}
                  value={current.format}
                  onChange={(e) => {
                    setTargets((v) =>
                      v.map((x) => (x === current ? { ...x, format: e.target.value } : x)),
                    );
                    change();
                  }}
                >
                  {formats.map((x) => (
                    <option key={x}>{x}</option>
                  ))}
                </select>
              )}
              {current && account.platform === "youtube" && (
                <select
                  aria-label={`${t("privacy")} ${account.display_name}`}
                  className={FIELD}
                  value={current.privacy ?? privacy}
                  onChange={(e) => {
                    setTargets((v) =>
                      v.map((x) => (x === current ? { ...x, privacy: e.target.value } : x)),
                    );
                    change();
                  }}
                >
                  {["private", "unlisted", "public"].map((x) => (
                    <option key={x} value={x}>
                      {t(`privacyOptions.${x}`)}
                    </option>
                  ))}
                </select>
              )}
            </div>
          );
        })}
      </fieldset>
      {preview && (
        <p className="rounded-xl bg-white p-3 text-sm">
          {t("previewReady")} {preview.result.occurrences?.map((o) => o.local_date).join(", ")}
        </p>
      )}
      {error && (
        <p role="alert" className="text-red-700">
          {error}
        </p>
      )}
      <div className="flex justify-end gap-2">
        <button type="button" className={FIELD} onClick={onClose}>
          {t("close")}
        </button>
        <button
          type="button"
          className={FIELD}
          disabled={
            !caps.data?.agents.some((a) => a.provider === agent && a.available) ||
            (mode === "mcp_cli" && (!model || !effort)) ||
            !formats.length ||
            targets.some((target) => !formats.includes(target.format)) ||
            !name.trim() ||
            !category ||
            !design ||
            topic.trim().length < 3 ||
            !days.length ||
            !start ||
            review.isPending
          }
          onClick={() => review.mutate(input())}
        >
          {t("preview")}
        </button>
        <button
          type="button"
          className="nb-btn-pill px-4 py-2 text-sm disabled:opacity-50"
          disabled={
            !preview || preview.fingerprint !== JSON.stringify(payload()) || save.isPending
          }
          onClick={() => save.mutate(input())}
        >
          {t("save")}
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
    <Dialog open onOpenChange={(open) => !open && !save.isPending && onClose()}>
      <DialogContent className="max-h-[92dvh] overflow-y-auto rounded-3xl bg-nb-surface p-6 sm:max-w-[800px]">
        <DialogHeader>
          <DialogTitle>{t("title")}</DialogTitle>
          <DialogDescription>{t("description")}</DialogDescription>
        </DialogHeader>
        {content}
      </DialogContent>
    </Dialog>
  );
}
