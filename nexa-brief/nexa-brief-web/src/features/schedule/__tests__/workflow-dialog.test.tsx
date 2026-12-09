import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { WorkflowDialog } from "../components/WorkflowDialog";

const mock = vi.hoisted(() => ({ api: vi.fn(), create: vi.fn() }));
vi.mock("next-intl", () => ({ useTranslations: () => (key: string) => key }));
vi.mock("@/infrastructure/api/http-client", () => ({ httpClient: mock.api }));
vi.mock("@/features/categories", () => ({
  useCategories: () => ({ data: [{ path: "news", engine: "explainer_kit", displayName: "News" }] }),
}));
vi.mock("@/features/explainer/hooks/useCaraCharacters", () => ({
  useCaraCharacters: () => ({ data: [] }),
}));
vi.mock("@/features/explainer/hooks/useExplainer", () => ({
  useExplainerVideos: () => ({ data: [] }),
  useDesignGroups: () => ({
    data: [
      {
        categoryPath: "news",
        categoryName: "News",
        designs: [{ designId: "design", name: "Design" }],
      },
    ],
  }),
}));
vi.mock("../api/workflow-service", async (importOriginal) => ({
  ...(await importOriginal<object>()),
  createWorkflow: mock.create,
}));
it("reviews the new idea and sends selected channel, privacy and grace", async () => {
  mock.api.mockImplementation(async (url: string) =>
    url.endsWith("/capabilities")
      ? {
          agents: [
            { provider: "codex", available: true, models: ["model"], reasoning_efforts: ["high"] },
          ],
          image_generation: { available: false },
          accounts: [
            { platform: "youtube", account_alias: "main", display_name: "Main", status: "active" },
          ],
        }
      : { preparation: { topic: "My idea", category_path: "news", design: "design" }, issues: [] },
  );
  mock.create.mockResolvedValue({});
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <WorkflowDialog initialMode="new" onClose={() => {}} />
    </QueryClientProvider>,
  );
  await screen.findByText("model");
  fireEvent.change(screen.getByLabelText("category"), { target: { value: "news" } });
  fireEvent.change(screen.getByLabelText("model"), { target: { value: "model" } });
  fireEvent.change(screen.getByLabelText("effort"), { target: { value: "high" } });
  fireEvent.change(screen.getByLabelText("topic"), { target: { value: "My idea" } });
  fireEvent.change(screen.getByLabelText("brief"), { target: { value: "Keep this prompt" } });
  fireEvent.click(screen.getByLabelText("publish"));
  fireEvent.click(await screen.findByLabelText(/Main · youtube/));
  fireEvent.change(screen.getByLabelText("privacy Main"), { target: { value: "unlisted" } });
  fireEvent.change(screen.getByLabelText("grace"), { target: { value: "45" } });
  fireEvent.click(screen.getByRole("button", { name: "reviewIdea" }));
  await screen.findByText(/interpreted/);
  fireEvent.click(screen.getByRole("button", { name: "save" }));
  await waitFor(() => expect(mock.create).toHaveBeenCalled());
  expect(mock.create.mock.calls[0][0]).toMatchObject({
    preparation: { topic: "My idea", description: "Keep this prompt", design: "design" },
    targets: [{ platform: "youtube", account_alias: "main", format: "9x16", privacy: "unlisted" }],
    grace_minutes: 45,
  });
});
