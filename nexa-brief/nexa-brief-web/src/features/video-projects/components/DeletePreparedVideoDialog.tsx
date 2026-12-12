"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import { LoaderCircle, Trash2 } from "lucide-react";
import { useTranslations } from "next-intl";
import { useState } from "react";
import { httpClient } from "@/infrastructure/api/http-client";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/shared/components/ui/dialog";

type ProjectKind = "explainer" | "draft" | "promo";

interface DeletionPreview {
  title: string;
  snapshot: string;
  blockers: string[];
  resuming: boolean;
}

function deletionPath(kind: ProjectKind, id: string) {
  const key = encodeURIComponent(id);
  if (kind === "explainer") return `/api/v1/explainer/videos/${key}`;
  if (kind === "draft") return `/api/v1/drafts/${key}/project`;
  return `/api/v1/promos/sessions/${key}/project`;
}

export function DeletePreparedVideoDialog({
  kind,
  projectId,
  name,
  className,
  disabled,
  showLabel = false,
  onDeleted,
}: {
  kind: ProjectKind;
  projectId: string;
  name: string;
  className?: string;
  disabled?: boolean;
  showLabel?: boolean;
  onDeleted: () => void;
}) {
  const t = useTranslations("preparedVideoDeletion");
  const [open, setOpen] = useState(false);
  const path = deletionPath(kind, projectId);
  const preview = useQuery({
    queryKey: ["prepared-video-deletion", kind, projectId],
    queryFn: ({ signal }) =>
      httpClient<DeletionPreview>(`${path}/deletion-preview`, { signal, sameOrigin: true }),
    enabled: open,
    retry: false,
    gcTime: 0,
  });
  const deletion = useMutation({
    mutationFn: (snapshot: string) =>
      httpClient<void>(path, {
        method: "DELETE",
        body: { snapshot },
        sameOrigin: true,
        timeoutMs: 120_000,
      }),
    onSuccess: () => {
      setOpen(false);
      onDeleted();
    },
    onError: () => {
      void preview.refetch();
    },
  });
  const message = deletion.error?.message || preview.error?.message;
  const title = name || preview.data?.title || t("project");

  return (
    <Dialog
      open={open}
      onOpenChange={(next) => {
        if (deletion.isPending) return;
        deletion.reset();
        setOpen(next);
      }}
    >
      <DialogTrigger asChild>
        <button
          type="button"
          aria-label={t("trigger", { name: title })}
          title={t("confirm")}
          disabled={disabled}
          className={className}
        >
          <Trash2 className="size-[1em]" aria-hidden />
          {showLabel && t("confirm")}
        </button>
      </DialogTrigger>
      <DialogContent className="gap-5 rounded-nb-sm bg-nb-surface text-nb-ink sm:max-w-[480px]">
        <DialogHeader>
          <DialogTitle>{t("title", { name: title })}</DialogTitle>
          <DialogDescription>{t("description")}</DialogDescription>
        </DialogHeader>
        {preview.isFetching && (
          <p className="flex items-center gap-2 text-sm text-nb-mute" role="status">
            <LoaderCircle className="size-4 animate-spin" aria-hidden /> {t("checking")}
          </p>
        )}
        {message && (
          <p role="alert" className="text-sm text-nb-accent-coral">
            {message}
          </p>
        )}
        {Boolean(preview.data?.blockers.length) && (
          <ul className="list-disc space-y-1 pl-5 text-sm text-nb-accent-coral">
            {preview.data?.blockers.map((reason) => (
              <li key={reason}>{reason}</li>
            ))}
          </ul>
        )}
        <DialogFooter className="flex-row justify-end gap-2 bg-transparent">
          <button
            type="button"
            disabled={deletion.isPending}
            onClick={() => setOpen(false)}
            className="rounded-full border border-nb-line px-4 py-2 text-sm font-semibold"
          >
            {t("cancel")}
          </button>
          <button
            type="button"
            disabled={
              !preview.data ||
              preview.isFetching ||
              preview.isError ||
              preview.data.blockers.length > 0 ||
              deletion.isPending
            }
            onClick={() => preview.data && deletion.mutate(preview.data.snapshot)}
            className="rounded-full bg-red-700 px-4 py-2 text-sm font-semibold text-white disabled:opacity-50"
          >
            {deletion.isPending
              ? t("working")
              : preview.data?.resuming
                ? t("resume")
                : t("confirm")}
          </button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
