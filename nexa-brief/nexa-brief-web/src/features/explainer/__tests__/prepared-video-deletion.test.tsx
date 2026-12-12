import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { ExplainerVideoCard } from "../components/ExplainerVideoCard";
import type { ExplainerVideo } from "../types";

const { httpClient, invalidate } = vi.hoisted(() => ({
  httpClient: vi.fn(),
  invalidate: vi.fn(),
}));

vi.mock("next-intl", () => ({
  useTranslations: () => (key: string, values?: { name: string }) =>
    values?.name ? `${key} ${values.name}` : key,
}));
vi.mock("@/infrastructure/api/http-client", () => ({
  httpClient,
  resolveApiUrl: (path: string) => path,
}));
vi.mock("@/features/showcase/hooks/useVisualStyles", () => ({ useVisualStyles: () => ({}) }));
vi.mock("../hooks/useExplainer", () => ({ useInvalidateDeletedExplainer: () => invalidate }));
vi.mock("../hooks/useLocalizations", () => ({
  useLocalizations: () => ({ jobs: [] }),
  useLocalizationPreflight: () => undefined,
  activeLocalization: () => false,
}));
vi.mock("../components/ExplainerStudioSidebar", () => ({ ExplainerStudioSidebar: () => null }));
vi.mock("@/shared/components/media/MediaPlayerModal", () => ({
  MediaPlayerModal: ({ trigger, open }: { trigger: React.ReactNode; open: boolean }) => (
    <>
      {trigger}
      {open && <p>Se abrió el reproductor</p>}
    </>
  ),
}));

const name = "Imperio Japonés de 1868 a 1945";
const video: ExplainerVideo = {
  videoId: "imperio-japones",
  title: name,
  topic: name,
  categoryId: "node_visual",
  categoryName: "NodeVisual",
  categoryPath: "node_visual",
  publishReady: false,
  youtubeDescription: "",
  youtubeTags: [],
  facebookTitle: "",
  facebookDescription: "",
  tiktokCaption: "",
  tiktokHashtags: [],
  designName: "Sovereign",
  narrativeId: null,
  narrativeLabel: null,
  lastJob: null,
  publishPackage: null,
  thumbnails: { chosen: "A", options: [] },
  youtubeTitle: name,
  status: "lista para revisar",
  demo: false,
  ready: false,
  rendered: [],
  design: "sovereign-reel",
  qualityIssues: [],
  previewUrl: "/preview",
  posterUrl: "/poster.jpg",
  durationSeconds: 59,
};

function show(card: ExplainerVideo) {
  return render(
    <QueryClientProvider client={new QueryClient()}>
      <ExplainerVideoCard video={card} canRequestDeletion />
    </QueryClientProvider>,
  );
}

afterEach(() => {
  cleanup();
  vi.resetAllMocks();
});

it("opens a separate confirmation from the card and removes only after confirming", async () => {
  httpClient.mockResolvedValueOnce({ title: name, snapshot: "confirmed", blockers: [] });
  httpClient.mockResolvedValueOnce(undefined);
  show(video);

  const play = screen.getByRole("button", { name: `card.openPreview: ${name}` });
  const trash = screen.getByRole("button", { name: `trigger ${name}` });
  expect(play.contains(trash)).toBe(false);
  fireEvent.click(trash);

  expect(await screen.findByRole("dialog")).toBeDefined();
  expect(screen.queryByText("Se abrió el reproductor")).toBeNull();
  await waitFor(() => expect(httpClient).toHaveBeenCalledTimes(1));
  await waitFor(() =>
    expect((screen.getByRole("button", { name: "confirm" }) as HTMLButtonElement).disabled).toBe(
      false,
    ),
  );
  fireEvent.click(screen.getByRole("button", { name: "confirm" }));
  await waitFor(() => expect(invalidate).toHaveBeenCalledWith("imperio-japones"));
  expect(httpClient.mock.calls[1]).toEqual([
    "/api/v1/explainer/videos/imperio-japones",
    expect.objectContaining({ method: "DELETE", body: { snapshot: "confirmed" } }),
  ]);
});

it("does not offer deletion on a demo or a rendered video", () => {
  const { unmount } = show({ ...video, demo: true });
  expect(screen.queryByRole("button", { name: `trigger ${name}` })).toBeNull();
  unmount();
  show({ ...video, rendered: ["full.mp4"] });
  expect(screen.queryByRole("button", { name: `trigger ${name}` })).toBeNull();
});

it("shows the block reason without allowing a destructive request", async () => {
  httpClient.mockResolvedValue({
    title: name,
    snapshot: "blocked",
    blockers: ["Hay una grabación en curso."],
  });
  show(video);
  fireEvent.click(screen.getByRole("button", { name: `trigger ${name}` }));
  expect(await screen.findByText("Hay una grabación en curso.")).toBeDefined();
  expect((screen.getByRole("button", { name: "confirm" }) as HTMLButtonElement).disabled).toBe(
    true,
  );
  expect(httpClient).toHaveBeenCalledTimes(1);
});
