import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { ProductionsList } from "../components/ProductionsList";
import type { Production } from "../types";

const { httpClient } = vi.hoisted(() => ({ httpClient: vi.fn() }));
vi.mock("@/infrastructure/api/http-client", () => ({
  httpClient,
  resolveApiUrl: (path: string) => path,
}));
vi.mock("next-intl", () => ({
  useTranslations: () => (key: string, values?: { name?: string; count?: number }) =>
    values?.name ? `${key} ${values.name}` : values?.count ? `${key} ${values.count}` : key,
}));

const record: Production = {
  productionId: "attempt-a",
  videoId: "video-a",
  categoryPath: "node_tech",
  design: "rough",
  topic: "Primer intento",
  description: "",
  agent: "codex",
  autoRecord: false,
  state: "failed",
  phase: "guion",
  error: "Detalle técnico largo",
  videoStatus: "listo",
  recordJobId: null,
  media: [],
  narrativeId: null,
  titleLevel: null,
  brief: null,
  agentReport: null,
  planItemId: null,
  createdAt: "2026-12-01",
  updatedAt: "2026-12-01",
  logTail: null,
};
const categoryKey = ["explainer-productions", "node_tech"];

afterEach(() => {
  cleanup();
  vi.resetAllMocks();
});

it("clears only the confirmed attempt, hides its raw error, and moves the attempt out of the main list", async () => {
  const client = new QueryClient({ defaultOptions: { queries: { staleTime: Infinity } } });
  client.setQueryData(categoryKey, [
    record,
    { ...record, productionId: "attempt-b", topic: "Segundo intento" },
    { ...record, productionId: "attempt-c", topic: "Intento activo", state: "producing" },
  ]);
  // A background refresh can be slow. The selected row should move immediately
  // after a successful request, while the other two cards stay in place.
  httpClient.mockImplementation((path: string) =>
    path.endsWith("/history") ? Promise.resolve(undefined) : new Promise(() => {}),
  );
  render(
    <QueryClientProvider client={client}>
      <ProductionsList categoryPath="node_tech" />
    </QueryClientProvider>,
  );
  expect(screen.queryByText("Detalle técnico largo")).toBeNull();
  expect(screen.queryByRole("button", { name: "trigger Intento activo" })).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "trigger Primer intento" }));
  expect(screen.getByRole("dialog")).toBeDefined();
  expect(httpClient).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole("button", { name: "confirm" }));
  await waitFor(() =>
    expect(httpClient).toHaveBeenCalledWith("/api/explainer/productions/attempt-a/history", {
      method: "DELETE",
      body: { updated_at: record.updatedAt },
      timeoutMs: 30_000,
      sameOrigin: true,
    }),
  );
  expect(httpClient.mock.calls.filter(([path]) => path.endsWith("/history"))).toHaveLength(1);
  await screen.findByText("productionHistory.clearedAttempts 1");
  const rows = client.getQueryData<Production[]>(categoryKey) ?? [];
  expect(rows.find((row) => row.productionId === "attempt-a")?.historyClearedAt).toBeTruthy();
  expect(rows.find((row) => row.productionId === "attempt-b")?.error).toBe(record.error);
  expect(screen.getByRole("button", { name: "trigger Segundo intento" })).toBeDefined();
});
