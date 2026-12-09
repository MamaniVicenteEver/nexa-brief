"use client";

import { Clock3 } from "lucide-react";
import { useTranslations } from "next-intl";
import { useEffect, useState, type ReactNode } from "react";
import { boliviaLocal } from "../api/workflow-service";

export function ScheduleHeader({ media, actions, active = true, images = false }: {
  media?: ReactNode;
  actions?: ReactNode;
  active?: boolean;
  images?: boolean;
}) {
  const t = useTranslations("schedule.v3");
  const [clock, setClock] = useState("");
  useEffect(() => {
    if (!active) return;
    const update = () => setClock(boliviaLocal().slice(11, 16));
    update();
    const timer = window.setInterval(update, 15000);
    return () => window.clearInterval(timer);
  }, [active]);
  return (
    <header className="sc-hero">
      <div>
        <div className="sc-eyebrow">{t("eyebrow")} <span className="sc-clock"><Clock3 className="mr-1 inline" size={11} />{clock || "–:–"} {t("zone")}</span></div>
        <h1>{t("title")} <span className="sc-editorial">{t(images ? "imageSubtitle" : "videoSubtitle")}</span></h1>
      </div>
      <div className="sc-row">{media}{actions}</div>
    </header>
  );
}
