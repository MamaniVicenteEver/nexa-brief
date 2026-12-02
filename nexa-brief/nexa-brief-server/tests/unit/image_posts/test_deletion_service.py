from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

from src.core.image_posts.deletion import ImagePostDeletionService
from src.core.image_posts.errors import ImagePostError
from src.core.image_posts.models import PostStatus
from src.presentation.api.image_post_access import ImageSession
from src.presentation.api.routers import image_posts
from src.presentation.api.schemas.image_posts_schema import ImagePostDeletionRequest


POST_ID = "img_" + "a" * 32
NOW = datetime(2026, 11, 30, 12, 0, tzinfo=timezone.utc)


class FakeRepository:
    def __init__(self, records):
        self.records = {row.publication_id: row for row in records}
        self.other_records = {}

    def records_for_post(self, post_id):
        return sorted(
            (row for row in self.records.values() if row.post_id == post_id),
            key=lambda row: row.revision,
        )

    def list(self, *_args, **_kwargs):
        items = [{"publication_id": row.publication_id} for row in self.other_records.values()]
        return SimpleNamespace(items=items, next_cursor=None)

    def get(self, publication_id):
        return self.other_records.get(publication_id) or self.records.get(publication_id)

    async def delete(self, publication_id, _policy):
        return self.records.pop(publication_id, None) is not None


class FakeMedia:
    def __init__(self, root: Path, assets: dict[str, bytes]):
        self.root = root
        self.trace_root = root / "traces"
        self.assets = assets
        self.deleted = []
        self.trace_root.mkdir(parents=True)

    def get(self, key):
        if key not in self.assets:
            raise FileNotFoundError(key)
        return self.assets[key]

    def delete(self, key, _digest=None):
        self.deleted.append(key)
        return self.assets.pop(key, None) is not None

    def validate_trace_folder(self, folder):
        resolved = Path(folder).resolve(strict=False)
        if not resolved.is_relative_to(self.trace_root.resolve()):
            raise ValueError("Trace folder outside root")
        if Path(folder).is_symlink():
            raise ValueError("Trace folder is a symlink")

    def delete_trace_folder(self, folder):
        self.validate_trace_folder(folder)
        folder = Path(folder)
        if not folder.exists():
            return 0
        files = list(folder.rglob("*"))
        if any(path.is_symlink() for path in files):
            raise ValueError("Trace contains a symlink")
        count = 0
        for path in sorted(files, reverse=True):
            if path.is_file():
                path.unlink()
                count += 1
            elif path.is_dir():
                path.rmdir()
        folder.rmdir()
        return count


class FakePublicationService:
    def __init__(self, repository, media, root):
        self.repository = repository
        self.media = media
        self.material_source = SimpleNamespace(data_dir=root)
        self.purged = []

    def trace_folder(self, record):
        return self.media.trace_root / record.publication_id

    async def _cancel_queued_deliveries(self, record):
        return record.deliveries

    def _publisher(self):
        return None

    async def remove_publication(self, *_args):
        raise AssertionError("These drafts have no remote deliveries")

    async def purge_publication(self, publication_id, *, policy):
        record = self.repository.get(publication_id)
        for asset in ImagePostDeletionService._assets(record):
            self.media.delete(asset.storage_key, asset.sha256)
        deleted = await self.repository.delete(publication_id, policy)
        self.purged.append(publication_id)
        return deleted


def _record(publication_id: str, revision: int, *, status=PostStatus.READY_FOR_REVIEW, storage_key=None):
    key = storage_key or f"images/nodetech/{POST_ID}/{publication_id}/asset_slide_01.jpg"
    payload = f"rendered image {publication_id}".encode()
    slide = SimpleNamespace(storage_key=key, sha256=hashlib.sha256(payload).hexdigest())
    return SimpleNamespace(
        publication_id=publication_id,
        post_id=POST_ID,
        record_version=1,
        revision=revision,
        created_at=NOW,
        status=status,
        deliveries=[],
        editorial=SimpleNamespace(
            title="Kellton anuncia un proyecto para salud",
            category_id="node_tech",
            source_kind="topic",
            source_id="ijob_" + "b" * 32,
        ),
        technical=SimpleNamespace(
            slides=[slide],
            format_exports={},
            reel=None,
        ),
        asset_bytes=payload,
    )


