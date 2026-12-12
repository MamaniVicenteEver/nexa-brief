import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef } from "react";
import { httpClient } from "@/infrastructure/api/http-client";
import {
  captureThumbnails,
  chooseThumbnail,
  clearProductionHistory,
  createProduction,
  type EditionRequest,
  generateBrief,
  generatePublishTexts,
  getCategoryDesigns,
  getDesignGroups,
  getExplainerJobs,
  getExplainerOptions,
  getExplainerVideoCounts,
  getExplainerVideos,
  getProduction,
  getProductions,
  recordExplainerVideo,
  resumeProduction,
} from "../api/explainer-service";
import { useRecordingTrayStore } from "../store/recording-tray-store";
import {
  ACTIVE_JOB_STATES,
  ACTIVE_PRODUCTION_STATES,
  type BriefInput,
  type CreateProductionInput,
  type ExplainerJob,
  type ExplainerVideo,
  type Production,
  type RecordExplainerInput,
  type TextProvider,
  type ThumbnailOptionId,
} from "../types";

const POLL_MS = 5_000;
const RECORDING_POLL_MS = 3_000;
const VIDEOS_KEY = ["explainer-videos"] as const;
const VIDEO_COUNTS_KEY = ["explainer-video-counts"] as const;

export { VIDEOS_KEY as EXPLAINER_VIDEOS_QUERY_KEY };

const PRODUCTIONS_KEY = ["explainer-productions"] as const;
export const RECORDING_JOBS_QUERY_KEY = ["explainer-recordings"] as const;

export function useInvalidateDeletedExplainer() {
  const queryClient = useQueryClient();
  return (videoId: string) => {
    queryClient.setQueriesData<ExplainerVideo[]>({ queryKey: VIDEOS_KEY }, (videos) =>
      videos?.filter((video) => video.videoId !== videoId),
    );
    void queryClient.invalidateQueries({ queryKey: VIDEOS_KEY });
    void queryClient.invalidateQueries({ queryKey: VIDEO_COUNTS_KEY });
    void queryClient.invalidateQueries({ queryKey: PRODUCTIONS_KEY });
    void queryClient.invalidateQueries({ queryKey: RECORDING_JOBS_QUERY_KEY });
    queryClient.removeQueries({ queryKey: ["explainer-localizations", videoId] });
  };
}

/** Sin `categoryPath` trae todos los videos; con él, solo los de esa categoría. */
export function useExplainerVideos(categoryPath?: string) {
  return useQuery({
    queryKey: [...VIDEOS_KEY, categoryPath ?? "all"],
    queryFn: ({ signal }) => getExplainerVideos(categoryPath, signal),
    // Mientras haya una grabación en curso, refresca para ver el progreso.
    refetchInterval: (query) => {
      const videos = (query.state.data ?? []) as ExplainerVideo[];
      const busy = videos.some((v) => v.lastJob && ACTIVE_JOB_STATES.includes(v.lastJob.state));
      return busy ? RECORDING_POLL_MS : false;
    },
    refetchOnWindowFocus: false,
  });
}

export function useExplainerVideoCounts() {
  return useQuery({
    queryKey: VIDEO_COUNTS_KEY,
    queryFn: ({ signal }) => getExplainerVideoCounts(signal),
    staleTime: 30_000,
    refetchOnWindowFocus: false,
  });
}

export function useRecordExplainerVideo() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: RecordExplainerInput) => recordExplainerVideo(input),
    onSuccess: (job, input) => {
      const cached = queryClient.getQueriesData<ExplainerVideo[]>({ queryKey: VIDEOS_KEY });
      const video = cached
        .flatMap(([, videos]) => videos ?? [])
        .find((item) => item.videoId === input.videoId);
      useRecordingTrayStore.getState().addRecording({
        jobId: job.jobId,
        videoId: job.videoId,
        title:
          job.title ||
          (!input.locale ? video?.youtubeTitle || video?.title : null) ||
          input.videoId,
      });
      queryClient.invalidateQueries({ queryKey: VIDEOS_KEY });
      queryClient.invalidateQueries({ queryKey: RECORDING_JOBS_QUERY_KEY });
      queryClient.invalidateQueries({ queryKey: ["explainer-localizations", input.videoId] });
    },
  });
}

