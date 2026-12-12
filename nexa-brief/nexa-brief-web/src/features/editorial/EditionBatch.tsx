"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { useEffect, useState } from "react";
import { httpClient } from "@/infrastructure/api/http-client";
import { AgentFields } from "./AgentFields";
import { EMPTY_AGENT, useEditorialCapabilities, useRequestIdentity, validAgent } from "./client";

type EditionBatchStatus = {
  id: string;
  state: "queued" | "running" | "completed" | "failed";
  stage: string;
  editions?: { locale: string; state: string; reason?: string }[];
  error?: string;
};

const API = "/api/v1/editorial/edition-batches";

export function EditionBatch({
  videoId,
  category,
  locales,
}: {
  videoId: string;
  category: string;
  locales: { locale: string; name: string }[];
}) {
  const t = useTranslations("editorial");
  const [agent, setAgent] = useState(EMPTY_AGENT);
  const identity = useRequestIdentity();
  const queryClient = useQueryClient();
  const caps = useEditorialCapabilities(category, true);
  const agents = caps.data?.agents ?? [];
  const queryKey = ["edition-batch", videoId];
  const batch = useQuery({
    queryKey,
    queryFn: ({ signal }) =>
      httpClient<EditionBatchStatus | null>(
        `${API}?${new URLSearchParams({ video_id: videoId })}`,
        {
          signal,
        },
      ),
    enabled: caps.data?.operator === true,
    refetchInterval: (q) =>
      ["queued", "running"].includes(q.state.data?.state ?? "") ? 4000 : false,
  });
  const create = useMutation({
    mutationFn: () => {
      const body = { video_id: videoId, locale: "all_supported", agent };
      return httpClient<EditionBatchStatus>(API, {
        method: "POST",
        body: { ...body, request_id: identity.forInput(body) },
      });
    },
    onSuccess: (data) => queryClient.setQueryData(queryKey, data),
  });
  const terminal = batch.data?.state === "completed" || batch.data?.state === "failed";
  useEffect(() => {
    if (terminal) {
      void queryClient.invalidateQueries({ queryKey: ["explainer-localizations", videoId] });
    }
  }, [terminal, queryClient, videoId]);

  return (
    <section className="mx-auto max-w-md space-y-3 px-4 py-2 text-sm">
      <p>{t("allEditionsDescription")}</p>
      {caps.isPending || (batch.isFetching && !batch.data) ? <p>{t("loading")}</p> : null}
      {caps.isError || batch.isError ? <p role="alert">{t("checkError")}</p> : null}
      {batch.data ? (
        <>
          <p role="status">{t(`batchStates.${batch.data.state}`)}</p>
          <ul className="space-y-1">
            {batch.data.editions?.map((edition) => (
              <li key={edition.locale}>
                {locales.find((locale) => locale.locale === edition.locale)?.name ?? edition.locale}
                {" · "}
                {t(`editionStates.${edition.state}`)}
                {edition.reason && <p>{edition.reason}</p>}
              </li>
            ))}
          </ul>
          {batch.data.error && <p role="alert">{batch.data.error}</p>}
        </>
      ) : caps.data?.operator && caps.data.shared_executor ? (
        <fieldset className="space-y-2" disabled={create.isPending || batch.isPending}>
          <AgentFields agents={agents} value={agent} onChange={setAgent} />
          <button
            type="button"
            onClick={() => create.mutate()}
            disabled={!validAgent(agent, agents)}
            className="rounded-full bg-white px-4 py-2 text-black disabled:opacity-50"
          >
            {t("allEditions")}
          </button>
        </fieldset>
      ) : caps.data ? (
        <p>{t("unavailable")}</p>
      ) : null}
      {create.error && <p role="alert">{create.error.message}</p>}
    </section>
  );
}
