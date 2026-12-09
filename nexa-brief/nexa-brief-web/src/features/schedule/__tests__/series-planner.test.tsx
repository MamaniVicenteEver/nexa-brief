import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { SeriesPlanner } from "../components/SeriesPlanner";

const api = vi.hoisted(() => vi.fn());
vi.mock("@/infrastructure/api/http-client", () => ({ httpClient: api }));
vi.mock("next-intl", () => ({ useTranslations: () => (key: string) => key }));
it("previews selected series agent, formats, account and independent dates", async () => {
  api.mockImplementation(async (url: string, options?: { body?: unknown }) => {
    if (url.endsWith("/capabilities"))
      return {
        categories: [{ category_path: "news", display_name: "News", design_ids: ["d"] }],
        designs: [{ design_id: "d", name: "Design", category_path: "news" }],
        agents: [
          { provider: "codex", available: true, models: ["model-a"], reasoning_efforts: ["high"] },
        ],
        image_generation: { available: false },
        accounts: [
          { platform: "youtube", account_alias: "main", display_name: "Main", status: "active" },
        ],
      };
    if (url.endsWith("/preview")) return { ...(options?.body as object), occurrences: [] };
    return { series: [], total: 0 };
  });
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <SeriesPlanner onClose={() => {}} />
    </QueryClientProvider>,
  );
  await screen.findByText("News");
  fireEvent.change(screen.getByLabelText("name"), { target: { value: "Daily" } });
  fireEvent.change(screen.getByLabelText("category"), { target: { value: "news" } });
  fireEvent.change(screen.getByLabelText("design"), { target: { value: "d" } });
  fireEvent.change(screen.getByLabelText("model"), { target: { value: "model-a" } });
  fireEvent.change(screen.getByLabelText("effort"), { target: { value: "high" } });
  fireEvent.change(screen.getByLabelText("topic"), { target: { value: "Daily events" } });
  fireEvent.change(screen.getByLabelText("record"), { target: { value: "02:45" } });
  fireEvent.change(screen.getByLabelText("publish"), { target: { value: "07:30" } });
  fireEvent.click(screen.getByLabelText(/Main/));
  fireEvent.click(screen.getByRole("button", { name: "preview" }));
  await waitFor(() =>
    expect(api.mock.calls.some(([url]) => String(url).endsWith("/preview"))).toBe(true),
  );
  const call = api.mock.calls.find(([url]) => String(url).endsWith("/preview"));
  expect(call?.[1].body).toMatchObject({
    editorial_mode: "mcp_cli",
    agent_model: "model-a",
    reasoning_effort: "high",
    record_time: "02:45",
    publish_time: "07:30",
    formats: ["9x16"],
    targets: [{ platform: "youtube", account_alias: "main", format: "9x16" }],
  });
});
