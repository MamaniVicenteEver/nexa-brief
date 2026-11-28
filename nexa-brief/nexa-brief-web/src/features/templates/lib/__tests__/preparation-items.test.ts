import { describe, expect, it } from "vitest";
import type { ExplainerVideo } from "@/features/explainer/types";
import { isPreparedVideo, isRenderedVideo } from "../preparation-items";

function video(fields: Partial<ExplainerVideo>): ExplainerVideo {
  return {
    status: "en progreso",
    ready: false,
    demo: false,
    rendered: [],
    scriptReviewRequired: false,
    lastJob: undefined,
    ...fields,
  } as ExplainerVideo;
}

describe("Preparación de videos del asistente", () => {
  it("mantiene en Preparación el video que espera la publicación", () => {
    const waiting = video({ status: "en publicacion" });
    expect(isPreparedVideo(waiting)).toBe(true);
    expect(isRenderedVideo(waiting)).toBe(false);
  });

  it("no cambia la clasificación de los videos listos", () => {
    expect(isPreparedVideo(video({ status: "listo", ready: true }))).toBe(true);
    expect(isPreparedVideo(video({ status: "listo", ready: true, rendered: ["a.mp4"] }))).toBe(false);
    expect(isRenderedVideo(video({ status: "listo", ready: true, rendered: ["a.mp4"] }))).toBe(true);
  });
});
