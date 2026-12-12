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
import { PublishNowDialog } from "./PublishNowDialog";
import { LanguagePublicationPanel } from "./LanguagePublicationPanel";
import { boliviaInstant, boliviaLocal } from "../api/workflow-service";

type Account = {
  platform: string;
  account_alias: string;
  display_name: string;
  status: string;
};
type Target = { platform: string; account_alias: string; format: string; privacy?: string };
type PublicationInput = {
  request_id: string;
  job_id: string;
  publish_at: string;
  timezone: string;
  targets: Target[];
  privacy: string;
  grace_minutes: number | null;
};
const FIELD = "rounded-xl border border-nb-line bg-white px-3 py-2 text-sm";
export function PublicationPlanner({ onClose, inline = false }: { onClose: () => void; inline?: boolean }) {
  const t = useTranslations("schedule.publicationPlanner");
  const client = useQueryClient();
  const language = useTranslations("schedule.language");
  const [byLanguage, setByLanguage] = useState(false);
  const [job, setJob] = useState("");
  const [category, setCategory] = useState("");
  const [jobOffset, setJobOffset] = useState(0);
  const [jobLabel, setJobLabel] = useState("");
  const [grace, setGrace] = useState("");
  const [at, setAt] = useState(() => boliviaLocal(Date.now() + 86400000));
  const [targets, setTargets] = useState<Target[]>([]);
  const [privacy, setPrivacy] = useState("private");
  const [review, setReview] = useState<{
    result: { eligible: boolean; reasons: string[]; title?: string };
    fingerprint: string;
  } | null>(null);
  const [error, setError] = useState("");
  const attempt = useRef<{ fingerprint: string; id: string } | null>(null);
  const jobs = useQuery({
    queryKey: ["schedulePublishJobs", category, jobOffset],
    queryFn: ({ signal }) =>
      httpClient<{
        candidates: {
          job_id: string;
          title: string;
          video_id: string;
          eligible: boolean;
          reason: string | null;
        }[];
        total: number;
      }>(`/api/v1/schedule/publication-candidates?offset=${jobOffset}&limit=50&pending_only=true&category=${encodeURIComponent(category)}`, { signal }),
  });
  const capabilities = useQuery({
    queryKey: ["scheduleCapabilities"],
    queryFn: ({ signal }) =>
      httpClient<{ accounts: Account[] }>("/api/v1/schedule/capabilities", {
        signal,
      }),
  });
  const payload = () => ({
    job_id: job.trim(),
    publish_at: boliviaInstant(at),
    timezone: "America/La_Paz",
    targets,
    privacy,
    grace_minutes: grace === "" ? null : Number(grace),
  });
  const input = (): PublicationInput => {
    const body = payload();
    const fingerprint = JSON.stringify(body);
    if (attempt.current?.fingerprint !== fingerprint)
      attempt.current = { fingerprint, id: newScheduleRequestId() };
    return { ...body, request_id: attempt.current.id };
  };
  const preview = useMutation({
    mutationFn: (body: PublicationInput) =>
      httpClient<{ eligible: boolean; reasons: string[]; title?: string }>(
        "/api/v1/schedule/publications/preview",
        { method: "POST", body },
      ),
    onSuccess: (result, body) => {
      const { request_id: _, ...rest } = body;
      setReview({ result, fingerprint: JSON.stringify(rest) });
      setError("");
    },
    onError: (e) => setError(e instanceof Error ? e.message : t("error")),
  });
  const save = useMutation({
    mutationFn: (body: PublicationInput) =>
      httpClient("/api/v1/schedule/publications", {
        method: "POST",
        body,
        timeoutMs: 30000,
      }),
    onSuccess: async () => {
      await Promise.all([client.invalidateQueries({ queryKey: ["scheduleAgenda"] }),
                         client.invalidateQueries({ queryKey: categoryReadinessKey }),
                         client.invalidateQueries({ queryKey: ["schedulePublishJobs"] })]);
      onClose();
    },
    onError: (e) => setError(e instanceof Error ? e.message : t("error")),
  });
  const content = byLanguage && job ? (
    <LanguagePublicationPanel jobId={job} onClose={() => setByLanguage(false)} />
  ) : (
    <>
      <CategoryReadinessRow mode="ready_publish" category={category} onSelect={(value) => {
        setCategory(value);
        setJobOffset(0);
        setJob("");
        setJobLabel("");
        setReview(null);
      }} />
      <label className="text-sm font-semibold">
        {t("job")}
        <select
          className={`${FIELD} mt-1 block w-full`}
          value={job}
          onChange={(e) => {
            setJob(e.target.value);
            setJobLabel(
              jobs.data?.candidates.find((j) => j.job_id === e.target.value)?.title ?? "",
            );
            setReview(null);
          }}
        >
          <option value="">{t("chooseJob")}</option>
          {job && !jobs.data?.candidates.some((j) => j.job_id === job) && (
            <option value={job}>{jobLabel}</option>
          )}
          {jobs.data?.candidates.map((j) => (
            <option key={j.job_id} value={j.job_id} disabled={!j.eligible}>
              {j.title || j.video_id}
              {j.reason ? ` · ${j.reason}` : ""}
            </option>
          ))}
        </select>
        {jobs.isError && <span role="alert">{t("loadError")}</span>}
        <span className="mt-2 flex gap-2">
          <button
            type="button"
            className={FIELD}
            disabled={jobOffset === 0}
            onClick={() => setJobOffset(Math.max(0, jobOffset - 50))}
          >
            {t("previous")}
          </button>
          <button
            type="button"
            className={FIELD}
            disabled={jobOffset + (jobs.data?.candidates.length ?? 0) >= (jobs.data?.total ?? 0)}
            onClick={() => setJobOffset(jobOffset + (jobs.data?.candidates.length ?? 0))}
          >
            {t("next")}
          </button>
        </span>
      </label>
      {job && (
        <div className="flex flex-wrap gap-2">
          <PublishNowDialog jobId={job} jobTitle={jobLabel}>
            <button type="button" className="sc-btn">{t("accountOptions")}</button>
          </PublishNowDialog>
          <button type="button" className="sc-btn" onClick={() => setByLanguage(true)}>
            {language("plan")}
          </button>
        </div>
      )}

      <label className="text-sm font-semibold">
        {t("at")}
        <input
          type="datetime-local"
          className={`${FIELD} mt-1 block w-full`}
          value={at}
          onChange={(e) => {
            setAt(e.target.value);
            setReview(null);
          }}
        />
      </label>
      <label className="text-sm font-semibold">
        {t("privacy")}
        <select
          className={`${FIELD} mt-1 block w-full`}
          value={privacy}
          onChange={(e) => {
            setPrivacy(e.target.value);
            setReview(null);
          }}
        >
          {["private", "unlisted", "public"].map((x) => (
            <option key={x} value={x}>
              {t(`privacyOptions.${x}`)}
            </option>
          ))}
        </select>
      </label>
      <label className="text-sm font-semibold">
        {t("grace")}
        <input
          type="number"
          min="0"
          className={`${FIELD} mt-1 block w-full`}
          value={grace}
          onChange={(e) => {
            setGrace(e.target.value);
            setReview(null);
          }}
        />
      </label>
      <fieldset>
        <legend className="font-semibold">{t("accounts")}</legend>
        {capabilities.isLoading && <p>{t("loading")}</p>}
        {capabilities.isError && <p role="alert">{t("loadError")}</p>}
        {capabilities.data?.accounts.length === 0 && <p>{t("empty")}</p>}
        <div className="mt-2 space-y-2">
          {capabilities.data?.accounts.map((account) => {
            const current = targets.find(
              (v) => v.platform === account.platform && v.account_alias === account.account_alias,
            );
            return (
              <div
                key={`${account.platform}:${account.account_alias}`}
                className="rounded-xl border border-nb-line p-3"
              >
                <label className="flex gap-2 text-sm">
                  <input
                    type="checkbox"
                    disabled={account.status !== "active"}
                    checked={!!current}
                    onChange={(e) => {
                      setTargets((values) =>
                        e.target.checked
                          ? [
                              ...values,
                              {
                                platform: account.platform,
                                account_alias: account.account_alias,
                                format: "9x16",
                              },
                            ]
                          : values.filter((v) => v !== current),
                      );
                      setReview(null);
                    }}
                  />
                  {account.display_name} · {account.platform}{" "}
                  {account.status !== "active" && `· ${t("unavailable")}`}
                </label>
                {current && (
                  <select
                    aria-label={`${t("format")} ${account.display_name}`}
                    className={`${FIELD} mt-2`}
                    value={current.format}
                    onChange={(e) => {
                      setTargets((values) =>
                        values.map((v) => (v === current ? { ...v, format: e.target.value } : v)),
                      );
                      setReview(null);
                    }}
                  >
                    {["9x16", "16x9"].map((x) => (
                      <option key={x}>{x}</option>
                    ))}
                  </select>
                )}
                {current && account.platform === "youtube" && (
                  <select
                    aria-label={`${t("privacy")} ${account.display_name}`}
                    className={`${FIELD} mt-2`}
                    value={current.privacy ?? privacy}
                    onChange={(e) => {
                      setTargets((values) =>
                        values.map((v) =>
                          v === current ? { ...v, privacy: e.target.value } : v,
                        ),
                      );
                      setReview(null);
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
        </div>
      </fieldset>
      {review && (
        <div className="rounded-xl bg-white p-3">
          <p className="font-semibold">{t("review")}</p>
          <p>
            {review.result.title || job} · {at}
          </p>
          <p>
            {targets.map((v) => `${v.platform} · ${v.account_alias} · ${v.format}`).join(", ")}
          </p>
          <p>{t(`privacyOptions.${privacy}`)}</p>
          {review.result.reasons.map((reason) => (
            <p key={reason} className="text-amber-800">
              {reason}
            </p>
          ))}
        </div>
      )}
      {error && (
        <p role="alert" className="text-red-700">
          {error}
        </p>
      )}
      <div className="flex justify-end gap-2">
        <button type="button" className={FIELD} onClick={onClose}>
          {t("cancel")}
        </button>
        <button
          type="button"
          className="nb-btn-pill px-4 py-2 text-sm"
          disabled={!job.trim() || !at || !targets.length || preview.isPending}
          onClick={() => preview.mutate(input())}
        >
          {t("preview")}
        </button>
        <button
          type="button"
          className="nb-btn-pill px-4 py-2 text-sm disabled:opacity-50"
          disabled={
            !review ||
            !review.result.eligible ||
            review.fingerprint !== JSON.stringify(payload()) ||
            save.isPending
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
      <DialogContent className="max-h-[92dvh] overflow-y-auto rounded-3xl bg-nb-surface p-6 sm:max-w-[700px]">
        <DialogHeader>
          <DialogTitle>{t("title")}</DialogTitle>
          <DialogDescription>{t("description")}</DialogDescription>
        </DialogHeader>
        {content}
      </DialogContent>
    </Dialog>
  );
}
