import { withActionIdempotency } from "@/features/image-posts/api/action-idempotency";
import { requestJson } from "@/features/image-posts/api/client";
import type { ImagePostFormat } from "@/features/image-posts/types";

type ImagePlatform = "facebook" | "instagram" | "tiktok";

export type ImageAgendaState = "preparing" | "ready_render" | "rendering" | "review" | "ready" | "scheduled" | "publishing" | "published" | "attention" | "cancelled";
export type ImageAgendaDelivery = {
  delivery_id: string;
  status: string;
  account_alias: string;
  platform: ImagePlatform;
  scheduled_at: string | null;
  published_at: string | null;
};

export type ImageAgendaItem = {
  id: string;
  publication_id: string | null;
  revision: number | null;
  title: string;
  category_id: string;
  kind: "image" | "carousel";
  format: ImagePostFormat;
  origin: "web" | "mcp";
  state: ImageAgendaState;
  stage: string;
  created_at: string;
  updated_at: string;
  completed_stages: string[];
  slide_count: number;
  cover_asset_id: string | null;
  asset_ids?: string[];
  can_schedule: boolean;
  deliveries: ImageAgendaDelivery[];
};
type ImageAgendaPage = {
  items: ImageAgendaItem[];
  total: number;
  counts: Partial<Record<ImageAgendaState, number>>;
};
export type ScheduleImageAccount = {
  platform: ImagePlatform;
  alias: string;
  name: string;
  can_publish: boolean;
  supported_formats: ImagePostFormat[];
  available_formats?: ImagePostFormat[];
};
const ROOT = "/api/v1/schedule/image-posts";

export const getImageAgenda = (params: URLSearchParams, signal?: AbortSignal) =>
  requestJson<ImageAgendaPage>(`${ROOT}?${params}`, { signal });

export const getImageAgendaItem = (itemId: string, signal?: AbortSignal) =>
  requestJson<ImageAgendaItem>(`${ROOT}/items/${encodeURIComponent(itemId)}`, { signal });

export const getScheduleImageAccounts = (publicationId: string, signal?: AbortSignal) =>
  requestJson<{ accounts: ScheduleImageAccount[] }>(`${ROOT}/${encodeURIComponent(publicationId)}/accounts`, { signal });

export function scheduleImageDelivery(
  publicationId: string, revision: number,
  targets: { platform: ImagePlatform; account_alias: string; format: ImagePostFormat; scheduled_at: string; timezone: string }[],
) {
  const send = (requestId: string) =>
    requestJson<{ deliveries: ImageAgendaDelivery[] }>(`${ROOT}/${encodeURIComponent(publicationId)}/deliveries`, {
      method: "POST",
      body: { revision, targets, request_id: requestId },
    });
  return withActionIdempotency("schedule-agenda", { publicationId, revision, targets }, send);
}

export const cancelScheduleImageDelivery = (deliveryId: string) =>
  requestJson(`${ROOT}/deliveries/${encodeURIComponent(deliveryId)}/cancel`, { method: "POST" });

export type ImageCategory = { id: string; path: string; name: string };

export const getImageScheduleCategories = (signal?: AbortSignal) =>
  requestJson<{ categories: ImageCategory[] }>(`${ROOT}/categories`, { signal });

export type ImageRenderItem = Pick<ImageAgendaItem, "id" | "publication_id" | "revision">;

export const startImageRenderBatch = (items: ImageRenderItem[]) =>
  requestJson<{ items: { id: string; state: string; code?: number }[] }>(`${ROOT}/render-batches`, {
    method: "POST", body: { items },
  });

export type ImageSeriesInput = {
  name?: string;
  category_id: string;
  platform: "facebook" | "instagram";
  account_alias: string;
  content_kind: "image" | "carousel";
  days: number[];
  times: string[];
  enabled: boolean;
  starts_on?: string | null;
  ends_on?: string | null;
};
export type ImageSeries = ImageSeriesInput & { slot_id: string; timezone: string };
export type ImageSeriesAccount = Pick<ImageSeriesInput, "platform"> & {
  alias: string;
  name: string;
  can_publish: boolean;
};

export const getImageSeries = (signal?: AbortSignal) =>
  requestJson<ImageSeries[]>(`${ROOT}/series`, { signal });

export const getImageSeriesAccounts = (categoryId: string, signal?: AbortSignal) =>
  requestJson<{ accounts: ImageSeriesAccount[] }>(
    `${ROOT}/series-accounts?category_id=${encodeURIComponent(categoryId)}`, { signal },
  );

export const saveImageSeries = (body: ImageSeriesInput, slotId?: string) =>
  requestJson<ImageSeries>(slotId ? `${ROOT}/series/${encodeURIComponent(slotId)}` : `${ROOT}/series`, {
    method: slotId ? "PUT" : "POST", body,
  });

export const setImageSeriesEnabled = (slotId: string, enabled: boolean) =>
  requestJson<ImageSeries>(`${ROOT}/series/${encodeURIComponent(slotId)}`, {
    method: "PATCH", body: { enabled },
  });
