import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { EpisodeAgenda } from "../components/EpisodeAgenda";

const api = vi.hoisted(() => vi.fn());
vi.mock("@/infrastructure/api/http-client", () => ({ httpClient: api }));
vi.mock("next-intl", () => ({
  useLocale: () => "en",
  useTranslations: () => Object.assign((key: string) => key, { has: () => false }),
}));
vi.mock("../components/AgendaCalendar", () => ({ AgendaCalendar: () => null }));
vi.mock("../components/RecordingInventory", () => ({
  RecordingInventory: () => <div>inventory open</div>,
}));
vi.mock("../components/WorkflowDialog", () => ({ WorkflowDialog: () => null }));
vi.mock("../components/WorkflowDetails", () => ({ WorkflowDetails: () => null }));
vi.mock("../components/PublicationPlanner", () => ({ PublicationPlanner: () => null }));
vi.mock("../components/SeriesPlanner", () => ({ SeriesPlanner: () => null }));
it("loads unfiltered records and opens direct MCP episode details without a workflow", async () => {
  const episode = {
    episode_id: "mcp-1",
    title: "MCP story",
    category: "news",
    design_id: "design",
    status: "ready",
    origin: "mcp",
    version: 1,
    prepare_at: null,
    record_at: null,
    publish_at: null,
    workflow: null,
    stages: {
      preparation: { state: "ready", scheduled_at: null },
      recording: { state: "none", scheduled_at: null },
      publication: { state: "none", scheduled_at: null },
    },
  };
  api.mockImplementation(async (url: string) =>
    url.includes("/episodes/") ? episode : { episodes: [episode], total: 1, offset: 0, limit: 50 },
  );
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <EpisodeAgenda showLegacy={() => {}} />
    </QueryClientProvider>,
  );
  fireEvent.click(await screen.findByText("MCP story"));
  expect(await screen.findByRole("dialog")).toBeTruthy();
  const agendaCall = api.mock.calls.find(([url]) => String(url).includes("/agenda?"));
  expect(new URL(agendaCall?.[0], "http://local").searchParams.has("category")).toBe(false);
  fireEvent.click(screen.getByRole("button", { name: "recordAction" }));
  expect(await screen.findByText("inventory open")).toBeTruthy();
});
