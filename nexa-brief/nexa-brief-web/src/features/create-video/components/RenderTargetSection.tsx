"use client";

import { useTranslations } from "next-intl";
import { useEffect } from "react";
import { type UseFormReturn, useWatch } from "react-hook-form";
import { cn } from "@/lib/utils";
import type { CreateVideoFormValues } from "../schema";
import type { Niche } from "../types";

/** Solo aparece cuando el motor EFECTIVO es "remotion" o "hyperframes" — el
 * del nicho, salvo que el usuario lo haya forzado a "playwright" en
 * RecorderEngineSection, en cuyo caso render_target ya no aplica (el backend
 * lo rechazaría). “Predeterminado del servidor” deja el override ausente para
 * que cada motor use su propia configuración; VPS solo aplica a HyperFrames. */
export function RenderTargetSection({
  form,
  niches,
}: {
  form: UseFormReturn<CreateVideoFormValues>;
  niches: Niche[] | undefined;
}) {
  const t = useTranslations("createVideo.renderTargetSection");
  const categoryName = useWatch({ control: form.control, name: "categoryName" });
  const renderTarget = useWatch({ control: form.control, name: "renderTarget" });
  const engineOverride = useWatch({ control: form.control, name: "recorderEngineOverride" });

  const niche = niches?.find((n) => n.id === categoryName);
  const effectiveEngine = engineOverride ?? niche?.recorderEngine;
  const supportsVps = effectiveEngine === "hyperframes";

  // A restored VPS override may outlive a niche/engine change. Clear it once
  // the effective engine is known so the request cannot fail backend validation.
  useEffect(() => {
    if (renderTarget === "vps" && effectiveEngine && !supportsVps) {
      form.setValue("renderTarget", undefined, { shouldDirty: true });
    }
  }, [effectiveEngine, form, renderTarget, supportsVps]);

  if (effectiveEngine !== "remotion" && effectiveEngine !== "hyperframes") return null;

  const visibleTarget = renderTarget === "vps" && !supportsVps ? undefined : renderTarget;
  const options = [
    {
      id: "server",
      value: undefined,
      label: t("targetServerDefault"),
      hint: t("hintServerDefault"),
    },
    { id: "local", value: "local", label: t("targetLocal"), hint: t("hintLocal") },
    { id: "aws", value: "aws", label: t("targetAws"), hint: t("hintAws") },
    ...(supportsVps
      ? [{ id: "vps", value: "vps" as const, label: t("targetVps"), hint: t("hintVps") }]
      : []),
  ] as const;
  const activeOption = options.find((option) => option.value === visibleTarget) ?? options[0];

  return (
    <div className="flex flex-col gap-2">
      <span className="text-[13.5px] font-bold tracking-[-0.01em] text-nb-ink">{t("title")}</span>

      <div className="inline-flex max-w-full flex-wrap gap-0.5 rounded-2xl border border-nb-line bg-nb-surface p-0.75">
        {options.map((option) => (
          <button
            key={option.id}
            type="button"
            aria-pressed={activeOption.id === option.id}
            onClick={() => form.setValue("renderTarget", option.value, { shouldDirty: true })}
            className={cn(
              "rounded-full px-4.5 py-2 font-nb-sans text-xs font-semibold text-nb-ink-soft transition-colors",
              activeOption.id === option.id && "bg-nb-ink text-[#fafaf7]",
            )}
          >
            {option.label}
          </button>
        ))}
      </div>

      <p className="text-[12.5px] leading-[1.5] text-nb-mute">{activeOption.hint}</p>
    </div>
  );
}
