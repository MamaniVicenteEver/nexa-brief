"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { useState } from "react";
import { useExplainerVideos } from "@/features/explainer/hooks/useExplainer";
import { useImageEditorOptions, useImageStrategies } from "@/features/image-posts/hooks/useImagePosts";
import { IMAGE_FORMATS, type ImagePostFormat } from "@/features/image-posts/image-formats";
import { createPlan } from "@/features/image-posts/image-posts-service";
import type { ImageTemplateId } from "@/features/image-posts/types";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/shared/components/ui/dialog";
import { getImageScheduleCategories, type ImageCategory } from "../api/image-agenda-service";

export function ImageRequestDialog({ onClose, onCreated }: { onClose: () => void; onCreated: () => void }) {
  const t = useTranslations("schedule.v3.imageRequest");
  const categories = useQuery({
    queryKey: ["scheduleImageCategories"],
    queryFn: ({ signal }) => getImageScheduleCategories(signal),
    staleTime: 60_000,
  });
  const [categoryId, setCategory] = useState("");
  const category = categories.data?.categories.find(({ id }) => id === categoryId);
  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent className="schedule-v3-modal max-h-[90dvh] overflow-auto">
        <DialogHeader>
          <DialogTitle>{t("title")}</DialogTitle>
          <DialogDescription>{t("description")}</DialogDescription>
        </DialogHeader>
        <label className="grid gap-1">
          {t("category")}
          <select className="sc-field" value={categoryId} onChange={(event) => setCategory(event.target.value)}>
            <option value="">{t("chooseCategory")}</option>
            {categories.data?.categories.map(({ id, name }) => <option value={id} key={id}>{name}</option>)}
          </select>
        </label>
        {categories.isError && <p role="alert">{categories.error.message}</p>}
        {category && <ImagePlanForm key={category.id} category={category} onCreated={onCreated} />}
      </DialogContent>
    </Dialog>
  );
}

function ImagePlanForm({ category, onCreated }: { category: ImageCategory; onCreated: () => void }) {
  const t = useTranslations("schedule.v3.imageRequest");
  const { styles } = useImageEditorOptions(category.id);
  const videos = useExplainerVideos(category.path);
  const strategies = useImageStrategies();
  const [source, setSource] = useState("");
  const [template, setTemplate] = useState<ImageTemplateId>("daily_fact");
  const [styleId, setStyle] = useState("");
  const [strategy, setStrategy] = useState("");
  const [format, setFormat] = useState<ImagePostFormat>("4:5");
  const ready = (videos.data ?? []).filter((video) => video.ready && video.publishReady && !video.demo);
  const validStrategies = (strategies.data ?? []).filter((item) => item.templateId === template);
  const selectedStrategy = validStrategies.find((item) => item.id === strategy) ?? validStrategies[0];
  const selectedStyle = styles.data?.find((item) => item.styleId === styleId) ?? styles.data?.[0];
  const save = useMutation({
    mutationFn: async () => {
      if (!selectedStyle || !selectedStrategy) throw new Error(t("missingOptions"));
      const result = await createPlan({
        category_id: category.id, source_video_id: source, style_id: selectedStyle.styleId,
        strategy_id: selectedStrategy.id, template_id: template, format,
      });
      if (result.validation.errors.length) throw new Error(result.validation.errors.join(" · "));
    },
    onSuccess: onCreated,
  });
  const error = save.error ?? videos.error ?? styles.error ?? strategies.error;
  return (
    <form className="grid gap-3" onSubmit={(event) => { event.preventDefault(); if (!save.isPending) save.mutate(); }}>
      <label className="grid gap-1">
        {t("source")}
        <select className="sc-field" value={source} required onChange={(event) => setSource(event.target.value)}>
          <option value="">{videos.isPending ? t("loading") : t("chooseSource")}</option>
          {ready.map((video) => <option key={video.videoId} value={video.videoId}>{video.youtubeTitle || video.title}</option>)}
        </select>
      </label>
      {videos.isSuccess && !ready.length && <p className="sc-meta">{t("noSources")}</p>}
      <div className="grid gap-3 sm:grid-cols-2">
        <label className="grid gap-1">
          {t("kind")}
          <select className="sc-field" value={template} onChange={(event) => setTemplate(event.target.value as ImageTemplateId)}>
            <option value="daily_fact">{t("image")}</option>
            <option value="five_slides">{t("carousel")}</option>
          </select>
        </label>
        <label className="grid gap-1">
          {t("format")}
          <select className="sc-field" value={format} onChange={(event) => setFormat(event.target.value as ImagePostFormat)}>
            {IMAGE_FORMATS.map((value) => <option key={value.id}>{value.id}</option>)}
          </select>
        </label>
        <label className="grid gap-1">
          {t("style")}
          <select className="sc-field" value={selectedStyle?.styleId ?? ""} onChange={(event) => setStyle(event.target.value)}>
            <option value="" disabled>{t("missingOptions")}</option>
            {styles.data?.map((item) => <option key={item.styleId} value={item.styleId}>{item.label}</option>)}
          </select>
        </label>
        <label className="grid gap-1">
          {t("strategy")}
          <select className="sc-field" value={selectedStrategy?.id ?? ""} onChange={(event) => setStrategy(event.target.value)}>
            <option value="" disabled>{t("missingOptions")}</option>
            {validStrategies.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
          </select>
        </label>
      </div>
      {error && <p role="alert" className="text-red-700">{error.message}</p>}
      <button type="submit" className="sc-btn sc-dark justify-self-end" disabled={!source || !selectedStyle || !selectedStrategy || save.isPending}>
        {save.isPending ? t("saving") : t("create")}
      </button>
    </form>
  );
}
