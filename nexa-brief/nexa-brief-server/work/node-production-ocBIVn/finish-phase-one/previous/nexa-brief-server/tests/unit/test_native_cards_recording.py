import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from src.config.settings import settings
from src.core.explainer.native_playback import OptionalCards, read_cards, save_cards
from src.core.explainer.production_templates import managed_recording_category


def test_cards_persist_outside_demo_and_category_is_stable(tmp_path, monkeypatch):
    root = tmp_path / "profile"
    templates = tmp_path / "templates"
    demo = templates / "node_visual/promo-silhouette"
    definition = templates / "_tools/design-definitions/promo-silhouette/design.json"
    demo.mkdir(parents=True)
    definition.parent.mkdir(parents=True)
    (demo / "manifest.json").write_text("{}")
    definition.write_text(json.dumps({"production_template": {"demo": True, "folder": "node_visual/promo-silhouette"}}))
    monkeypatch.setattr(settings, "templates_dir", templates)
    monkeypatch.setattr(settings, "storage_profile_dir", root)
    monkeypatch.setattr(settings, "storage_layout_version", 3)
    video = SimpleNamespace(path=demo, video_id=demo.name, design="promo-silhouette", edition_path=None)
    assert managed_recording_category(demo, templates, root / "productions") == "node_visual"
    assert read_cards(video) == OptionalCards()
    save_cards(video, OptionalCards(intro=True))
    assert read_cards(video).query() == {"intro": "1", "outro": "0"}
    assert sorted(p.name for p in demo.iterdir()) == ["manifest.json"]
    assert (root / "data/explainer/optional-cards/node_visual/promo-silhouette.json").is_file()
    with pytest.raises(ValueError, match="no es una producción"):
        managed_recording_category(templates / "node_visual/other-demo", templates, root / "productions")


def test_encoder_plan_offsets_audio_for_optional_intro_and_outro(tmp_path):
    path = Path(__file__).parents[2] / "src/templates/_tools/nodemotion/promo/compiler/render_promo.py"
    spec = importlib.util.spec_from_file_location("render_promo_native_cards_test", path)
    encoder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(encoder)
    args = SimpleNamespace(fps=30, frm=2.0, preset="veryfast")
    cmd = encoder._ffmpeg_args(args, tmp_path, tmp_path / "out.mp4", tmp_path / "audio.mp3", 15.0,
                               intro=4.5, outro=4.5)
    chain = cmd[cmd.index("-filter_complex") + 1]
    assert "adelay=4500" in chain and "apad,atrim=start=2.0:end=17.0" in chain
    assert "[a]" in cmd
    assert "-an" in encoder._ffmpeg_args(args, tmp_path, tmp_path / "out.mp4", None, 15.0, intro=4.5)
    assert "-filter_complex" not in encoder._ffmpeg_args(args, tmp_path, tmp_path / "out.mp4", tmp_path / "audio.mp3", 15.0)
