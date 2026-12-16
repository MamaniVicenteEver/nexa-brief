import { httpClient } from "@/infrastructure/api/http-client";

export type ShowcaseDesign = {
  id: string;
  name: string;
  category: string;
  category_path?: string | null;
  shared_categories?: string[];
  state: "prueba" | "produccion";
  family: string;
  engine_id: string;
  description: string;
  revision: string;
  catalog_url: string;
  preview_url: string | null;
  promotable: boolean;
  promote_blocker: string | null;
  can_share_categories?: boolean;
  episodes: { id: string; title: string; design_id: string; preview_url: string | null }[];
};
export type ShowcaseEntry = {
  id: string;
  name: string;
  label: string;
  kind: "component" | "set" | "character" | "action" | "workflow";
  summary: string;
  tags: string[];
  family?: string;
  section?: "components" | "sprites" | "workflows";
  params: Record<string, unknown>;
  example: Record<string, unknown>;
  preview_url: string | null;
  poster_url?: string | null;
  preview_kind: "iframe" | "image" | "json";
  data?: unknown;
  appearance?: { id: string; revision: string; format: string; [key: string]: unknown } | null;
};
export type ShowcaseCatalog = {
  schema_version: number;
  design_id: string;
  revision: string;
  entries: ShowcaseEntry[];
  groups?: {
    id: string;
    label: string;
    families: string[];
    components: string[];
  }[];
};

// Solo rutas locales de la API, sin esquemas, hosts ni separadores alternativos.
export function safeShowcaseUrl(value: string | null | undefined): string | null {
  if (
    !value?.startsWith("/api/v1/") ||
    value.includes("\\") ||
    [...value].some((character) => character.charCodeAt(0) < 32)
  )
    return null;
  try {
    const url = new URL(value, "https://showcase.invalid");
    if (url.origin !== "https://showcase.invalid" || !url.pathname.startsWith("/api/v1/"))
      return null;
    return `${url.pathname}${url.search}${url.hash}`;
  } catch {
    return null;
  }
}

export const standardShowcaseRepository = {
  designs: (signal?: AbortSignal) =>
    httpClient<{ schema_version: number; designs: ShowcaseDesign[] }>("/api/v1/showcase/designs", {
      signal,
    }),
  catalog: (id: string, signal?: AbortSignal, estilo?: string, format = "16x9") =>
    httpClient<ShowcaseCatalog>(`/api/v1/showcase/designs/${encodeURIComponent(id)}/catalog${estilo ? `?${new URLSearchParams({ format, estilo })}` : ""}`, {
      signal,
    }),
  promote: (request: string | { id: string; category: string; sharedCategories: string[] }) => {
    const id = typeof request === "string" ? request : request.id;
    return httpClient<ShowcaseDesign>(`/api/showcase/designs/${encodeURIComponent(id)}/promote`, {
      method: "POST",
      sameOrigin: true,
      body: typeof request === "string" ? undefined : { category: request.category, shared_categories: request.sharedCategories },
      timeoutMs: 120000,
    });
  },
};
