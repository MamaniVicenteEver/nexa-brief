import os
import asyncio
import json
import math
import struct
import subprocess
import sys
import wave
from pathlib import Path
from types import SimpleNamespace
from PIL import Image

sys.path.insert(0, str(Path.cwd()))
from src.core.agente import flow
from src.core.agente.designs import sovereign_components as c, sovereign_external, sovereign_music

root = Path(os.environ.get("NODEVISUAL_QA_OUTPUT", "/tmp/nexa-nodevisual-qa")) / "video-pilot"
marker = root / ".nodevisual-qa-pilot"
if root.is_symlink() or marker.is_symlink() or (root.exists() and not marker.is_file()):
    raise SystemExit("El directorio del piloto no está vacío o no pertenece a esta prueba")
root.mkdir(parents=True, exist_ok=True)
marker.write_text("Solo medios sintéticos de NodeVisual QA\n")
media = root / "assets/media"
media.mkdir(parents=True, exist_ok=True)
Image.new("RGB", (400, 400), "#2855aa").save(media / "pilot-image-a.jpg")
Image.new("RGB", (400, 400), "#b55632").save(media / "pilot-image-b.jpg")
subprocess.run(
    [
        "ffmpeg",
        "-nostdin",
        "-v",
        "error",
        "-y",
        "-f",
        "lavfi",
        "-i",
        "testsrc=size=400x400:rate=10:duration=4",
        "-an",
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-threads",
        "1",
        str(media / "pilot-clip.mp4"),
    ],
    check=True,
)
track = root / "sample.wav"
with wave.open(str(track), "wb") as w:
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(8000)
    w.writeframes(b"".join(struct.pack("<h", int(8000 * math.sin(i * 2 * math.pi * 440 / 8000))) for i in range(8000)))
(root / "assets/config.json").write_text('{"scene":"assets/scene.json","audio":null}')
(root / "manifest.json").write_text("{}")
flow.root_of = lambda *_: root
sovereign_music.asset_library.get_music_entry = lambda _: SimpleNamespace(
    track_name="Test track", artist="QA", license_note="Synthetic"
)
sovereign_music.asset_library.resolve_music_path = lambda _: track


async def start_post(*_args, **kwargs):
    return {"duration": kwargs["duration"]}


flow.start_post = start_post
composition = {
    "component_schema": c.SCHEMA_ID,
    "engine": "sovereign",
    "duration": 8,
    "assets": {"image_a": "pilot-image-a", "image_b": "pilot-image-b"},
    "clips": {"clip_a": "pilot-clip"},
    "music": {"asset_id": "pilot-music", "start": 0.2, "end": 7.5, "volume": 0.5},
    "finish": {"component": "sovereign-reel.finish.clean", "data": {}},
    "shots": [
        {
            "id": "a",
            "t0": 0,
            "t1": 4.5,
            "layers": [
                {"component": "sovereign-reel.layers.image", "data": {"asset": "image_a", "fit": "cover"}},
                {
                    "component": "sovereign-reel.layers.video",
                    "data": {
                        "asset": "clip_a",
                        "fit": "contain",
                        "t0": 0.4,
                        "t1": 3.0,
                        "source_in": 0.5,
                        "source_out": 3.1,
                        "audio": "mute",
                    },
                },
            ],
        },
        {
            "id": "b",
            "t0": 3.5,
            "t1": 8,
            "layers": [{"component": "sovereign-reel.layers.image", "data": {"asset": "image_b", "fit": "cover"}}],
        },
    ],
    "transitions": [
        {"component": "sovereign-reel.transitions.crossfade", "data": {"from": "a", "to": "b", "t0": 3.5, "t1": 4.5}}
    ],
    "lyrics": {
        "mode": "word",
        "segments": [
            {
                "start": 4.8,
                "end": 7.0,
                "text": "Otro nuevo video",
                "words": [
                    {"start": 4.8, "end": 5.4, "word": "Otro"},
                    {"start": 5.4, "end": 6.2, "word": "nuevo"},
                    {"start": 6.2, "end": 7.0, "word": "video"},
                ],
            }
        ],
    },
}
print(json.dumps(asyncio.run(sovereign_external.deliver_scene(None, {"design": "sovereign-reel"}, composition))))
