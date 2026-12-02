import importlib.util
import sys
from pathlib import Path
import pytest
from PIL import Image, ImageDraw
from src.config.settings import settings
from src.core.explainer import production_templates
from src.core.explainer.editorial_preparation import _check_thumbnail

SERVER = Path(__file__).resolve().parents[2]
STAGE = SERVER / "src/templates/_tools/explainer-kit/tools"
sys.path.insert(0, str(STAGE))
def load(name, filename):
    spec = importlib.util.spec_from_file_location(name, STAGE/filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module
usage = load('tested_kit_usage', 'usage.py')
thumbnail = load('tested_thumbnail', 'thumbnail.py')

@pytest.fixture
def profile(tmp_path, monkeypatch):
    root=tmp_path/'profile'; root.mkdir()
    templates=tmp_path/'templates'; templates.mkdir()
    monkeypatch.setattr(settings, 'storage_profile_dir', root)
    monkeypatch.setattr(settings, 'storage_layout_version', 3)
    monkeypatch.setattr(settings, 'data_dir', root/'data')
    monkeypatch.setattr(settings, 'templates_dir', templates)
    monkeypatch.setattr(settings, 'renders_dir', None)
    monkeypatch.setattr(settings, 'render_storage_root', None)
    return root,templates

def test_registered_demo_uses_profile_ledger_and_other_paths_are_rejected(profile,monkeypatch):
    root,templates=profile
    demo=templates/'nodepolitics'/'demo'; demo.mkdir(parents=True)
    monkeypatch.setattr(production_templates,'shared_demo',lambda base, ident: demo if ident=='demo' else None)
    entry=usage.record(demo, provider='kit', role='check')
    assert not entry.get('record_error')
    assert usage.ledger_path(demo).is_file()
    assert usage.ledger_path(demo).is_relative_to(root/'logs/videos/demo')
    other=templates/'nodepolitics'/'other';other.mkdir()
    with pytest.raises(ValueError): usage.ledger_path(other)
    assert not (root/'data').exists()

def test_profile_and_registered_demo_with_same_id_have_distinct_ledgers(profile,monkeypatch):
    root,templates=profile
    demo=templates/'nodepolitics'/'demo';demo.mkdir(parents=True)
    episode=root/'productions/nodepolitics/demo';episode.mkdir(parents=True)
    monkeypatch.setattr(production_templates,'shared_demo',lambda base,ident: demo)
    assert usage.ledger_path(demo) != usage.ledger_path(episode)

def test_bundled_photo_is_converted_to_public_key(tmp_path,monkeypatch):
    root=tmp_path/'templates';image=root/'nodepolitics/demo/assets/media/photo.jpg'
    image.parent.mkdir(parents=True);image.write_bytes(b'image')
    monkeypatch.setattr(thumbnail.shoot,'SANDBOX',root)
    import src.config.content_paths as paths
    monkeypatch.setattr(paths,'content_key',lambda p:'bundled/'+p.relative_to(root).as_posix())
    assert thumbnail._capture_media({'src':'/nodepolitics/demo/assets/media/photo.jpg'})['src'] == '/bundled/nodepolitics/demo/assets/media/photo.jpg'
    assert thumbnail._capture_media({'src':'/productions/nodepolitics/demo/assets/a.jpg'})['src'] == '/productions/nodepolitics/demo/assets/a.jpg'

def test_editorial_preparation_rejects_black_and_corrupt_thumbnails(tmp_path):
    blank=tmp_path/'blank.jpg';Image.new('RGB',(64,36),'black').save(blank)
    with pytest.raises(ValueError,match='sin imagen visible'): _check_thumbnail(blank,'C','9x16')
    corrupt=tmp_path/'bad.jpg';corrupt.write_bytes(b'not an image')
    with pytest.raises(ValueError,match='inválida'): _check_thumbnail(corrupt,'B','16x9')
    good=tmp_path/'good.jpg'; image=Image.new('RGB',(64,36),'black')
    ImageDraw.Draw(image).rectangle((0,0,32,35),fill='white');image.save(good)
    _check_thumbnail(good,'A','16x9')

@pytest.mark.asyncio
async def test_registered_demo_ledger_can_be_registered_once(profile,monkeypatch):
    from src.core import data
    from src.adapters.data.json_store import JsonDataStore
    root,templates=profile
    demo=templates/"nodepolitics"/"demo";demo.mkdir(parents=True)
    monkeypatch.setattr(production_templates,"shared_demo",lambda base,ident: demo if ident=="demo" else None)
    data.set_data_store(JsonDataStore())
    try:
        usage.record(demo,provider="kit",role="check")
        first=await usage.register_reference(demo)
        assert first and first == await usage.register_reference(demo)
        record=data.collection("execution_logs").get(first)
        assert record["content_key"]=="bundled/nodepolitics/demo"
    finally:
        data.set_data_store(None)


def test_manifest_write_preserves_named_user_acl(tmp_path):
    from src.adapters.showcase.owner_access import ACL_ACCESS, _read, retain_owner
    from src.core.explainer.editorial_preparation import _write_manifest
    path = tmp_path / "manifest.json"
    path.write_text("{}")
    retain_owner(path, 12345, 6)
    _write_manifest(path, {"status": "listo"})
    acl = _read(path, ACL_ACCESS)
    assert "user:12345:rw-" in acl
    assert path.read_text().find("listo") >= 0
