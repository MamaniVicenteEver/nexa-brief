"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { useState } from "react";
import { httpClient } from "@/infrastructure/api/http-client";
import { destinationKey, destinationUrl, type Destination, type Destinations } from "@/features/schedule/api/language-publications";

export function LanguageDestinations({ categories }: { categories: { id: string; label: string }[] }) {
  const t = useTranslations("schedule.language");
  const cache = useQueryClient();
  const [category, setCategory] = useState("");
  const [changes, setChanges] = useState<Destinations["assignments"]>();
  const query = useQuery({
    queryKey: [...destinationKey, category], enabled: Boolean(category),
    queryFn: ({ signal }) => httpClient<Destinations>(destinationUrl(category), { signal }),
  });
  const save = useMutation({
    mutationFn: () => httpClient<Destinations>(destinationUrl(category), { method: "PUT", body: { assignments: changes } }),
    onSuccess: (value) => {
      cache.setQueryData([...destinationKey, value.category], value);
      void cache.invalidateQueries({ queryKey: ["language-publications"] });
      setChanges(undefined);
    },
  });
  const assignments = changes ?? query.data?.assignments ?? {};
  function change(locale: string, target: Destination, add: boolean) {
    const members = assignments[locale] ?? [];
    const rest = members.filter((a) => a.platform !== target.platform || a.target_id !== target.target_id);
    setChanges({ ...assignments, [locale]: add ? [...rest, target] : rest });
  }
  if (!categories.length) return null;
  return (
    <details className="rounded-xl border border-nb-line bg-nb-surface px-4 py-3">
      <summary className="cursor-pointer font-semibold">{t("destinations")}</summary>
      <div className="mt-3 grid gap-3">
        <label className="grid gap-1 text-sm">
          {t("category")}
          <select className="max-w-md rounded-lg border border-nb-line p-2" value={category}
            disabled={save.isPending} onChange={(event) => { setCategory(event.target.value); setChanges(undefined); save.reset(); }}>
            <option value="">{t("select")}</option>
            {categories.map((item) => <option key={item.id} value={item.id}>{item.label}</option>)}
          </select>
        </label>
        {query.data?.markets.map((market) => (
          <fieldset key={market.locale} className="rounded-lg border border-nb-line px-3 pb-2">
            <legend className="px-1 text-sm font-semibold">{market.name} · {market.locale}</legend>
            <div className="flex flex-wrap gap-x-4 gap-y-1">
              {query.data.accounts.map((account) => {
                const contains = (members: Destination[]) => members.some((a) =>
                  a.platform === account.platform && a.target_id === account.target_id);
                const chosen = contains(assignments[market.locale] ?? []);
                const elsewhere = Object.entries(assignments).some(([key, members]) => key !== market.locale && contains(members));
                return <label key={`${account.platform}:${account.target_id}`} className="flex gap-1.5 text-xs">
                  <input type="checkbox" checked={chosen} disabled={save.isPending || elsewhere}
                    onChange={(e) => change(market.locale, { platform: account.platform, target_id: account.target_id }, e.target.checked)} />
                  {account.display_name} · {account.platform}
                </label>;
              })}
            </div>
          </fieldset>
        ))}
        {(query.error || save.error) && <p role="alert" className="text-sm">{(query.error ?? save.error)?.message}</p>}
        {query.data && <button type="button" className="nb-btn-pill w-fit px-3 py-2 text-sm disabled:opacity-50"
          disabled={!changes || save.isPending} onClick={() => save.mutate()}>{t("saveAccounts")}</button>}
      </div>
    </details>
  );
}
