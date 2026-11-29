"""Noticiero resolves repeated voice anchors within their owning segment."""
import json
from pathlib import Path

from src.core.agente.designs import noticiero


def _builder(root: Path):
    words = [
        {"word": "red", "start": 0.1, "end": 0.3},
        {"word": "blue", "start": 0.5, "end": 0.7},
        {"word": "red", "start": 1.0, "end": 1.2},
        {"word": "the", "start": 5.0, "end": 5.2},
        {"word": "red", "start": 6.0, "end": 6.2},
        {"word": "blue", "start": 7.0, "end": 7.2},
        {"word": "red", "start": 8.0, "end": 8.2},
    ]
    (root / "assets").mkdir(parents=True)
    (root / "assets/script.json").write_text(json.dumps({"segments": [
        {"id": "s01", "text": "red blue red"},
        {"id": "s02", "text": "the red blue red"},
    ]}))
    check = noticiero._check_module()
    builder = object.__new__(noticiero._SceneBuilder)
    groups = noticiero._segment_word_groups(root, words)
    builder.errors = []
    builder.check = check
    builder.words = words
    builder.timer = check.make_timer(words)
    builder.segment_timers = [check.make_timer(group) for group in groups]
    builder.types = {
        "note": {
            "target": "hud",
            "params": {"t": {"type": "number|string"}, "text": {"type": "string"}},
        },
    }
    builder.media = set()
    builder.places = {}
    builder.geo_ids = {"US"}
    builder.prov = {"hud": [], "hl": [], "arc": [], "camera": []}
    return builder


class _Scene:
    def __init__(self):
        self.hud = []
        self.camera = []

    def U(self, component, start, end=None, **params):
        self.hud.append({"type": component, "t": start, **params, **({"out": end} if end is not None else {})})

    def cam(self, start, **params):
        self.camera.append({"t": start, **params})


def test_repeated_anchor_occurrences_are_local_to_the_script_segment(tmp_path):
    builder = _builder(tmp_path)
    global_timer = builder.timer
    local_second = builder.segment_timers[1]

    assert global_timer("@red#2") == 1.0
    assert local_second("@red") == 6.0
    assert builder._time("segments[1].pieces[0].t", "@red", (5.0, 8.2), 1) == 6.0
    assert builder._time("segments[1].pieces[0].t", "@red#2", (5.0, 8.2), 1) == 8.0
    assert builder.errors == []


def test_piece_and_camera_store_the_resolved_segment_local_second(tmp_path):
    builder = _builder(tmp_path)
    scene = _Scene()

    builder.piece(
        {"tipo": "note", "t": "@red#2", "text": "Second local repetition"},
        "segmentos[1].piezas[0]", (5.0, 8.2), None, scene, seg_i=1, p_i=0,
    )
    builder.camera(
        {"t": "@red#2", "focus": "US"},
        "segmentos[1].camara[0]", (5.0, 8.2), scene, seg_i=1, c_i=0, allowed=["t", "focus"],
    )

    assert scene.hud == [{"type": "note", "t": 8.0, "text": "Second local repetition"}]
    assert scene.camera == [{"t": 8.0, "focus": "US"}]
    assert builder.errors == []