/** Sondea grabaciones mientras haya alguna activa y se detiene al terminar. */
export function useExplainerRecordings() {
  const queryClient = useQueryClient();
  const query = useQuery({
    queryKey: RECORDING_JOBS_QUERY_KEY,
    queryFn: ({ signal }) => getExplainerJobs(signal),
    refetchInterval: (query) => {
      const jobs = query.state.data ?? [];
      return jobs.some((job) => ACTIVE_JOB_STATES.includes(job.state)) ? RECORDING_POLL_MS : false;
    },
    refetchOnWindowFocus: false,
  });
  const previous = useRef<Map<string, ExplainerJob["state"]>>(new Map());
  useEffect(() => {
    const jobs = query.data;
    if (!jobs) return;
    const finished = jobs.filter((job) => {
      const before = previous.current.get(job.jobId);
      return (
        before !== undefined &&
        ACTIVE_JOB_STATES.includes(before) &&
        !ACTIVE_JOB_STATES.includes(job.state)
      );
    });
    previous.current = new Map(jobs.map((job) => [job.jobId, job.state]));
    if (finished.length) {
      for (const videoId of new Set(finished.map((job) => job.videoId))) {
        queryClient.invalidateQueries({ queryKey: ["explainer-localizations", videoId] });
      }
      queryClient.invalidateQueries({ queryKey: ["jobs"] });
      queryClient.invalidateQueries({ queryKey: VIDEOS_KEY });
    }
  }, [query.data, queryClient]);
  return query;
}

export function useCaptureThumbnails() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: string | ({ videoId: string } & EditionRequest)) =>
      typeof input === "string"
        ? captureThumbnails(input, true)
        : captureThumbnails(input.videoId, true, input),
    onSuccess: (_, input) => {
      queryClient.invalidateQueries({ queryKey: VIDEOS_KEY });
      queryClient.invalidateQueries({
        queryKey: ["explainer-localizations", typeof input === "string" ? input : input.videoId],
      });
    },
  });
}

/** Prepare only the open video's missing or outdated captures; concurrent
 * panels share one request and the API also serializes work across processes. */
export function usePrepareThumbnails(video: ExplainerVideo) {
  const queryClient = useQueryClient();
  return useQuery({
    queryKey: [
      "explainer-thumbnails",
      video.videoId,
      video.thumbnails.options.map(({ option, component, params }) => ({
        option,
        component,
        params,
      })),
    ],
    queryFn: async () => {
      const thumbnails = await captureThumbnails(video.videoId, true);
      queryClient.setQueriesData<ExplainerVideo[]>({ queryKey: VIDEOS_KEY }, (current) =>
        current?.map((item) => (item.videoId === video.videoId ? { ...item, thumbnails } : item)),
      );
      return thumbnails;
    },
    enabled: video.ready && video.thumbnails.options.some((option) => !option.url),
    retry: false,
    refetchOnWindowFocus: false,
    refetchOnReconnect: false,
  });
}

export function useChooseThumbnail() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: { videoId: string; option: ThumbnailOptionId } & EditionRequest) =>
      chooseThumbnail(input.videoId, input.option, input),
    onSuccess: (_, input) => {
      queryClient.invalidateQueries({ queryKey: VIDEOS_KEY });
      queryClient.invalidateQueries({ queryKey: ["explainer-localizations", input.videoId] });
    },
  });
}

export function useGeneratePublishTexts() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: { videoId: string; provider?: TextProvider; overwrite?: boolean }) =>
      generatePublishTexts(input),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: VIDEOS_KEY }),
  });
}

export function useExplainerOptions(categoryPath?: string) {
  return useQuery({
    queryKey: ["explainer-options", categoryPath ?? "default"],
    queryFn: ({ signal }) => getExplainerOptions(categoryPath, signal),
    staleTime: 5 * 60_000,
    refetchOnWindowFocus: false,
  });
}

export function useCategoryDesigns(categoryPath: string | null) {
  return useQuery({
    queryKey: ["explainer-designs", categoryPath],
    queryFn: ({ signal }) => getCategoryDesigns(categoryPath ?? "", signal),
    enabled: Boolean(categoryPath),
    staleTime: 5 * 60_000,
    refetchOnWindowFocus: false,
  });
}

export function useDesignGroups(first: string | null) {
  return useQuery({
    queryKey: ["explainer-design-groups", first],
    queryFn: ({ signal }) => getDesignGroups(first ?? "", signal),
    enabled: Boolean(first),
    staleTime: 5 * 60_000,
    refetchOnWindowFocus: false,
  });
}

export function useGenerateBrief() {
  return useMutation({ mutationFn: (input: BriefInput) => generateBrief(input) });
}

