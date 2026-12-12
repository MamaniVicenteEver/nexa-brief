"use client";

import { Trash2 } from "lucide-react";
import { useTranslations } from "next-intl";
import { useState } from "react";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/shared/components/ui/dialog";
import { useClearProductionHistory } from "../hooks/useExplainer";
import type { Production } from "../types";

export function ClearProductionHistoryDialog({ production }: { production: Production }) {
  const t = useTranslations("explainer.productionHistory");
  const [open, setOpen] = useState(false);
  const [confirmedRevision, setConfirmedRevision] = useState(production.updatedAt);
  const clearing = useClearProductionHistory();

  return (
    <Dialog
      open={open}
      onOpenChange={(next) => {
        if (clearing.isPending) return;
        clearing.reset();
        if (next) setConfirmedRevision(production.updatedAt);
        setOpen(next);
      }}
    >
      <DialogTrigger asChild>
        <button
          type="button"
          aria-label={t("trigger", { name: production.topic })}
          className="inline-flex items-center gap-1 rounded-full px-2 py-1 text-xs font-semibold text-nb-mute hover:bg-nb-bg-2 hover:text-nb-accent-coral"
        >
          <Trash2 className="size-3.5" aria-hidden />
          {t("action")}
        </button>
      </DialogTrigger>
      <DialogContent className="gap-4 rounded-nb-sm bg-nb-surface text-nb-ink sm:max-w-[480px]">
        <DialogHeader className="pr-7">
          <DialogTitle>{t("title")}</DialogTitle>
          <DialogDescription>{t("description", { name: production.topic })}</DialogDescription>
        </DialogHeader>
        {clearing.error && (
          <p role="alert" className="text-sm text-nb-accent-coral">
            {clearing.error.message}
          </p>
        )}
        <DialogFooter className="flex-row justify-end gap-2 bg-transparent">
          <button
            type="button"
            disabled={clearing.isPending}
            onClick={() => setOpen(false)}
            className="rounded-full border border-nb-line px-4 py-2 text-sm font-semibold"
          >
            {t("cancel")}
          </button>
          <button
            type="button"
            disabled={clearing.isPending}
            onClick={() =>
              clearing.mutate(
                { productionId: production.productionId, updatedAt: confirmedRevision },
                { onSuccess: () => setOpen(false) },
              )
            }
            className="rounded-full bg-red-700 px-4 py-2 text-sm font-semibold text-white disabled:opacity-50"
          >
            {clearing.isPending ? t("working") : t("confirm")}
          </button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
