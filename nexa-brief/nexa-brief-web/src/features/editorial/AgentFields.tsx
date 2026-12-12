"use client";

import { useTranslations } from "next-intl";
import type { AgentCapability, AgentOptions } from "./client";

const FIELD = "w-full rounded-lg border border-nb-line bg-white px-2 py-2 text-sm text-nb-ink";

export function AgentFields({
  agents,
  value,
  onChange,
}: {
  agents: AgentCapability[];
  value: AgentOptions;
  onChange: (value: AgentOptions) => void;
}) {
  const t = useTranslations("editorial");
  const providers = agents.filter((a) => a.available);
  const selected = providers.find((a) => a.provider === value.provider);
  return (
    <div className="grid gap-2 text-left sm:grid-cols-3">
      <label className="text-xs">
        {t("agent")}
        <select
          className={FIELD}
          value={value.provider}
          onChange={(event) => {
            const next = providers.find((a) => a.provider === event.target.value);
            onChange({
              provider: next?.provider ?? "",
              model: next?.models[0] ?? "",
              effort: next?.reasoning_efforts.includes("high")
                ? "high"
                : (next?.reasoning_efforts[0] ?? ""),
            });
          }}
        >
          <option value="">{t("choose")}</option>
          {providers.map((a) => (
            <option key={a.provider} value={a.provider}>
              {a.provider}
            </option>
          ))}
        </select>
      </label>
      <label className="text-xs">
        {t("model")}
        <select
          className={FIELD}
          value={value.model}
          disabled={!selected}
          onChange={(e) => onChange({ ...value, model: e.target.value })}
        >
          <option value="">{t("choose")}</option>
          {selected?.models.map((model) => (
            <option key={model}>{model}</option>
          ))}
        </select>
      </label>
      <label className="text-xs">
        {t("effort")}
        <select
          className={FIELD}
          value={value.effort}
          disabled={!selected}
          onChange={(e) => onChange({ ...value, effort: e.target.value })}
        >
          <option value="">{t("choose")}</option>
          {selected?.reasoning_efforts.map((effort) => (
            <option key={effort}>{effort}</option>
          ))}
        </select>
      </label>
    </div>
  );
}