export function useCreateProduction() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: CreateProductionInput) => createProduction(input),
    onSuccess: async () => {
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: PRODUCTIONS_KEY }),
        queryClient.invalidateQueries({ queryKey: VIDEOS_KEY }),
        queryClient.invalidateQueries({ queryKey: VIDEO_COUNTS_KEY }),
      ]);
    },
  });
}

function hasActive(productions: Production[]): boolean {
  return productions.some((p) => ACTIVE_PRODUCTION_STATES.includes(p.state));
}

/** Producciones de una categoría; refresca cada 5 s mientras alguna está en curso.
 * Cuando una producción sale de un estado activo, el video aparece (o cambia)
 * en Preparación, así que también se refrescan los videos. */
export function useProductions(categoryPath?: string) {
  const queryClient = useQueryClient();
  const query = useQuery({
    queryKey: [...PRODUCTIONS_KEY, categoryPath ?? "all"],
    queryFn: ({ signal }) => getProductions(categoryPath, signal),
    refetchInterval: (q) => (hasActive((q.state.data ?? []) as Production[]) ? POLL_MS : false),
    refetchOnWindowFocus: false,
  });

  const previous = useRef<Map<string, Production["state"]>>(new Map());
  useEffect(() => {
    const data = query.data;
    if (!data) return;
    const finished = data.some((p) => {
      const before = previous.current.get(p.productionId);
      return (
        before !== undefined &&
        before !== p.state &&
        ACTIVE_PRODUCTION_STATES.includes(before) &&
        !ACTIVE_PRODUCTION_STATES.includes(p.state)
      );
    });
    previous.current = new Map(data.map((p) => [p.productionId, p.state]));
    if (finished) {
      queryClient.invalidateQueries({ queryKey: VIDEOS_KEY });
      queryClient.invalidateQueries({ queryKey: VIDEO_COUNTS_KEY });
    }
  }, [query.data, queryClient]);

  return query;
}

/** Una producción con la cola del log (solo mientras el log está abierto). */
export function useProduction(productionId: string, enabled: boolean) {
  return useQuery({
    queryKey: [...PRODUCTIONS_KEY, "detail", productionId],
    queryFn: ({ signal }) => getProduction(productionId, signal),
    enabled,
    refetchInterval: (q) => {
      const state = (q.state.data as Production | undefined)?.state;
      return state && ACTIVE_PRODUCTION_STATES.includes(state) ? POLL_MS : false;
    },
    refetchOnWindowFocus: false,
  });
}

export function useClearProductionHistory() {
  const queryClient = useQueryClient();
  return useMutation({
    meta: { inlineError: true },
    mutationFn: ({ productionId, updatedAt }: { productionId: string; updatedAt: string }) =>
      clearProductionHistory(productionId, updatedAt),
    onSuccess: (_, { productionId }) => {
      const historyClearedAt = new Date().toISOString();
      const clear = (row: Production) =>
        row.productionId === productionId
          ? { ...row, historyClearedAt, error: null, agentReport: null, logTail: null }
          : row;
      queryClient.setQueriesData<Production[]>(
        {
          queryKey: PRODUCTIONS_KEY,
          predicate: (query) => query.queryKey[1] !== "detail",
        },
        (rows) => rows?.map(clear),
      );
      queryClient.setQueryData<Production>(
        [...PRODUCTIONS_KEY, "detail", productionId],
        (row) => row && clear(row),
      );
      void queryClient.invalidateQueries({ queryKey: PRODUCTIONS_KEY });
    },
  });
}

export function useResumeProduction() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (productionId: string) => resumeProduction(productionId),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: PRODUCTIONS_KEY }),
  });
}

export interface PublishAccount {
  selector: string;
  label: string;
  platform: string;
  group: string;
}

interface AccountDto {
  platform: string;
  alias: string;
  name: string;
  label?: string;
}

const PUBLISHABLE = ["youtube", "tiktok", "facebook", "instagram"];

export function usePublishAccounts(enabled = true) {
  return useQuery({
    queryKey: ["publish-accounts"],
    enabled,
    queryFn: async ({ signal }): Promise<PublishAccount[]> => {
      const dtos = await httpClient<AccountDto[]>("/api/v1/publish/accounts", { signal });
      return dtos
        .filter((dto) => PUBLISHABLE.includes(dto.platform))
        .map((dto) => ({
          selector: dto.platform + ":" + dto.alias,
          label: dto.platform + " · " + (dto.name || dto.alias),
          platform: dto.platform,
          group: dto.name?.trim() || dto.label?.trim() || dto.alias,
        }));
    },
    staleTime: 60_000,
  });
}
