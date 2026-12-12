"""Check real profile storage and both read-confirm-delete entry points."""

import json
from pathlib import Path

import pytest

from src.config.settings import settings
from src.core import prepared_video_deletion as deletion
from src.core.data import collection, documents, set_data_store


VIDEO = "imperio-japones-1868-1945"
TITLE = "Imperio Japonés de 1868 a 1945"
PRODUCTION = "production-1"
DRAFT = "draft-1"
JOB = "job-1"
SESSION = "a" * 32


def write(path: Path, content: str = "owned") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content)
    return path


@pytest.fixture
def profile(tmp_path, monkeypatch):
    root = tmp_path / "profile"
    root.mkdir()
    monkeypatch.setattr(settings, "storage_profile_dir", root)
    monkeypatch.setattr(settings, "storage_layout_version", 3)
    monkeypatch.setattr(settings, "data_dir", root / "data")
    monkeypatch.setattr(settings, "renders_dir", root / "renders")
    monkeypatch.setattr(settings, "render_storage_root", None)
    monkeypatch.setattr(settings, "templates_dir", tmp_path / "bundled")
    from src.core.explainer import deletion as explainer

    monkeypatch.setattr(explainer, "video_roots", lambda: [root / "productions" / "node_visual"])
    monkeypatch.setattr(explainer, "shared_demo", lambda *_: None)
    set_data_store(None)
    yield root
    set_data_store(None)


async def seed_explainer(profile, *, manifest=True):
    folder = profile / "productions" / "node_visual" / VIDEO
    write(folder / "assets/script.json", "{}")
    if manifest:
        write(folder / "manifest.json", json.dumps({
            "video_id": VIDEO, "production_id": PRODUCTION, "title": TITLE, "status": "lista para revisar",
        }))
    await collection("explainer_productions").insert({
        "production_id": PRODUCTION, "video_id": VIDEO, "state": "incomplete", "folder": "node_visual",
        "topic": TITLE, "category_path": "node_visual",
    })
    await collection("content_videos").insert({"video_id": VIDEO, "production_id": PRODUCTION})
    documents("content_video_details").put(VIDEO, {"folder_key": f"productions/node_visual/{VIDEO}"})
    return folder


@pytest.mark.parametrize("manifest", [True, False])
async def test_delete_episode_api_removes_registered_residue_and_keeps_shared_media(api_client, profile, manifest):
    folder = await seed_explainer(profile, manifest=manifest)
    owned_preview = write(profile / "renders" / "videos" / "node_visual" / VIDEO / "preview-abc-16x9" / "video.mp4")
    upload = write(profile / ".system" / "uploads" / "explainer" / PRODUCTION / "intro.mov")
    broker = write(profile / ".system" / "runtime" / "host-media" / f"{PRODUCTION}.json")
    log_key = f"logs/videos/{VIDEO}/{PRODUCTION}.log"
    log = write(profile / log_key)
    old_language = write(profile / ".system" / "runtime" / "localization" / "edition-1" / "edition.json")
    shared = write(profile / "resources" / "images" / "shared" / "photo.jpg")
    neighbor = write(profile / "productions" / "node_visual" / "other" / "keep")
    await collection("content_resources").insert({
        "asset_id": "shared-ref", "video_id": VIDEO, "storage_key": shared.relative_to(profile).as_posix(),
    })
    await collection("execution_logs").insert({
        "log_id": "owned-log", "production_id": PRODUCTION, "video_id": VIDEO, "key": log_key,
    })
    await collection("jobs").insert({
        "job_id": "edition-1", "video_id": VIDEO, "kind": "localization", "status": "failed",
    })
    await collection("editorial_preparations").insert({"run_id": "review-1", "video_id": VIDEO, "state": "ready"})
    await collection("content_plan").insert({"item_id": "agenda-1", "production_id": PRODUCTION, "topic": "Reusable idea"})
    uri = f"/api/v1/explainer/videos/{VIDEO}"
    preview = await api_client.get(f"{uri}/deletion-preview")
    assert preview.status_code == 200, preview.text
    assert preview.json()["title"] == TITLE
    assert preview.json()["blockers"] == []
    assert [str(folder), deletion._inode(folder)] in deletion._inspect("explainer", VIDEO)["project_folders"]

    result = await api_client.request("DELETE", uri, json={"snapshot": preview.json()["snapshot"]})
    assert result.status_code == 204, result.text
    assert all(not path.exists() for path in (folder, owned_preview, upload, broker, log, old_language))
    assert shared.is_file() and neighbor.is_file()
    assert not collection("explainer_productions").list()
    assert not collection("execution_logs").list()
    assert not collection("editorial_preparations").list()
    assert not collection("content_resources").list()
    assert not collection("jobs").list()
    assert not collection("content_videos").list()
    assert documents("content_video_details").get(VIDEO) is None
    assert documents(deletion.JOURNAL).all_documents() == {}
    assert collection("content_plan").get("agenda-1")["production_id"] is None
    with pytest.raises(deletion.DeletionError) as missing:
        deletion.preview("explainer", VIDEO)
    assert missing.value.status == 404


