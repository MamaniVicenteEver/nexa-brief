"""Coordinate complete removal of one image post and its owned artifacts."""
from __future__ import annotations

import hashlib
import hmac
import json
import re
from typing import Any

from src.config.media_paths import image_key
from src.core.image_posts.agent_jobs import ImageAgentJobs
from src.core.image_posts.errors import ImagePostError
from src.core.image_posts.models import DeliveryStatus, PostStatus, PublicationRecord
from src.core.image_posts.service import ImagePostService


_POST_ID = re.compile(r"^img_[0-9a-f]{32}$")
_REMOTE_REMOVAL = {DeliveryStatus.PUBLISHED, DeliveryStatus.REMOVAL_PENDING_MANUAL}
_SAFE_DELIVERY_END = {
    DeliveryStatus.REMOVED,
    DeliveryStatus.REMOVED_API,
    DeliveryStatus.REMOVED_MANUALLY,
    DeliveryStatus.CANCELLED,
    DeliveryStatus.FAILED_PERMANENT,
}
_BLOCKER_MESSAGES = {
    "rendering_in_progress": "Hay una exportación de imágenes en curso",
    "publishing_in_progress": "Hay una publicación en curso",
    "delivery_outcome_unknown": "Hay una entrega pendiente de conciliación",
    "delivery_retryable": "Hay una entrega reintentable que debe resolverse primero",
}


