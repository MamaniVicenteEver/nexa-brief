"use client";

import { useTranslations } from "next-intl";
import { useState } from "react";
import { AgentFields } from "@/features/editorial/AgentFields";
import {
  activeEditorial,
  EMPTY_AGENT,
  useEditorialCapabilities,
  useEditorialJob,
  validAgent,
} from "@/features/editorial/client";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/shared/components/ui/dialog";

export function McpImageDialog({
  category,
  open,
  onClose,
  onReview,
}: {
  category: string;
  open: boolean;
  onClose: () => void;
  onReview: (postId: string) => void;
}) {
  const t = useTranslations("editorial");
  const capabilities = useEditorialCapabilities(category, open);
  const agents = capabilities.data?.shared_executor ? capabilities.data.agents : [];
  const designs = capabilities.data?.image_designs ?? [];
  const [agent, setAgent] = useState(EMPTY_AGENT);
  const [designId, setDesignId] = useState("");
  const [formatId, setFormatId] = useState("");
  const [postType, setPostType] = useState("image");
  const [topic, setTopic] = useState("");
  const design = designs.find((d) => d.id === designId) ?? designs[0];
  const format = design?.formats.includes(formatId) ? formatId : design?.formats[0];
  const kind = design?.post_types.includes(postType) ? postType : "image";
  const { create, job, poll, retry, reset } = useEditorialJob(
    "images",
    category,
    open && agents.some((a) => a.available),
  );
  const busy = create.isPending || activeEditorial(job);
  const valid = design && format && topic.trim().length >= 5 && validAgent(agent, agents);
  return (
    <Dialog
      open={open}
      onOpenChange={(next) => {
        if (!next) onClose();
      }}
    >
      <DialogContent className="max-h-[90dvh] overflow-auto">
        <DialogHeader>
          <DialogTitle>{t("imageTitle")}</DialogTitle>
          <DialogDescription>{t("imageDescription")}</DialogDescription>
        </DialogHeader>
        {capabilities.isPending && <p role="status">{t("loading")}</p>}
        {capabilities.isError && (
          <button type="button" onClick={() => void capabilities.refetch()}>
            {t("checkError")} {t("tryAgain")}
          </button>
        )}
        {capabilities.data && !designs.length && <p>{t("imageUnsupported")}</p>}
        {design && !agents.some((a) => a.available) && <p>{t("unavailable")}</p>}
        {job?.error && <p role="alert">{job.error}</p>}
        {create.error && <p role="alert">{create.error.message}</p>}
        {poll.isError && (
          <button type="button" onClick={() => void poll.refetch()}>
            {t("tryAgain")}
          </button>
        )}
        {busy && <p role="status">{t("working")}</p>}
        {job?.state === "completed" && job.post_id && (
          <button
            type="button"
            className="nb-btn-pill p-2"
            onClick={() => {
              if (!job.post_id) return;
              onReview(job.post_id);
              reset();
            }}
          >
            {t("viewImage")}
          </button>
        )}
        {design && !busy && job?.state !== "completed" && (
          <form
            className="space-y-3 [&_label]:block [&_select]:rounded-lg [&_select]:border [&_select]:p-2"
            onSubmit={(e) => {
              e.preventDefault();
              if (!valid) return;
              if (job?.state === "failed") retry();
              create.mutate({
                agent,
                image: {
                  category_id: category,
                  design_id: design.id,
                  topic: topic.trim(),
                  format,
                  post_type: kind,
                },
              });
            }}
          >
            <label>
              {t("design")}{" "}
              <select value={design.id} onChange={(e) => setDesignId(e.target.value)}>
                {designs.map((item) => (
                  <option key={item.id} value={item.id}>
                    {item.name}
                  </option>
                ))}
              </select>
            </label>
            <label>
              {t("format")}{" "}
              <select value={format} onChange={(e) => setFormatId(e.target.value)}>
                {design.formats.map((item) => (
                  <option key={item}>{item}</option>
                ))}
              </select>
            </label>
            <label>
              <select
                aria-label={t("imageTitle")}
                value={kind}
                onChange={(e) => setPostType(e.target.value)}
              >
                {design.post_types.map((item) => (
                  <option value={item} key={item}>
                    {item === "carousel" ? t("carousel") : t("image")}
                  </option>
                ))}
              </select>
            </label>
            <label>
              {t("topic")}
              <input
                className="block w-full rounded-lg border p-2"
                value={topic}
                onChange={(e) => setTopic(e.target.value)}
                required
                minLength={5}
                maxLength={200}
              />
            </label>
            <AgentFields agents={agents} value={agent} onChange={setAgent} />
            <button type="submit" className="nb-btn-pill p-2 disabled:opacity-50" disabled={!valid}>
              {t("create")}
            </button>
          </form>
        )}
      </DialogContent>
    </Dialog>
  );
}
