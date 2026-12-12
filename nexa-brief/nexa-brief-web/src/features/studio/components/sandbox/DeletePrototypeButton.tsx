"use client";

import { useQueryClient } from "@tanstack/react-query";
import { DeletePreparedVideoDialog } from "@/features/video-projects/components/DeletePreparedVideoDialog";
import { draftKey, draftsKey, isDraftRunning } from "../../hooks/useDraft";
import type { Draft } from "../../types";

export const DELETE_PROJECT_CLASS =
  "shrink-0 rounded-full p-2 text-sm text-nb-mute hover:bg-nb-bg-2 hover:text-nb-accent-coral disabled:opacity-40";

export function DeletePrototypeButton({
  draft,
  disabled = false,
}: {
  draft: Draft;
  disabled?: boolean;
}) {
  const client = useQueryClient();
  if (draft.original || draft.status === "rendered") return null;
  return (
    <DeletePreparedVideoDialog
      kind="draft"
      projectId={draft.draftId}
      name={draft.name || draft.details?.songName || ""}
      disabled={disabled || isDraftRunning(draft)}
      className={DELETE_PROJECT_CLASS}
      onDeleted={() => {
        client.removeQueries({ queryKey: draftKey(draft.draftId) });
        void client.invalidateQueries({ queryKey: draftsKey(draft.templateId) });
      }}
    />
  );
}
