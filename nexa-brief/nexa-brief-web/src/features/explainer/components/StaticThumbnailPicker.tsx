"use client";

import { useTranslations } from "next-intl";
import { useEffect, useRef, useState } from "react";
import { cn } from "@/lib/utils";
import { requestComponentPreviews } from "../api/component-preview-service";
import { useChooseThumbnail } from "../hooks/useExplainer";
import type { Localization } from "../hooks/useLocalizations";
import type { PublishPackage, ThumbnailPreview, VideoThumbnail, VideoThumbnails } from "../types";
import { ThumbnailArtwork } from "./ThumbnailArtwork";

function coverPreview(option: VideoThumbnail): ThumbnailPreview {
  const text = typeof option.params.text === "string" ? option.params.text : "";
  const coverPreviewUrl = option.previewUrl;
  if (option.option === "A") {
    return { option: "A", lines: text.split("\n"), highlight: "", coverPreviewUrl };
  }
  return { option: option.option, text, imageUrl: null, coverPreviewUrl };
}

export function StaticThumbnailPicker({
  videoId,
  thumbnails,
  preview,
  onPreview,
  edition,
  packageThumbnail,
}: {
  videoId: string;
  thumbnails: VideoThumbnails;
  preview: ThumbnailPreview | null;
  onPreview: (preview: ThumbnailPreview) => void;
  edition?: Localization;
  packageThumbnail?: PublishPackage["thumbnail"];
}) {
  const t = useTranslations("explainer.studio.package");
  const choose = useChooseThumbnail();
  const request = useRef<AbortController | null>(null);
  const [loadingIntro, setLoadingIntro] = useState("");
  const [introError, setIntroError] = useState(false);
  useEffect(() => () => request.current?.abort(), []);

  const native = edition && !edition.is_original ? edition : undefined;
  const target = { videoId, ...(native ? { locale: native.locale, revision: native.revision } : {}) };

  function showCover(option: VideoThumbnail) {
    request.current?.abort();
    setLoadingIntro("");
    setIntroError(false);
    onPreview(coverPreview(option));
  }

  async function showIntro(option: VideoThumbnail) {
    if (!option.introRef) return;
    request.current?.abort();
    const controller = new AbortController();
    request.current = controller;
    setLoadingIntro(option.option);
    setIntroError(false);
    try {
      const [intro] = await requestComponentPreviews(
        [{ key: option.option, videoId, component: option.introRef, params: option.params }],
        controller.signal,
      );
      if (!intro) throw new Error("Missing intro preview");
      if (!controller.signal.aborted) {
        onPreview({
          ...coverPreview(option),
          coverPreviewUrl: undefined,
          componentPreviewUrl: intro.previewUrl,
          relatedIntro: true,
        });
      }
    } catch {
      if (!controller.signal.aborted) setIntroError(true);
    } finally {
      if (!controller.signal.aborted) setLoadingIntro("");
    }
  }

  return (
    <>
      {thumbnails.options.filter((option) => option.previewUrl).map((option) => {
        const selected = thumbnails.chosen === option.option;
        const labels = { A: t("textOnly"), B: t("withImage"), C: t("tabloid") };
        const pairs = {
          A: packageThumbnail?.textOnly.pairTitle,
          B: packageThumbnail?.withImage.pairTitle,
          C: packageThumbnail?.tabloid.pairTitle,
        };
        const pair = option.label ? undefined : pairs[option.option];
        const showingCover = preview?.coverPreviewUrl === option.previewUrl;
        return (
          <div key={option.option} className="flex flex-col gap-1.5">
            <button
              type="button"
              aria-label={t("previewOption", { option: option.option })}
              aria-pressed={showingCover}
              onClick={() => showCover(option)}
              className={cn(
                "block w-full overflow-hidden rounded-lg border-2 text-left",
                showingCover ? "border-nb-green" : "border-transparent hover:border-nb-line",
              )}
            >
              <ThumbnailArtwork preview={coverPreview(option)} imagePendingLabel={t("imagePending")} />
            </button>
            <p className="text-[11px] font-semibold">
              {option.label ? `${option.option} · ${option.label}` : labels[option.option]}{pair && ` · ${t("pair", { option: pair })}`}
            </p>
            <div className="flex flex-wrap items-center gap-1">
              <button
                type="button"
                aria-pressed={selected}
                disabled={choose.isPending || Boolean(native && !native.revision)}
                onClick={() => {
                  showCover(option);
                  if (!selected) choose.mutate({ ...target, option: option.option });
                }}
                className={cn(
                  "rounded-full border border-nb-line px-2 py-1 text-[11px] font-semibold disabled:opacity-50",
                  selected && "bg-nb-ink text-white",
                )}
              >
                {t(selected ? "youtubeCoverSelected" : "chooseYoutubeCover", { option: option.option })}
              </button>
              {option.introRef && (
                <button
                  type="button"
                  onClick={() => void showIntro(option)}
                  disabled={loadingIntro === option.option}
                  className="px-2 py-1 text-[11px] underline disabled:opacity-50"
                  aria-label={t("relatedIntroOption", { option: option.option })}
                >
                  {t("relatedIntro")}
                </button>
              )}
            </div>
          </div>
        );
      })}
      {(choose.error || introError) && (
        <p role="alert" className="text-xs text-red-700">{choose.error?.message ?? t("introUnavailable")}</p>
      )}
      <p className="text-[11.5px] text-nb-mute">{t("youtubeCoverHint")}</p>
    </>
  );
}