async def test_confirmation_rechecks_a_full_render_even_when_catalog_status_is_preparation(profile):
    folder = await seed_explainer(profile)
    snapshot = deletion.preview("explainer", VIDEO)["snapshot"]
    output = write(profile / "renders" / "videos" / "node_visual" / VIDEO / "recording-9x16" / "video.mp4")
    with pytest.raises(deletion.DeletionError, match="cambió"):
        await deletion.delete("explainer", VIDEO, snapshot)
    assert "render completo" in " ".join(deletion.preview("explainer", VIDEO)["blockers"])
    assert folder.is_dir() and output.is_file()


async def test_lease_and_retry_after_partial_io_failure(profile, monkeypatch):
    folder = await seed_explainer(profile)
    snapshot = deletion.preview("explainer", VIDEO)["snapshot"]
    with deletion.writing(VIDEO):
        with pytest.raises(deletion.DeletionError, match="ocupado"):
            await deletion.delete("explainer", VIDEO, snapshot)
    delete_tree = deletion.shutil.rmtree

    def fail_one_tree(path):
        if path == folder:
            raise PermissionError("simulated")
        return delete_tree(path)

    with monkeypatch.context() as patch:
        patch.setattr(deletion.shutil, "rmtree", fail_one_tree)
        with pytest.raises(deletion.DeletionError, match="pendiente"):
            await deletion.delete("explainer", VIDEO, snapshot)
    assert folder.is_dir()
    assert deletion.preview("explainer", VIDEO)["resuming"]
    with pytest.raises(deletion.DeletionError, match="pendiente"):
        with deletion.writing(VIDEO):
            pass
    await deletion.delete("explainer", VIDEO, snapshot)
    assert not folder.exists()
    assert not documents(deletion.JOURNAL).all_documents()


async def seed_draft(profile, template_id, draft_id=DRAFT, job_id=JOB, *, original=False):
    folder = profile / "productions" / "nodemotion" / job_id
    write(folder / "project.json", "{}")
    await collection("drafts").insert({
        "draft_id": draft_id, "template_id": template_id, "status": "prepared", "name": "Preparado",
        "original": original,
    })
    documents("draft_jobs").put(draft_id, {"job_id": job_id, "artifacts": {"output_dir": str(folder)}})
    await collection("content_videos").insert({"video_id": job_id, "production_id": job_id})
    return folder


async def test_delete_nodemotion_lyrics_project(api_client, profile):
    folder = await seed_draft(profile, "lyrics-neon")
    uri = f"/api/v1/drafts/{DRAFT}/project"
    preview = await api_client.get(f"{uri}/deletion-preview")
    assert preview.status_code == 200, preview.text
    assert (await api_client.request("DELETE", uri, json={"snapshot": preview.json()["snapshot"]})).status_code == 204
    assert not folder.exists()
    assert not collection("drafts").get(DRAFT)
    assert documents("draft_jobs").get(DRAFT) is None
    assert not collection("content_videos").get(JOB)


async def test_delete_promo_purges_session_and_all_revisions_but_protects_original(profile, api_client):
    first = await seed_draft(profile, "promo-urban")
    second = await seed_draft(profile, "promo-urban", "older-draft", "older-job")
    demo = await seed_draft(profile, "promo-urban", "demo-draft", "demo-job", original=True)
    workspace = write(profile / "sandbox" / "nodemotion" / SESSION / "REPORT.md").parent
    await collection("promo_chat_sessions").insert({
        "session_id": SESSION, "template_id": "promo-urban", "state": "ready", "draft_id": DRAFT,
        "draft_history": ["older-draft"],
    })
    with pytest.raises(deletion.DeletionError, match="sesión"):
        deletion.preview("draft", DRAFT)
    with pytest.raises(deletion.DeletionError, match="propios"):
        deletion.preview("draft", "demo-draft")
    uri = f"/api/v1/promos/sessions/{SESSION}/project"
    preview = await api_client.get(f"{uri}/deletion-preview")
    assert preview.status_code == 200, preview.text
    assert (await api_client.request("DELETE", uri, json={"snapshot": preview.json()["snapshot"]})).status_code == 204
    assert all(not path.exists() for path in (first, second, workspace))
    assert demo.is_dir()
    assert not collection("promo_chat_sessions").get(SESSION)
    assert documents("draft_jobs").get("older-draft") is None


async def test_protect_untrusted_path_and_active_schedule(profile):
    folder = await seed_explainer(profile)
    await collection("schedule_workflows").insert({"workflow_id": "wf", "video_id": VIDEO, "state": "scheduled"})
    assert "programación" in " ".join(deletion.preview("explainer", VIDEO)["blockers"])
    original = folder.rename(folder.with_name("other"))
    folder.symlink_to(original, target_is_directory=True)
    with pytest.raises(deletion.DeletionError, match="ruta"):
        deletion.preview("explainer", VIDEO)
    assert original.is_dir()
