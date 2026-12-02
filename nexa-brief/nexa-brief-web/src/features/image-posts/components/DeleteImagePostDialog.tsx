"use client";

import { LoaderCircle, Trash2 } from "lucide-react";
import { useTranslations } from "next-intl";
import { useEffect } from "react";
import { useImagePostActions, useImagePostDeletionPreview } from "../hooks/useImagePosts";
import {
	Dialog,
	DialogContent,
	DialogDescription,
	DialogFooter,
	DialogHeader,
	DialogTitle,
} from "@/shared/components/ui/dialog";

export function DeleteImagePostDialog({
	postId,
	open,
	onOpenChange,
	onDeleted,
}: {
	postId: string | null;
	open: boolean;
	onOpenChange: (open: boolean) => void;
	onDeleted: () => void;
}) {
	const t = useTranslations("imagePosts.delete");
	const query = useImagePostDeletionPreview(postId, open);
	const actions = useImagePostActions();
	const resetDelete = actions.deleteMutation.reset;
	useEffect(() => {
		if (open) resetDelete();
	}, [open, resetDelete]);
	const preview = query.data;
	const blocked = Boolean(preview?.blockers.length);
	const previewReady = Boolean(preview && !query.isFetching && !query.isError);
	const blockerMessage = (blocker: string) => {
		switch (blocker) {
			case "rendering_in_progress":
				return t("blockers.rendering_in_progress");
			case "publishing_in_progress":
				return t("blockers.publishing_in_progress");
			case "delivery_outcome_unknown":
				return t("blockers.delivery_outcome_unknown");
			case "delivery_retryable":
				return t("blockers.delivery_retryable");
			default:
				return blocker;
		}
	};

	async function confirmDelete() {
		if (!postId || !preview || blocked) return;
		try {
			await actions.deleteMutation.mutateAsync({
				postId,
				snapshot: preview.snapshot,
			});
			onOpenChange(false);
			onDeleted();
		} catch {
			// React Query retains the API error for the inline message below.
		}
	}

	const error = actions.deleteMutation.error ?? query.error;
	const errorMessage = error instanceof Error ? error.message : null;

	return (
		<Dialog open={open} onOpenChange={onOpenChange}>
			<DialogContent className="max-w-lg rounded-2xl border border-red-200 bg-white p-5 text-nb-ink">
				<DialogHeader>
					<DialogTitle>{t("title", { title: preview?.title ?? postId ?? "" })}</DialogTitle>
					<DialogDescription>{t("description")}</DialogDescription>
				</DialogHeader>

				{query.isPending || query.isFetching ? (
					<div className="flex items-center gap-2 py-4 text-sm text-nb-mute">
						<LoaderCircle className="size-4 animate-spin" aria-hidden />
						{t("loading")}
					</div>
				) : preview ? (
					<div className="space-y-3 text-sm">
						<p className="rounded-lg bg-red-50 p-3 text-red-950">
							{t("summary", {
								revisions: preview.revisionCount,
								slides: preview.slideCount,
								assets: preview.assetCount,
							})}
						</p>
						{preview.remoteDestinations.length > 0 && (
							<p className="rounded-lg border border-amber-300 bg-amber-50 p-3 text-amber-950">
								{t("remoteNotice", {
									destinations: preview.remoteDestinations
										.map((item) => `${item.platform} · ${item.accountAlias}`)
										.join(", "),
								})}
							</p>
						)}
						{blocked && (
							<div className="space-y-1 rounded-lg border border-amber-300 bg-amber-50 p-3 text-amber-950">
						{preview.blockers.map((blocker) => (
							<p key={blocker}>
								{blockerMessage(blocker)}
							</p>
						))}
							</div>
						)}
						{errorMessage && (
							<p role="alert" className="text-sm text-red-700">{errorMessage}</p>
						)}
					</div>
				) : (
					<p role="alert" className="py-3 text-sm text-red-700">
							{errorMessage || t("loadError")}
					</p>
				)}

				<DialogFooter>
					<button
						type="button"
						onClick={() => onOpenChange(false)}
						disabled={actions.deleteMutation.isPending}
						className="nb-btn-secondary rounded-full px-4 py-2 text-sm font-semibold"
					>
						{t("cancel")}
					</button>
					<button
						type="button"
						onClick={() => void confirmDelete()}
						disabled={!previewReady || blocked || actions.deleteMutation.isPending}
						className="inline-flex items-center justify-center gap-2 rounded-full bg-red-700 px-4 py-2 text-sm font-bold text-white hover:bg-red-800 disabled:cursor-not-allowed disabled:opacity-50"
					>
						{actions.deleteMutation.isPending ? (
							<LoaderCircle className="size-4 animate-spin" aria-hidden />
						) : (
							<Trash2 className="size-4" aria-hidden />
						)}
						{actions.deleteMutation.isPending ? t("working") : t("confirm")}
					</button>
				</DialogFooter>
			</DialogContent>
		</Dialog>
	);
}
