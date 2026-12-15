import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { OriginalPublication } from "../components/original/OriginalPublication";
import type { OriginalController } from "../hooks/useOriginalDraft";

vi.mock("next-intl", () => ({ useTranslations: () => (key: string) => key }));
vi.mock("../components/DraftProgress", () => ({ DraftProgress: () => null }));
afterEach(cleanup);

it("lets an original with a preview enter complete publication texts manually", () => {
  const save = vi.fn();
  const original = { draft: { draftId: "demo", updatedAt: "now", status: "preview_ready", details: null,
    inputs: { songInfo: { songName: "Song", artist: "Artist" } } },
    ensure: { isPending: false }, saveDetails: { isPending: false, mutate: save } } as unknown as OriginalController;
  render(<OriginalPublication original={original} />);
  fireEvent.click(screen.getByRole("button", { name: "completeManually" }));
  expect((screen.getByLabelText("songName") as HTMLInputElement).value).toBe("Song");
  expect((screen.getByLabelText("artist") as HTMLInputElement).value).toBe("Artist");
  for (const platform of ["YouTube", "Facebook", "Instagram", "TikTok"]) {
    fireEvent.click(screen.getByRole("button", { name: platform }));
    fireEvent.change(screen.getByRole("textbox", { name: /postTitle/ }), { target: { value: `Title ${platform}` } });
    fireEvent.change(screen.getByRole("textbox", { name: /description/ }), { target: { value: `Description ${platform}` } });
  }
  fireEvent.click(screen.getByRole("button", { name: "save" }));
  expect(save).toHaveBeenCalledOnce();
  expect(save.mock.calls[0][0]).toMatchObject({ songName: "Song", artist: "Artist", copies: {
    youtube: { title: "Title YouTube" }, tiktok: { description: "Description TikTok" },
  } });
});
