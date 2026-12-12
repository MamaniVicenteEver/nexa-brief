"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import { useRef } from "react";
import { randomRequestId } from "@/features/image-posts/api/action-idempotency";
import { httpClient } from "@/infrastructure/api/http-client";

export type AgentOptions = { provider: string; model: string; effort: string };
export const EMPTY_AGENT: AgentOptions = { provider: "", model: "", effort: "" };
export type AgentCapability = {
  provider: string;
  models: string[];
  reasoning_efforts: string[];
  available: boolean;
};
type Capabilities = {
  operator: boolean;
  shared_executor: boolean;
  agents: AgentCapability[];
  video_designs: {
    id: string;
    name: string;
    mcp_cli: boolean;
    external: boolean;
    languages?: { editions: { locale: string; name: string }[] };
  }[];
  image_designs: { id: string; name: string; formats: string[]; post_types: string[] }[];
};
export type EditorialJob = {
  id?: string;
  state: "queued" | "running" | "completed" | "failed";
  stage: string;
  post_id?: string;
  revision?: string;
  error?: string;
};

const API = "/api/v1/editorial";

export function useEditorialCapabilities(category: string, enabled: boolean) {
  return useQuery({
    queryKey: ["editorial-capabilities", category],
    queryFn: ({ signal }) =>
      httpClient<Capabilities>(`${API}/capabilities?${new URLSearchParams({ category })}`, {
        signal,
      }),
    enabled: enabled && !!category,
    staleTime: 30_000,
    retry: false,
  });
}

export function useEditorialEditionPreflight(video_id: string, locale: string, enabled: boolean) {
  return useQuery({
    queryKey: ["editorial-edition-preflight", video_id, locale],
    queryFn: ({ signal }) =>
      httpClient<{
        ready: boolean;
        next_action: string;
        issues: { field: string; message: string }[];
      }>(`${API}/editions/preflight?${new URLSearchParams({ video_id, locale })}`, { signal }),
    enabled,
    retry: false,
  });
}

export function useRequestIdentity() {
  const attempt = useRef<{ input: string; requestId: string } | undefined>(undefined);
  return {
    forInput: (data: unknown) => {
      const input = JSON.stringify(data);
      if (attempt.current?.input !== input) {
        attempt.current = { input, requestId: randomRequestId() };
      }
      return attempt.current.requestId;
    },
    reset: () => {
      attempt.current = undefined;
    },
  };
}

export function useEditorialJob(
  path: "editions" | "images",
  subject: string,
  enabled: boolean,
  locale = "",
) {
  const identity = useRequestIdentity();
  const create = useMutation({
    mutationFn: (body: { agent: AgentOptions } & Record<string, unknown>) =>
      httpClient<EditorialJob>(`${API}/${path}`, {
        method: "POST",
        body: { ...body, request_id: identity.forInput(body) },
      }),
  });
  const kind = path === "editions" ? "edition" : "image";
  const active = useQuery({
    queryKey: ["editorial-active", kind, subject, locale],
    queryFn: ({ signal }) =>
      httpClient<EditorialJob | null>(
        `${API}/jobs?${new URLSearchParams({ kind, subject, locale })}`,
        { signal },
      ),
    enabled: enabled && !create.data,
    retry: false,
  });
  const id = create.data?.id ?? active.data?.id;
  const poll = useQuery({
    queryKey: ["editorial-job", id],
    queryFn: ({ signal }) =>
      httpClient<EditorialJob>(`${API}/jobs/${encodeURIComponent(id ?? "")}`, { signal }),
    enabled: enabled && !!id,
    retry: false,
    refetchInterval: (q) =>
      !q.state.error && (!q.state.data || activeEditorial(q.state.data)) ? 4000 : false,
  });
  return {
    create,
    job: poll.data ?? create.data ?? active.data ?? undefined,
    poll,
    retry: identity.reset,
    reset: () => {
      identity.reset();
      create.reset();
      void active.refetch();
    },
  };
}

export const activeEditorial = (job?: EditorialJob) =>
  job?.state === "queued" || job?.state === "running";

export function validAgent(value: AgentOptions, agents: AgentCapability[]) {
  return agents.some(
    (a) =>
      a.available &&
      a.provider === value.provider &&
      a.models.includes(value.model) &&
      a.reasoning_efforts.includes(value.effort),
  );
}

export function useEditionHandoff() {
  return useMutation({
    mutationFn: (body: { video_id: string; locale: string }) =>
      httpClient<{ code: string; expires_at: string }>(`${API}/editions/handoff`, {
        method: "POST",
        body,
      }),
  });
}