class ImagePostDeletionService:
    """Application service for previewing and purging every revision of a post."""

    def __init__(self, publications: ImagePostService) -> None:
        self.publications = publications
        data_dir = getattr(publications.material_source, "data_dir", None)
        self.agent_jobs = ImageAgentJobs(data_dir)

    def preview(self, post_id: str) -> dict[str, Any]:
        if not _POST_ID.fullmatch(post_id):
            raise ImagePostError("INVALID_POST_ID", "El identificador del post no es válido", 422)
        records = self.publications.repository.records_for_post(post_id)
        if not records:
            raise ImagePostError("IMAGE_POST_NOT_FOUND", "Publicación de imagen no encontrada", 404)

        blockers = self._blockers(records)
        assets = {asset.storage_key for record in records for asset in self._assets(record)}
        destinations = {
            (delivery.platform, delivery.account_alias)
            for record in records for delivery in record.deliveries
            if delivery.status in _REMOTE_REMOVAL
        }
        latest = max(records, key=lambda row: (row.revision, row.created_at))
        snapshot = self._snapshot(records)
        return {
            "post_id": post_id,
            "title": latest.editorial.title,
            "category_id": latest.editorial.category_id,
            "revision_count": len(records),
            "slide_count": sum(len(record.technical.slides) for record in records),
            "asset_count": len(assets),
            "remote_destinations": [
                {"platform": platform, "account_alias": alias}
                for platform, alias in sorted(destinations)
            ],
            "blockers": blockers,
            "snapshot": snapshot,
        }

    async def delete(self, post_id: str, confirmation_snapshot: str) -> dict[str, Any]:
        preview = self.preview(post_id)
        if not confirmation_snapshot or preview["snapshot"] != confirmation_snapshot:
            raise ImagePostError(
                "IMAGE_POST_CHANGED", "El post cambió; vuelve a revisar la confirmación", 409
            )
        if preview["blockers"]:
            raise ImagePostError(
                "IMAGE_POST_DELETE_BLOCKED",
                "; ".join(_BLOCKER_MESSAGES.get(code, code) for code in preview["blockers"]),
                409,
            )

        records = self.publications.repository.records_for_post(post_id)
        # Cancel queued deliveries and remove already-published copies before erasing
        # the local source of truth. Unknown/in-flight outcomes are blocked in preview.
        for record in records:
            cancelled = await self.publications._cancel_queued_deliveries(record)
            if cancelled != record.deliveries:
                record = await self.publications.repository.update(
                    record.publication_id,
                    {"deliveries": [delivery.model_dump(mode="json") for delivery in cancelled]},
                    record.record_version,
                )
            if any(delivery.status in _REMOTE_REMOVAL for delivery in record.deliveries):
                await self.publications.remove_publication(
                    record.publication_id,
                    "Eliminación confirmada desde la galería de imágenes",
                    self.publications._publisher(),
                )
                record = self.publications.repository.get(record.publication_id)
                if record is None:
                    raise ImagePostError("IMAGE_POST_CHANGED", status_code=409)
                if any(delivery.status not in _SAFE_DELIVERY_END for delivery in record.deliveries):
                    raise ImagePostError(
                        "REMOTE_REMOVAL_INCOMPLETE",
                        "Una entrega requiere conciliación o retirada manual; se conservaron los archivos locales",
                        409,
                    )

        records = self.publications.repository.records_for_post(post_id)
        blockers = self._blockers(records)
        if blockers:
            raise ImagePostError(
                "IMAGE_POST_DELETE_BLOCKED",
                "; ".join(_BLOCKER_MESSAGES.get(code, code) for code in blockers),
                409,
            )
        self._ensure_assets_are_owned(records, post_id)

        # Validate every revision before purging the first one. This avoids a
        # half-deleted post if a later revision has a changed or missing asset.
        self._ensure_assets_are_intact(records)

        publication_ids = {record.publication_id for record in records}
        job_ids = {
            record.editorial.source_id for record in records
            if record.editorial.source_id and record.editorial.source_kind == "topic"
        }
        trace_folders = [self.publications.trace_folder(record) for record in records]
        resource_keys = set()
        for record in records:
            sample_key = image_key(
                record.editorial.category_id, post_id, record.publication_id, "resource"
            )
            resource_keys.add("/".join(sample_key.split("/")[:3] + ["RESOURCES.md"]))
        for folder in trace_folders:
            validate_trace_folder = getattr(self.publications.media, "validate_trace_folder", None)
            if validate_trace_folder:
                validate_trace_folder(folder)
        for resources_key in resource_keys:
            path_resolver = getattr(self.publications.media, "_path", None)
            if path_resolver:
                path_resolver(resources_key)
        asset_count = len({asset.storage_key for record in records for asset in self._assets(record)})

        for record in records:
            if any(delivery.status not in _SAFE_DELIVERY_END for delivery in record.deliveries):
                raise ImagePostError(
                    "IMAGE_POST_DELETE_BLOCKED",
                    "Hay una entrega que todavía no está cancelada o retirada",
                    409,
                )
            await self.publications.purge_publication(
                record.publication_id, policy="authorized_legal_purge"
            )

        trace_files = 0
        delete_trace_folder = getattr(self.publications.media, "delete_trace_folder", None)
        if delete_trace_folder:
            for folder in trace_folders:
                trace_files += delete_trace_folder(folder)

        for resources_key in resource_keys:
            self.publications.media.delete(resources_key)
        removed_jobs = await self.agent_jobs.delete_for_publications(publication_ids, job_ids)

        remaining = self.publications.repository.records_for_post(post_id)
        if remaining:
            raise ImagePostError(
                "IMAGE_POST_PURGE_INCOMPLETE", "Quedaron revisiones del post; vuelve a intentar la purga", 500
            )
        return {
            "post_id": post_id,
            "deleted_revisions": len(records),
            "deleted_assets": asset_count,
            "deleted_trace_files": trace_files,
            "deleted_agent_jobs": removed_jobs,
        }

    @staticmethod
    def _assets(record: PublicationRecord) -> list[Any]:
        return [
            *record.technical.slides,
            *(slide for artwork in record.technical.format_exports.values() for slide in artwork.slides),
            *(slide for delivery in record.deliveries for slide in delivery.slides),
            *([record.technical.reel] if record.technical.reel else []),
        ]

    @staticmethod
    def _blockers(records: list[PublicationRecord]) -> list[str]:
        blockers: list[str] = []
        if any(record.status == PostStatus.RENDERING for record in records):
            blockers.append("rendering_in_progress")
        active = {
            DeliveryStatus.PUBLISHING: "publishing_in_progress",
            DeliveryStatus.OUTCOME_UNKNOWN: "delivery_outcome_unknown",
        }
        for record in records:
            blockers.extend(
                message for delivery in record.deliveries
                if (message := active.get(delivery.status)) is not None
            )
            if any(delivery.status == DeliveryStatus.FAILED_RETRYABLE for delivery in record.deliveries):
                blockers.append("delivery_retryable")
        return list(dict.fromkeys(blockers))

    def _ensure_assets_are_owned(self, records: list[PublicationRecord], post_id: str) -> None:
        target_ids = {record.publication_id for record in records}
        target_keys = {asset.storage_key for record in records for asset in self._assets(record)}
        page = self.publications.repository.list({}, limit=100, sort="desc")
        cursor = None
        while True:
            for summary in page.items:
                if summary.get("publication_id") in target_ids:
                    continue
                other = self.publications.repository.get(summary["publication_id"])
                if not other or other.post_id == post_id:
                    continue
                if target_keys.intersection(asset.storage_key for asset in self._assets(other)):
                    raise ImagePostError(
                        "SHARED_IMAGE_ASSET",
                        "Un archivo está compartido con otro post; se canceló la purga para protegerlo",
                        409,
                    )
            if not page.next_cursor:
                break
            cursor = page.next_cursor
            page = self.publications.repository.list({}, limit=100, cursor=cursor, sort="desc")

    def _ensure_assets_are_intact(self, records: list[PublicationRecord]) -> None:
        for record in records:
            for asset in self._assets(record):
                try:
                    stream = self.publications.media.get(asset.storage_key)
                except FileNotFoundError:
                    continue
                data = stream if isinstance(stream, bytes) else stream.read()
                if asset.sha256 and not hmac.compare_digest(
                    hashlib.sha256(data).hexdigest(), asset.sha256.lower()
                ):
                    raise ImagePostError(
                        "PURGE_MEDIA_CHANGED",
                        "No se purgó un medio cuyo hash cambió",
                        409,
                    )

    @staticmethod
    def _snapshot(records: list[PublicationRecord]) -> str:
        content = [
            {
                "publication_id": record.publication_id,
                "record_version": record.record_version,
                "revision": record.revision,
                "status": record.status.value,
                "deliveries": [
                    {"delivery_id": delivery.delivery_id, "status": delivery.status.value}
                    for delivery in record.deliveries
                ],
            }
            for record in records
        ]
        payload = json.dumps(content, sort_keys=True, separators=(",", ":")).encode()
        return hashlib.sha256(payload).hexdigest()
