"use client";

import { useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { useEffect, useState } from "react";
import { AgentFields } from "./AgentFields";
import {
  activeEditorial,
  EMPTY_AGENT,
  useEditionHandoff,
  useEditorialCapabilities,
  useEditorialEditionPreflight,
  useEditorialJob,
  validAgent,
} from "./client";

export function EditionRequest({
  category,
  videoId,
  locale,
  initiallyOpen = false,
}: {
  category: string;
  videoId: string;
  locale: string;
  initiallyOpen?: boolean;
}) {
  const t = useTranslations("editorial");
  const [open, setOpen] = useState(initiallyOpen);
  const [agent, setAgent] = useState(EMPTY_AGENT);
  const caps = useEditorialCapabilities(category, open);
  const agents = caps.data?.agents ?? [];
  const executorAvailable = caps.data?.shared_executor && agents.some((agent) => agent.available);
  const handoff = useEditionHandoff();
  const check = useEditorialEditionPreflight(videoId, locale, open && caps.data?.operator === true);
  const { create, job, poll, retry } = useEditorialJob(
    "editions",
    videoId,
    open && caps.data?.operator === true,
    locale,
  );
  const queryClient = useQueryClient();
  const canSubmit = check.data?.ready && ["create", "resume"].includes(check.data.next_action);
  const accepted = job?.state === "completed";
  useEffect(() => {
    if (!accepted) return;
    void queryClient.invalidateQueries({ queryKey: ["explainer-localizations", videoId] });
    void queryClient.invalidateQueries({ queryKey: ["explainer-localization-preflight", videoId] });
  }, [accepted, queryClient, videoId]);

  return (
    <div className="mt-3 space-y-2 text-sm">
      {!open && (
        <button type="button" className="underline" onClick={() => setOpen(true)}>
          {t("edition")}
        </button>
      )}
      {open && (
        <>
          {caps.isPending && <p>{t("loading")}</p>}
          {caps.isError && (
            <button type="button" onClick={() => void caps.refetch()}>
              {t("checkError")} {t("tryAgain")}
            </button>
          )}
          {caps.data && (!caps.data.operator || !executorAvailable) && <p>{t("unavailable")}</p>}
          {check.isError && (
            <button type="button" onClick={() => void check.refetch()}>
              {t("checkError")} {t("tryAgain")}
            </button>
          )}
          {check.data?.issues.map((issue) => (
            <p key={issue.field + issue.message}>{issue.message}</p>
          ))}
          {(create.isPending || activeEditorial(job)) && <p role="status">{t("working")}</p>}
          {poll.isError && (
            <button type="button" onClick={() => void poll.refetch()}>
              {t("tryAgain")}
            </button>
          )}
          {locale === "zh-both" && check.data?.next_action === "ready" && !accepted && (
            <p role="status">{t("chinesePairAvailable")}</p>
          )}
          {accepted && <p role="status">{t("editionDelivered")}</p>}
          {job?.error && <p role="alert">{job.error}</p>}
          {create.error && <p role="alert">{create.error.message}</p>}
          {executorAvailable && canSubmit && !accepted && !activeEditorial(job) && (
            <fieldset disabled={create.isPending} className="space-y-2">
              <AgentFields agents={agents} value={agent} onChange={setAgent} />
              <button
                type="button"
                disabled={!validAgent(agent, agents)}
                className="rounded-full bg-white px-4 py-2 text-black disabled:opacity-50"
                onClick={() => {
                  if (job?.state === "failed") retry();
                  create.mutate({ agent, video_id: videoId, locale });
                }}
              >
                {t("create")}
              </button>
            </fieldset>
          )}
          {canSubmit && !accepted && !activeEditorial(job) && (
            <div className="space-y-2">
              <button
                type="button"
                className="underline"
                disabled={handoff.isPending || create.isPending}
                onClick={() => handoff.mutate({ video_id: videoId, locale })}
              >
                {t("handoff")}
              </button>
              {handoff.error && <p role="alert">{handoff.error.message}</p>}
              {handoff.data && (
                <label className="block text-xs">
                  {t("handoffInstruction")}
                  <input
                    className="mt-1 w-full rounded bg-white p-2 text-black"
                    readOnly
                    value={t("handoffPrompt", { code: handoff.data.code })}
                    onFocus={(event) => event.currentTarget.select()}
                  />
                </label>
              )}
            </div>
          )}
        </>
      )}
    </div>
  );
}
