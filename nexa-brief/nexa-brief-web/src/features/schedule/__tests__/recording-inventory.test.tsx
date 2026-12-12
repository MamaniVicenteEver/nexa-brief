import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, expect, it, vi } from "vitest";
import { RecordingInventory } from "../components/RecordingInventory";

const api = vi.hoisted(() => vi.fn());
vi.mock("@/infrastructure/api/http-client", () => ({ httpClient: api }));
vi.mock("@/features/realtime", () => ({ useRealtimeEvent: () => {} }));
vi.mock("next-intl", () => ({
  useTranslations: () => (key: string, vars?: Record<string, number>) =>
    vars ? `${key}:${Object.values(vars).join(",")}` : key,
}));

beforeEach(() => {
  api.mockReset();
});
it("keeps selection across category searches and previews before scheduling", async () => {
  api.mockImplementation(async (url: string, options?: { body?: { candidate_ids: string[] } }) => {
    if (url.includes("category-counts")) {
      return { categories: [{ category: "b", name: "Second category", ready_record: 1, ready_publish: 0 }] };
    }
    if (url.includes("render-candidates")) {
      const cat = new URL(url, "http://local").searchParams.get("category");
      const candidate =
        cat === "b"
          ? { candidate_id: "2", title: "Second", category: "b" }
          : { candidate_id: "1", title: "First", category: "a" };
      return {
        candidates: [
          {
            ...candidate,
            video_id: candidate.candidate_id,
            design_id: "d",
            eligible: true,
            formats: ["9x16"],
          },
        ],
        total: 1,
        offset: 0,
        limit: 50,
      };
    }
    if (url.endsWith("/preview"))
      return {
        eligible_count: 2,
        excluded_count: 0,
        items: options?.body?.candidate_ids.map((candidate_id) => ({
          candidate_id,
          eligible: true,
        })),
      };
    return {};
  });
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <RecordingInventory onClose={() => {}} />
    </QueryClientProvider>,
  );
  fireEvent.click(await screen.findByText("First"));
  fireEvent.click(await screen.findByRole("button", { name: "Second category, 1 videoStates.ready_record" }));
  fireEvent.click(await screen.findByText("Second"));
  expect(screen.getByText("selected:2")).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: "preview" }));
  await screen.findByText("previewCounts:2,0");
  const call = api.mock.calls.find(([url]) => String(url).endsWith("/preview"));
  expect(call?.[1].body.candidate_ids).toEqual(["1", "2"]);
  fireEvent.change(screen.getByLabelText("time"), { target: { value: "2030-01-01T02:45" } });
  await waitFor(() =>
    expect((screen.getByRole("button", { name: "save" }) as HTMLButtonElement).disabled).toBe(true),
  );
});
