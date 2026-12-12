"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Archive } from "lucide-react";
import {
  deletePromoSession,
  promoSessionKey,
  promoSessionsKey,
  type PromoSession,
} from "../../api/promo-service";
import { DeletePreparedVideoDialog } from "@/features/video-projects/components/DeletePreparedVideoDialog";
import { draftsKey } from "../../hooks/useDraft";

import { DELETE_PROJECT_CLASS } from "./DeletePrototypeButton";

export function DeletePromoSessionButton({
  session,
  name,
}: {
  session: PromoSession;
  name: string;
}) {
  const client = useQueryClient();
  const refresh = () => {
    client.removeQueries({ queryKey: promoSessionKey(session.session_id) });
    void client.invalidateQueries({ queryKey: promoSessionsKey(session.template_id) });
    void client.invalidateQueries({ queryKey: draftsKey(session.template_id) });
  };
  const remove = useMutation({
    mutationFn: () => deletePromoSession(session.session_id),
    onSuccess: refresh,
  });
  return (
    <span className="flex shrink-0 items-center gap-1">
      <button
        type="button"
        aria-label={`Archivar prototipo: ${name}`}
        title="Archivar prototipo"
        disabled={remove.isPending || session.state === "queued" || session.state === "running"}
        onClick={() => {
          if (
            window.confirm(
              `¿Archivar «${name}» de la lista de prototipos? Se conservarán sus archivos y revisiones.`,
            )
          )
            remove.mutate();
        }}
        className="rounded-full p-2 text-nb-mute hover:bg-nb-bg-2 hover:text-nb-accent-coral disabled:opacity-40"
      >
        <Archive className="size-3.5" />
      </button>
      <DeletePreparedVideoDialog
        kind="promo"
        projectId={session.session_id}
        name={name}
        disabled={remove.isPending || session.state === "queued" || session.state === "running"}
        className={DELETE_PROJECT_CLASS}
        onDeleted={refresh}
      />
      {remove.error && (
        <span role="alert" className="block text-xs text-nb-accent-coral">
          {remove.error.message}
        </span>
      )}
    </span>
  );
}
