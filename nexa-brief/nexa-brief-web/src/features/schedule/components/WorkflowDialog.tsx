"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { CalendarPlus, Film, Sparkles, Upload } from "lucide-react";
import { useTranslations } from "next-intl";
import { useRef, useState } from "react";
import { toast } from "sonner";
import { useCategories } from "@/features/categories";
import { useCaraCharacters } from "@/features/explainer/hooks/useCaraCharacters";
import { useDesignGroups, useExplainerVideos } from "@/features/explainer/hooks/useExplainer";
import { httpClient } from "@/infrastructure/api/http-client";
import { cn } from "@/lib/utils";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/shared/components/ui/dialog";
import { boliviaInstant, boliviaLocal, createWorkflow } from "../api/workflow-service";

const FIELD =
  "w-full rounded-xl border border-nb-line bg-white/70 px-3 py-2.5 text-sm outline-none focus:border-nb-green-dark";

export function WorkflowDialog({
  onClose,
  initialMode = "existing",
}: {
  onClose: () => void;
  initialMode?: "existing" | "new";
}) {
  const t = useTranslations("schedule.workflow");
  const editorialText = useTranslations("editorial");
  const client = useQueryClient();
  const { data: categories = [] } = useCategories();
  const capabilities = useQuery({
    queryKey: ["scheduleCapabilities"],
    queryFn: ({ signal }) =>
      httpClient<{
        agents: {
          provider: string;
          available: boolean;
          models: string[];
          reasoning_efforts: string[];
          reason?: string | null;
        }[];
        image_generation: { available?: boolean; designs?: string[] };
        editorial_categories?: { category_path: string; display_name: string }[];
        editorial_designs?: {
          category_path: string;
          design_id: string;
          name: string;
          languages?: { editions: { locale: string }[] };
        }[];
        accounts: {
          platform: string;
          account_alias: string;
          display_name: string;
          status: string;
        }[];
      }>("/api/v1/schedule/capabilities", { signal }),
  });
  const [provider, setProvider] = useState("codex");
  const [model, setModel] = useState("");
  const [effort, setEffort] = useState("");
  const [generateImages, setGenerateImages] = useState(false);
  const [allEditions, setAllEditions] = useState(false);
  const providerInfo = capabilities.data?.agents.find((a) => a.provider === provider);
  const [category, setCategory] = useState("node_actualidad");
  const {
    data: videos = [],
    isLoading: videosLoading,
    isError: videosError,
  } = useExplainerVideos(category);
  const { data: legacyGroups = [] } = useDesignGroups(category);
  const [mode, setMode] = useState<"existing" | "new">(initialMode);
  const editorial = capabilities.data?.editorial_categories;
  const categoryOptions =
    mode === "new" && editorial
      ? editorial.map((item) => ({ path: item.category_path, displayName: item.display_name }))
      : categories.filter((item) => item.engine === "explainer_kit");
  const groups =
    mode === "new" && capabilities.data?.editorial_designs
      ? categoryOptions
          .filter((item) => item.path === category)
          .map((item) => ({
            categoryPath: item.path,
            categoryName: item.displayName,
            designs: (capabilities.data?.editorial_designs ?? [])
              .filter((entry) => entry.category_path === item.path)
              .map((entry) => ({ designId: entry.design_id, name: entry.name })),
          }))
      : legacyGroups;
  const designs = groups.flatMap((g) => g.designs);
  const [selected, setSelected] = useState<string[]>([]);
  const [design, setDesign] = useState("cara-a-cara");
  const chosenDesign = designs.find((d) => d.designId === design) ?? designs[0];
  const supportsEditions = !!capabilities.data?.editorial_designs?.find(
    (entry) => entry.category_path === category && entry.design_id === chosenDesign?.designId,
  )?.languages?.editions.length;
  const canGenerateImages =
    provider === "codex" &&
    capabilities.data?.image_generation.available &&
    capabilities.data?.image_generation.designs?.includes(chosenDesign?.designId ?? "");
  const characters = useCaraCharacters(chosenDesign?.designId === "cara-a-cara");
  const [character, setCharacter] = useState("leo");
  const [topic, setTopic] = useState("");
  const [description, setDescription] = useState("");
  const [minutes, setMinutes] = useState(5);
  const shortTest = false;
  const [prepareAt, setPrepareAt] = useState(() => boliviaLocal(Date.now() + 5 * 60_000));
  const [record, setRecord] = useState(true);
  const [recordAt, setRecordAt] = useState(() => boliviaLocal(Date.now() + 10 * 60_000));
  const [publish, setPublish] = useState(false);
  const [privacy, setPrivacy] = useState("private");
  const [targets, setTargets] = useState<
    { platform: string; account_alias: string; format: string; privacy?: string }[]
  >([]);
  const [grace, setGrace] = useState("");
  const [ideaReview, setIdeaReview] = useState<{
    fingerprint: string;
    preparation: { topic: string; category_path: string; design: string } | null;
    issues: string[];
  } | null>(null);
  const [publishAt, setPublishAt] = useState(
    () => `${boliviaLocal(Date.now() + 86400_000).slice(0, 10)}T00:00`,
  );
  const [formats, setFormats] = useState(["9x16"]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [saved, setSaved] = useState<string[]>([]);
  // Stable for a retry after a lost response; changed inputs get a new identity.
  const attempts = useRef(new Map<string, string>());
  const ready = videos.filter((v) => v.ready && !v.demo);
  const choices = mode === "existing" ? selected : ["new"];
  const ordered =
    (mode !== "new" || !record || recordAt >= prepareAt) && (!publish || publishAt > recordAt);
  const validMinutes =
    Number.isFinite(minutes) &&
    (shortTest ? minutes >= 1 && minutes <= 2 : minutes >= 5 && minutes <= 30);
  const ideaFingerprint = JSON.stringify({
    idea: topic.trim(),
    category_path: category,
    design: chosenDesign?.designId,
    editorial_mode: "mcp_cli",
  });
  const valid =
    ordered &&
    (mode === "existing" || (validMinutes && !shortTest)) &&
    choices.length > 0 &&
    (!record || formats.length > 0) &&
    (mode === "existing" ||
      (topic.trim().length >= 3 &&
        !!chosenDesign &&
        !!prepareAt &&
        !!providerInfo?.available &&
        !!model &&
        !!effort)) &&
    (!record || !!recordAt) &&
    (!publish ||
      (record &&
        !!publishAt &&
        targets.length > 0 &&
        targets.every((target) => formats.includes(target.format)))) &&
    (mode === "existing" ||
      (!!ideaReview && ideaReview.fingerprint === ideaFingerprint && !!ideaReview.preparation));
  const submit = async () => {
    if (!valid || busy) return;
    setBusy(true);
    setError("");
    try {
      for (const id of choices) {
        if (saved.includes(id)) continue;
        const payload = {
          ...(mode === "existing"
            ? { video_id: id }
            : {
                preparation: {
                  category_path: category,
                  design: chosenDesign.designId,
                  ...(chosenDesign.designId === "cara-a-cara" ? { character_id: character } : {}),
                  topic: topic.trim(),
                  description: description.trim(),
                  agent: provider,
                  minutes,
                  short_test: shortTest,
                },
                editorial_mode: "mcp_cli" as const,
                agent_model: model,
                reasoning_effort: effort,
                generate_images: generateImages && !!canGenerateImages,
                editions: allEditions && supportsEditions ? ("all_supported" as const) : undefined,
                prepare_at: boliviaInstant(prepareAt),
              }),
          ...(record ? { record_at: boliviaInstant(recordAt) } : {}),
          ...(publish ? { publish_at: boliviaInstant(publishAt) } : {}),
          timezone: "America/La_Paz",
          formats: record || formats.length ? formats : ["9x16"],
          targets: publish ? targets : [],
          privacy,
          grace_minutes: publish && grace !== "" ? Number(grace) : null,
        };
        const fingerprint = JSON.stringify(payload);
        let requestId = attempts.current.get(fingerprint);
        if (!requestId) {
          requestId = `web-${Date.now()}-${Math.random().toString(36).slice(2)}`;
          attempts.current.set(fingerprint, requestId);
        }
        await createWorkflow({ ...payload, request_id: requestId });
        setSaved((current) => [...current, id]);
      }
      await client.invalidateQueries({ queryKey: ["scheduleWorkflows"] });
      await client.invalidateQueries({ queryKey: ["plannerItems"] });
      toast.success(t("saved", { count: choices.length }));
      onClose();
    } catch (e) {
      setError(e instanceof Error ? e.message : t("error"));
    } finally {
      setBusy(false);
    }
  };
  return (
    <Dialog open onOpenChange={(open) => !open && !busy && onClose()}>
      <DialogContent className="max-h-[92dvh] overflow-y-auto rounded-3xl bg-nb-surface p-6 text-nb-ink sm:max-w-[780px] sm:p-8">
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2 text-2xl font-bold">
            <CalendarPlus size={24} />
            {t("title")}
          </DialogTitle>
          <DialogDescription>{t("description")}</DialogDescription>
        </DialogHeader>
        <div className="grid grid-cols-2 gap-2 rounded-2xl bg-stone-100 p-1">
          {(["existing", "new"] as const).map((value) => (
            <button
              type="button"
              key={value}
              aria-pressed={mode === value}
              disabled={busy}
              onClick={() => {
                setMode(value);
                setSaved([]);
              }}
              className={cn(
                "rounded-xl px-3 py-3 text-sm font-semibold",
                mode === value && "bg-white shadow-sm",
              )}
            >
              {t(value)}
            </button>
          ))}
        </div>
        <fieldset disabled={busy} className="space-y-5 disabled:opacity-70">
          <label className="block space-y-1.5 text-xs font-semibold">
            {t("category")}
            <select
              className={FIELD}
              value={category}
              onChange={(e) => {
                setCategory(e.target.value);
                setSelected([]);
              }}
            >
              {categoryOptions.map((c) => (
                <option key={c.path} value={c.path}>
                  {c.displayName}
                </option>
              ))}
            </select>
          </label>
          {mode === "existing" ? (
            <div className="space-y-2">
              <p className="text-xs text-stone-500">{t("selectHint")}</p>
              {videosLoading && (
                <p role="status" className="text-sm">
                  {t("loading")}
                </p>
              )}
              {videosError && (
                <p role="alert" className="text-sm text-red-700">
                  {t("loadError")}
                </p>
              )}
              {!videosLoading && !videosError && !ready.length && (
                <p className="text-sm">{t("empty")}</p>
              )}
              <div className="max-h-52 space-y-2 overflow-y-auto">
                {ready.map((video) => (
                  <label
                    key={video.videoId}
                    className="flex cursor-pointer items-center gap-3 rounded-xl border border-nb-line bg-white/60 px-3 py-3"
                  >
                    <input
                      type="checkbox"
                      checked={selected.includes(video.videoId)}
                      onChange={(e) =>
                        setSelected((value) =>
                          e.target.checked
                            ? [...value, video.videoId]
                            : value.filter((id) => id !== video.videoId),
                        )
                      }
                    />
                    <span className="min-w-0">
                      <span className="block text-sm font-semibold">
                        {video.youtubeTitle || video.title}
                      </span>
                      <span className="text-xs text-stone-500">
                        {video.designName} ·{" "}
                        {video.durationSeconds ? `${Math.round(video.durationSeconds)} s` : "—"}
                      </span>
                    </span>
                  </label>
                ))}
              </div>
            </div>
          ) : (
            <div className="space-y-4">
              <div className="grid gap-3 sm:grid-cols-2">
                <label className="block space-y-1.5 text-xs font-semibold">
                  {t("provider")}
                  <select
                    className={FIELD}
                    value={provider}
                    onChange={(e) => {
                      setProvider(e.target.value);
                      setModel("");
                      setGenerateImages(false);
                      setEffort("");
                    }}
                  >
                    {(capabilities.data?.agents ?? []).map((agent) => (
                      <option
                        key={agent.provider}
                        value={agent.provider}
                        disabled={!agent.available}
                      >
                        {agent.provider}
                        {agent.available ? "" : ` · ${t("unavailable")}`}
                      </option>
                    ))}
                  </select>
                </label>
                <label className="block space-y-1.5 text-xs font-semibold">
                  {t("model")}
                  <select
                    className={FIELD}
                    value={model}
                    onChange={(e) => setModel(e.target.value)}
                  >
                    <option value="">{t("chooseModel")}</option>
                    {(providerInfo?.models ?? []).map((name) => (
                      <option key={name} value={name}>
                        {name}
                      </option>
                    ))}
                  </select>
                </label>
                <label className="block space-y-1.5 text-xs font-semibold">
                  {t("effort")}
                  <select
                    className={FIELD}
                    value={effort}
                    onChange={(e) => setEffort(e.target.value)}
                  >
                    <option value="">{t("chooseEffort")}</option>
                    {(providerInfo?.reasoning_efforts ?? []).map((value) => (
                      <option key={value} value={value}>
                        {value}
                      </option>
                    ))}
                  </select>
                </label>
                <label className="flex items-center gap-2 text-xs">
                  <input
                    type="checkbox"
                    checked={generateImages && !!canGenerateImages}
                    disabled={!canGenerateImages}
                    onChange={(e) => setGenerateImages(e.target.checked)}
                  />
                  {t("generateImages")}
                </label>
              </div>
              {supportsEditions && (
                <label className="flex items-center gap-2 text-xs">
                  <input
                    type="checkbox"
                    checked={allEditions}
                    onChange={(e) => setAllEditions(e.target.checked)}
                  />
                  {editorialText("allEditions")}
                </label>
              )}
              {capabilities.isError && (
                <p role="alert" className="text-xs text-red-700">
                  {t("capabilitiesError")}
                </p>
              )}
              {providerInfo && !providerInfo.available && (
                <p role="alert" className="text-xs text-amber-800">
                  {providerInfo.reason || t("unavailable")}
                </p>
              )}
              <label className="block space-y-1.5 text-xs font-semibold">
                {t("topic")}
                <input
                  className={FIELD}
                  value={topic}
                  onChange={(e) => setTopic(e.target.value)}
                  maxLength={300}
                  placeholder={t("topicPlaceholder")}
                />
              </label>
              <label className="block space-y-1.5 text-xs font-semibold">
                {t("brief")}
                <textarea
                  className={FIELD}
                  rows={3}
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  maxLength={2000}
                  placeholder={t("briefPlaceholder")}
                />
              </label>
              <div className="grid gap-3 sm:grid-cols-2">
                <label className="block space-y-1.5 text-xs font-semibold">
                  {t("design")}
                  <select
                    className={FIELD}
                    value={chosenDesign?.designId ?? ""}
                    onChange={(e) => setDesign(e.target.value)}
                  >
                    {groups.map((group) => (
                      <optgroup key={group.categoryPath} label={group.categoryName}>
                        {group.designs.map((d) => (
                          <option key={d.designId} value={d.designId}>
                            {d.name}
                          </option>
                        ))}
                      </optgroup>
                    ))}
                  </select>
                </label>
                <label className="block space-y-1.5 text-xs font-semibold">
                  {t("minutes")}
                  <input
                    type="number"
                    min={shortTest ? 1 : 5}
                    max={shortTest ? 2 : 30}
                    step={shortTest ? 0.5 : 1}
                    className={FIELD}
                    value={minutes}
                    onChange={(e) => setMinutes(Number(e.target.value))}
                  />
                </label>
              </div>
              {chosenDesign?.designId === "cara-a-cara" && (
                <label className="block space-y-1.5 text-xs font-semibold">
                  {t("character")}
                  <select
                    value={character}
                    onChange={(e) => setCharacter(e.target.value)}
                    className={FIELD}
                  >
                    {characters.data?.map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.name}
                      </option>
                    ))}
                  </select>
                </label>
              )}
            </div>
          )}
          <div className="space-y-3 rounded-2xl border border-nb-line bg-white/50 p-4">
            <p className="text-xs font-semibold text-nb-green-dark">{t("zone")}</p>
            {mode === "new" && (
              <label className="block space-y-2 text-sm font-semibold">
                <span className="flex items-center gap-2">
                  <Sparkles size={16} />
                  {t("prepareAt")}
                </span>
                <input
                  aria-label={t("prepareAt")}
                  type="datetime-local"
                  value={prepareAt}
                  onChange={(e) => setPrepareAt(e.target.value)}
                  className={FIELD}
                />
              </label>
            )}
            <label className="flex items-center gap-2 text-sm font-semibold">
              <input
                type="checkbox"
                checked={record}
                onChange={(e) => {
                  setRecord(e.target.checked);
                  if (!e.target.checked) setPublish(false);
                }}
              />
              <Film size={16} />
              {t("record")}
            </label>
            {record && (
              <div className="space-y-2">
                <input
                  aria-label={t("recordAt")}
                  type="datetime-local"
                  value={recordAt}
                  onChange={(e) => setRecordAt(e.target.value)}
                  className={FIELD}
                />
                <p className="text-xs leading-relaxed text-stone-500">{t("recordHint")}</p>
                <div className="flex gap-4">
                  {["9x16", "16x9"].map((fmt) => (
                    <label key={fmt} className="flex items-center gap-2 text-xs">
                      <input
                        type="checkbox"
                        checked={formats.includes(fmt)}
                        onChange={(e) =>
                          setFormats((current) =>
                            e.target.checked ? [...current, fmt] : current.filter((f) => f !== fmt),
                          )
                        }
                      />
                      {fmt === "9x16" ? t("vertical") : t("horizontal")}
                    </label>
                  ))}
                </div>
              </div>
            )}
            <label className="flex items-center gap-2 text-sm font-semibold">
              <input
                type="checkbox"
                checked={publish}
                disabled={!record}
                onChange={(e) => setPublish(e.target.checked)}
              />
              <Upload size={16} />
              {t("publish")}
            </label>
            {publish && (
              <div className="space-y-2">
                <input
                  aria-label={t("publishAt")}
                  type="datetime-local"
                  value={publishAt}
                  onChange={(e) => setPublishAt(e.target.value)}
                  className={FIELD}
                />
                <p className="rounded-xl bg-amber-50 p-3 text-xs leading-relaxed text-amber-900">
                  {t("channelsRequired")}
                </p>
              </div>
            )}
            {mode === "new" && !record && (
              <p className="text-xs text-stone-600">{t("prepareOnly")}</p>
            )}
          </div>
          {publish && (
            <div className="space-y-3 rounded-2xl border border-nb-line bg-white/50 p-4">
              <p className="text-sm font-semibold">{t("chooseChannels")}</p>
              {capabilities.isLoading && <p>{t("loading")}</p>}
              {capabilities.isError && <p role="alert">{t("capabilitiesError")}</p>}
              {capabilities.data?.accounts.map((account) => {
                const current = targets.find(
                  (v) =>
                    v.platform === account.platform && v.account_alias === account.account_alias,
                );
                return (
                  <div
                    key={`${account.platform}:${account.account_alias}`}
                    className="rounded-xl border border-nb-line p-3"
                  >
                    <label className="flex gap-2 text-sm">
                      <input
                        type="checkbox"
                        checked={!!current}
                        disabled={account.status !== "active"}
                        onChange={(e) =>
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
                          )
                        }
                      />
                      {account.display_name} · {account.platform}{" "}
                      {account.status !== "active" && t("unavailable")}
                    </label>
                    {current && (
                      <select
                        aria-label={`${t("format")} ${account.display_name}`}
                        className={FIELD}
                        value={current.format}
                        onChange={(e) =>
                          setTargets((v) =>
                            v.map((x) => (x === current ? { ...x, format: e.target.value } : x)),
                          )
                        }
                      >
                        {formats.map((f) => (
                          <option key={f} value={f}>
                            {f}
                          </option>
                        ))}
                      </select>
                    )}
                    {current && account.platform === "youtube" && (
                      <select
                        aria-label={`${t("privacy")} ${account.display_name}`}
                        className={FIELD}
                        value={current.privacy ?? privacy}
                        onChange={(e) =>
                          setTargets((v) =>
                            v.map((x) => (x === current ? { ...x, privacy: e.target.value } : x)),
                          )
                        }
                      >
                        {["private", "unlisted", "public"].map((value) => (
                          <option key={value} value={value}>
                            {t(`privacyOptions.${value}`)}
                          </option>
                        ))}
                      </select>
                    )}
                  </div>
                );
              })}
              <label className="block text-xs font-semibold">
                {t("grace")}
                <input
                  type="number"
                  min="0"
                  max="10080"
                  className={FIELD}
                  value={grace}
                  onChange={(e) => setGrace(e.target.value)}
                />
              </label>
            </div>
          )}
          {publish && (
            <label className="block space-y-1.5 text-xs font-semibold">
              {t("privacy")}
              <select
                value={privacy}
                onChange={(e) => setPrivacy(e.target.value)}
                className={FIELD}
              >
                {["private", "unlisted", "public"].map((value) => (
                  <option key={value} value={value}>
                    {t(`privacyOptions.${value}`)}
                  </option>
                ))}
              </select>
            </label>
          )}
        </fieldset>
        {mode === "new" && (
          <div className="rounded-2xl border border-nb-line bg-white/60 p-4">
            <button
              type="button"
              className="rounded-full border border-nb-line px-4 py-2 text-sm"
              disabled={busy || topic.trim().length < 3 || !chosenDesign}
              onClick={async () => {
                setBusy(true);
                setError("");
                try {
                  const value = await httpClient<{
                    preparation: { topic: string; category_path: string; design: string } | null;
                    issues: string[];
                  }>("/api/v1/schedule/requests/preview", {
                    method: "POST",
                    body: JSON.parse(ideaFingerprint),
                  });
                  setIdeaReview({ ...value, fingerprint: ideaFingerprint });
                } catch (e) {
                  setError(e instanceof Error ? e.message : t("error"));
                } finally {
                  setBusy(false);
                }
              }}
            >
              {t("reviewIdea")}
            </button>
            {ideaReview?.fingerprint === ideaFingerprint && (
              <div className="mt-2 text-sm">
                {ideaReview.preparation && (
                  <p>
                    {t("interpreted")}: {ideaReview.preparation.topic} ·{" "}
                    {ideaReview.preparation.category_path} · {ideaReview.preparation.design}
                  </p>
                )}
                {ideaReview.issues.map((issue) => (
                  <p key={issue} className="text-amber-800">
                    {issue}
                  </p>
                ))}
              </div>
            )}
          </div>
        )}
        {!ordered && (
          <p role="alert" className="text-xs text-red-700">
            {t("sequenceError")}
          </p>
        )}
        {((mode === "existing" && record && Date.parse(boliviaInstant(recordAt)) < Date.now()) ||
          (mode === "new" && Date.parse(boliviaInstant(prepareAt)) < Date.now())) && (
          <p className="text-xs text-amber-900">{t("pastHint")}</p>
        )}
        {error && (
          <p role="alert" className="rounded-xl bg-red-50 p-3 text-sm text-red-700">
            {error}
          </p>
        )}
        <div className="flex items-center justify-between gap-3 border-t border-nb-line pt-4">
          <span className="text-xs text-stone-500">{t("summary", { count: choices.length })}</span>
          <button
            type="button"
            disabled={!valid || busy || (mode === "existing" && !record)}
            onClick={submit}
            className="nb-btn-pill px-5 py-3 text-sm font-semibold disabled:opacity-50"
          >
            {busy ? t("saving") : t("save")}
          </button>
        </div>
      </DialogContent>
    </Dialog>
  );
}