@pytest.fixture
def deletion_service(tmp_path, monkeypatch):
    records = [_record("pub_" + "1" * 32, 1), _record("pub_" + "2" * 32, 2)]
    assets = {
        asset.storage_key: record.asset_bytes
        for record in records
        for asset in ImagePostDeletionService._assets(record)
    }
    repository = FakeRepository(records)
    media = FakeMedia(tmp_path, assets)
    for record in records:
        trace = media.trace_root / record.publication_id
        trace.mkdir()
        (trace / "trace.json").write_text("private trace")

    removed_jobs = []

    class FakeImageAgentJobs:
        def __init__(self, _data_dir):
            pass

        async def delete_for_publications(self, publication_ids, job_ids):
            removed_jobs.append((publication_ids, job_ids))
            return 1

    monkeypatch.setattr("src.core.image_posts.deletion.ImageAgentJobs", FakeImageAgentJobs)
    service = FakePublicationService(repository, media, tmp_path)
    return ImagePostDeletionService(service), repository, media, removed_jobs


@pytest.mark.asyncio
async def test_delete_purges_every_revision_asset_trace_and_agent_job(deletion_service):
    deletion, repository, media, removed_jobs = deletion_service
    preview = deletion.preview(POST_ID)

    assert preview["revision_count"] == 2
    assert preview["slide_count"] == 2
    assert preview["asset_count"] == 2
    assert preview["blockers"] == []

    result = await deletion.delete(POST_ID, preview["snapshot"])

    assert result == {
        "post_id": POST_ID,
        "deleted_revisions": 2,
        "deleted_assets": 2,
        "deleted_trace_files": 2,
        "deleted_agent_jobs": 1,
    }
    assert repository.records_for_post(POST_ID) == []
    assert repository.records == {}
    assert media.assets == {}
    assert len(media.deleted) == 3  # Two rendered assets and one shared RESOURCES.md file.
    assert not list(media.trace_root.iterdir())
    assert removed_jobs == [
        (
            {"pub_" + "1" * 32, "pub_" + "2" * 32},
            {"ijob_" + "b" * 32},
        )
    ]


@pytest.mark.asyncio
async def test_delete_rejects_stale_confirmation_without_purging(deletion_service):
    deletion, repository, _media, _jobs = deletion_service
    preview = deletion.preview(POST_ID)
    repository.records["pub_" + "1" * 32].record_version = 2

    with pytest.raises(ImagePostError, match="cambió"):
        await deletion.delete(POST_ID, preview["snapshot"])

    assert len(repository.records) == 2


@pytest.mark.asyncio
async def test_delete_blocks_rendering_and_preserves_files(deletion_service):
    deletion, repository, _media, _jobs = deletion_service
    repository.records["pub_" + "1" * 32].status = PostStatus.RENDERING
    preview = deletion.preview(POST_ID)

    assert preview["blockers"] == ["rendering_in_progress"]
    with pytest.raises(ImagePostError, match="exportación"):
        await deletion.delete(POST_ID, preview["snapshot"])
    assert len(repository.records) == 2


@pytest.mark.asyncio
async def test_delete_protects_an_asset_shared_with_another_post(deletion_service):
    deletion, repository, media, _jobs = deletion_service
    first = repository.records["pub_" + "1" * 32]
    shared = _record("pub_" + "3" * 32, 1, storage_key=first.technical.slides[0].storage_key)
    shared.post_id = "img_" + "c" * 32
    repository.other_records[shared.publication_id] = shared
    preview = deletion.preview(POST_ID)

    with pytest.raises(ImagePostError, match="compartido"):
        await deletion.delete(POST_ID, preview["snapshot"])

    assert len(repository.records) == 2
    assert media.assets[first.technical.slides[0].storage_key] == first.asset_bytes


@pytest.mark.asyncio
async def test_deletion_preview_and_confirmed_delete_api(deletion_service, monkeypatch):
    deletion, repository, _media, _jobs = deletion_service
    monkeypatch.setattr(image_posts, "get_image_post_service", lambda: deletion.publications)
    identity = ImageSession(email="admin@example.test", role="admin")
    preview = await image_posts.image_post_deletion_preview(POST_ID, identity)
    assert preview["revision_count"] == 2
    assert preview["asset_count"] == 2

    deleted = await image_posts.delete_image_post(
        POST_ID,
        ImagePostDeletionRequest(confirmation_snapshot=preview["snapshot"]),
        identity,
    )
    assert deleted["deleted_revisions"] == 2
    assert repository.records == {}
    assert any(route.path == "/image-posts/{post_id}/deletion-preview" for route in image_posts.router.routes)
    assert any(route.path == "/image-posts/{post_id}" and "DELETE" in route.methods for route in image_posts.router.routes)
