"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useLocale, useTranslations } from "next-intl";
import { useState } from "react";
import { imagePostAssetUrl } from "@/features/image-posts/api/image-posts-api";
import { reviewImagePost } from "@/features/image-posts/image-posts-service";
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from "@/shared/components/ui/sheet";
import {
  cancelScheduleImageDelivery, getImageAgendaItem, getScheduleImageAccounts, scheduleImageDelivery,
  type ImageAgendaItem,
} from "../api/image-agenda-service";
import { boliviaLocal } from "../api/workflow-service";
import { SCHEDULE_ZONE } from "./ScheduleTimeline";

export function ImageAgendaDetails({ item, onClose }: { item: ImageAgendaItem; onClose: () => void }) {
  const t = useTranslations("schedule.v3");
  const client = useQueryClient();
  const locale = useLocale();
  const [slide, setSlide] = useState(0);
  const [chosen, setChosen] = useState<string[]>([]);
  const [when, setWhen] = useState("");
  const [confirmation, setConfirmation] = useState<string | null>(null);
  const itemQuery = useQuery({
    queryKey: ["scheduleImageItem", item.id],
    queryFn: ({ signal }) => getImageAgendaItem(item.id, signal),
    refetchInterval: 15000,
  });
  const row = itemQuery.data ?? item;
  const publicationId = row.publication_id ?? "";
  const revision = row.revision ?? 0;
  const schedulable = !!publicationId && row.can_schedule;
  const accounts = useQuery({
    queryKey: ["scheduleImageAccounts", publicationId],
    enabled: schedulable,
    queryFn: ({ signal }) => getScheduleImageAccounts(publicationId, signal),
  });

  const refresh = async () => {
    await Promise.all([
      client.invalidateQueries({ queryKey: ["scheduleImageAgenda"] }),
      client.invalidateQueries({ queryKey: ["scheduleImageItem", item.id] }),
    ]);
  };
  const available = (accounts.data?.accounts ?? []).flatMap((account) => {
    const formats = account.available_formats ?? account.supported_formats.filter((format) => format === row.format);
    const format = formats.includes(row.format) ? row.format : formats[0];
    const occupied = row.deliveries.some((delivery) =>
      account.platform === delivery.platform && account.alias === delivery.account_alias &&
      ["queued", "publishing", "published", "outcome_unknown"].includes(delivery.status),
    );
    return account.can_publish && format && !occupied ? [{ ...account, format }] : [];
  });
  const accountKey = (account: { platform: string; alias: string }) => `${account.platform}:${account.alias}`;
  const selected = available.filter((account) => chosen.includes(accountKey(account)));
  const mutation = useMutation({
    mutationFn: async ({ action, deliveryId }: { action: "approve" | "schedule" | "cancel"; deliveryId?: string }) => {
      if (action === "cancel" && deliveryId) return cancelScheduleImageDelivery(deliveryId);
      if (action === "approve") return reviewImagePost(publicationId, revision, "approve");
      return scheduleImageDelivery(publicationId, revision, selected.map((account) => ({
        platform: account.platform, account_alias: account.alias, format: account.format,
        scheduled_at: `${when}:00-04:00`, timezone: SCHEDULE_ZONE,
      })));
    },
    onSuccess: async (_, { action }) => {
      setConfirmation(null);
      if (action === "schedule") setChosen([]);
      await refresh();
    },
  });
  const time = new Intl.DateTimeFormat(locale, { dateStyle: "medium", timeStyle: "short", timeZone: SCHEDULE_ZONE });
  const assets = row.asset_ids ?? (row.cover_asset_id ? [row.cover_asset_id] : []);
  const index = Math.min(slide, assets.length - 1);
  const cover = publicationId && assets[index] ? imagePostAssetUrl(publicationId, assets[index]) : null;
  const canSubmit = selected.length > 0 && selected.length <= 4 && when > boliviaLocal() && !mutation.isPending;
  return (
    <Sheet open onOpenChange={(open) => !open && !mutation.isPending && onClose()}>
      <SheetContent className="schedule-v3-drawer">
        <SheetHeader>
          <SheetTitle>{row.title}</SheetTitle>
          <SheetDescription>{row.category_id} · {row.origin.toUpperCase()} · {row.format}</SheetDescription>
        </SheetHeader>
        {cover && (
          <div>
            {/* The image API streams the authenticated revision. */}
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img className="sc-cover" src={cover} alt={row.title} />
            {assets.length > 1 && <div className="sc-row sc-between mt-2">
              <button type="button" className="sc-chip" disabled={index === 0} onClick={() => setSlide(index - 1)}>{t("previous")}</button>
              <span className="sc-meta">{index + 1} / {assets.length}</span>
              <button type="button" className="sc-chip" disabled={index === assets.length - 1} onClick={() => setSlide(index + 1)}>{t("next")}</button>
            </div>}
          </div>
        )}
        <section className="sc-drawer-card">
          <h3>{t(`states.${row.state}`)}</h3>
          <p className="sc-meta">{t("updated")} · {time.format(new Date(row.updated_at))}</p>
          {row.completed_stages.length > 0 && <p className="sc-meta mt-2">{t("completedStages")} · {row.completed_stages.map((stage) => t.has(`imageStages.${stage}`) ? t(`imageStages.${stage}`) : stage).join(", ")}</p>}
          {publicationId && row.state === "review" && row.cover_asset_id && (
            <button type="button" className="sc-btn sc-gold mt-3" disabled={mutation.isPending} onClick={() => mutation.mutate({ action: "approve" })}>
              {t("approveRevision", { revision })}
            </button>
          )}
        </section>
        {row.deliveries.length > 0 && (
          <section className="sc-drawer-card">
            <h3>{t("deliveries")}</h3>
            {row.deliveries.map((delivery) => {
              const date = delivery.published_at ?? delivery.scheduled_at;
              return (
                <div key={delivery.delivery_id} className="sc-row sc-between border-b border-white/10 py-2">
                  <div>
                    <strong>{delivery.platform} · {delivery.account_alias}</strong>
                    <p className="sc-meta">{t.has(`deliveryStates.${delivery.status}`) ? t(`deliveryStates.${delivery.status}`) : delivery.status}{date ? ` · ${time.format(new Date(date))}` : ""}</p>
                  </div>
                  {delivery.status === "queued" && (
                    confirmation === delivery.delivery_id ? (
                      <div className="sc-row">
                        <button type="button" className="sc-chip" disabled={mutation.isPending} onClick={() => setConfirmation(null)}>{t("keep")}</button>
                        <button type="button" className="sc-chip sc-gold" disabled={mutation.isPending} onClick={() => mutation.mutate({ action: "cancel", deliveryId: delivery.delivery_id })}>{t("confirmCancel")}</button>
                      </div>
                    ) : (
                      <button type="button" className="sc-chip" onClick={() => setConfirmation(delivery.delivery_id)}>{t("cancelDelivery")}</button>
                    )
                  )}
                </div>
              );
            })}
          </section>
        )}
        {schedulable && (
          <form className="sc-drawer-card" onSubmit={(event) => {
            event.preventDefault();
            if (canSubmit) mutation.mutate({ action: "schedule" });
          }}>
            <h3>{t("scheduleImage")}</h3>
            {accounts.isLoading && <p role="status">{t("loading")}</p>}
            {accounts.isError && <p role="alert">{accounts.error.message}</p>}
            {accounts.isSuccess && !available.length && <p className="sc-meta">{t("noImageAccounts")}</p>}
            {available.length > 0 && (
              <>
                <fieldset className="grid gap-2">
                  <legend className="sc-meta mb-2">{t("channels")}</legend>
                  {available.map((account) => {
                    const key = accountKey(account);
                    const checked = chosen.includes(key);
                    return <label key={key} className="flex items-center gap-2">
                      <input type="checkbox" checked={checked} disabled={!checked && selected.length >= 4}
                        onChange={() => setChosen((values) => checked ? values.filter((id) => id !== key) : [...values, key])} />
                      {account.platform} · {account.name || account.alias} · {account.format}
                    </label>;
                  })}
                </fieldset>
                <label className="mt-3 grid gap-1">
                  <span className="sc-meta">{t("dateBolivia")}</span>
                  <input className="sc-field" type="datetime-local" value={when} min={boliviaLocal()} required onChange={(event) => setWhen(event.target.value)} />
                </label>
                <button type="submit" className="sc-btn sc-gold mt-3" disabled={!canSubmit}>{t("scheduleImage")}</button>
              </>
            )}
          </form>
        )}
        {itemQuery.isError && <p role="alert" className="text-red-200">{t("imageDetailError")}</p>}
        {mutation.error && <p role="alert" className="text-red-200">{mutation.error.message}</p>}
        {mutation.isSuccess && <p role="status" className="text-green-200">{t("saved")}</p>}
      </SheetContent>
    </Sheet>
  );
}
