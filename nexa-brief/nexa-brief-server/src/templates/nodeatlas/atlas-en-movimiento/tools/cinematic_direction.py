"""Resuelve las decisiones de luz y sonido del guion con el reloj de la voz."""
from copy import deepcopy
import json
import math
from pathlib import Path
import re
import subprocess
import tempfile


def number(value, field, low, high):
    if (type(value) not in (float, int) or not math.isfinite(value)
            or not low <= value <= high):
        raise ValueError(f"{field} debe estar entre {low} y {high}")
    return value


def position(value, places):
    point = places.get(value) if isinstance(value, str) else value
    if not isinstance(point, list) or len(point) != 2:
        raise ValueError("luz.centro debe ser un lugar de escena.places o [lon, lat]")
    return [number(point[0], "longitud", -180, 180), number(point[1], "latitud", -85, 85)]


def collect_direction(script, starts, ends, anchor_time, scene):
    config = script.get("escena", {})
    style = scene["estilo"]
    duration = scene["duration"]
    audio = config.get("audioCine")
    if audio is not False and style == "v3-cine":
        audio = {"fondo": "industrial-hum", "componentes": True, "continuo": True, **(audio or {})}
    if audio is False:
        audio = None
    credits = {}
    if audio is not None:
        catalog = json.loads(
            (Path(__file__).resolve().parents[1] / "engine/tactico/sfx.json").read_text()
        )
        sounds = {sound["id"]: sound for sound in catalog["sounds"]}
        aliases = catalog.get("aliases", {})

        def sound_id(value):
            if not isinstance(value, str) or aliases.get(value, value) not in sounds:
                raise ValueError(f"Sonido fuera del catálogo de Atlas: {value!r}")
            key = aliases.get(value, value)
            credits[key] = {k: sounds[key][k] for k in ("url", "license", "license_url", "sha256")}
            return key

    def at(sid, cue):
        base = anchor_time(sid, cue["ancla"], strict=True) if cue.get("ancla") else starts[sid]
        return round(number(base + number(cue.get("offset", 0), "offset", -3, 15),
                            "tiempo", 0, duration), 3)

    def effect(spec, start, item=None):
        spec = {"sfx": spec} if isinstance(spec, str) else spec
        key = sound_id(spec["sfx"])
        cue = {"sfx": key, "at": start}
        if item:
            cue["item"] = item
        cue["dur"] = number(spec.get("dur", min(12, sounds[key]["duration"])), "efecto.dur", .05, 12)
        if "gananciaDb" in spec:
            cue["gain_db"] = number(spec["gananciaDb"], "efecto.gananciaDb", -50, -15)
        return cue

    lights, windows, effects = [], [], []
    for segment in script["segments"]:
        sid, plan = segment["id"], segment["plan"]
        if style == "v3-cine" and "luzCine" in plan:
            spec = plan["luzCine"]
            start = at(sid, spec)
            end = min(duration, start + number(spec.get("dur", 5), "luz.dur", 1, 20))
            if end - start < .5:
                raise ValueError(f"Luz sin tiempo de pantalla en {sid}")
            lights.append({"inicio": start, "fin": round(end, 3),
                           "centro": position(spec["centro"], scene["places"]),
                           "radio": number(spec.get("radio", .44), "luz.radio", .2, .85),
                           "intensidad": number(spec.get("intensidad", .18), "luz.intensidad", .03, .30),
                           "entrada": min(1.15, (end - start) / 2),
                           "salida": min(1.1, (end - start) / 2)})
        if audio is None or "sonidoCine" not in plan:
            continue
        spec = plan["sonidoCine"]
        if "nivelFondoDb" in spec:
            gain = spec["nivelFondoDb"]
            if gain is not None:
                gain = number(gain, "nivelFondoDb", -30, 5)
            elif audio.get("continuo"):
                gain = -9
            if ends[sid] > starts[sid]:
                windows.append({"at": starts[sid], "end": ends[sid], "gain_db": gain,
                                "fade": min(.8, (ends[sid] - starts[sid]) / 2)})
        effects.extend(effect(cue, at(sid, cue)) for cue in spec.get("efectos", []))

    if lights:
        lights.sort(key=lambda cue: cue["inicio"])
        if any(right["inicio"] < left["fin"] for left, right in zip(lights, lights[1:])):
            raise ValueError("Las luces de V3 Cine no deben solaparse")
        scene.setdefault("cine", {})["luz"] = lights
    if audio is None:
        return
    overrides = {}
    for item in scene["items"]:
        spec = item.pop("sfxCine", None)
        if spec is None:
            continue
        overrides[item["id"]] = spec if isinstance(spec, bool) else [effect(spec, item["t"], item["id"])]
    if len(effects) > 100:
        raise ValueError("El plan admite hasta 100 efectos puntuales")
    bed = None
    if audio.get("fondo"):
        continuous = audio.get("continuo", False)
        bed = {"sfx": sound_id(audio["fondo"]),
               "gain_db": number(audio.get("gananciaDb", -25 if continuous else -29), "fondo.gananciaDb", -45, -22),
               "fade_in": .65 if continuous else 2.5, "fade_out": 2.4 if continuous else 3,
               "duck_db": -4.5 if continuous else -9, "windows": sorted(windows, key=lambda w: w["at"])}
    if bed is None and windows:
        raise ValueError("Los niveles por segmento necesitan un fondo declarado")
    components = audio.get("componentes", False)
    if type(components) is not bool:
        raise ValueError("audioCine.componentes debe ser true o false")
    if bed is not None or effects or components or overrides:
        scene["sound"]["cinematic"] = {"style": style, "bed": bed,
                                       "cues": sorted(effects, key=lambda cue: cue["at"]),
                                       "components": components, "componentOverrides": overrides,
                                       "credits": credits}


def finalize_sound(episode, scene, library=None):
    """Selecciona el master verificado y retiene la fuente para el resto de estilos."""
    root = Path(episode)
    cfg_path = root / "assets/config.json"
    cinematic = scene["sound"].get("cinematic")
    if not cfg_path.is_file():
        if cinematic:
            raise ValueError("El master de sonido necesita assets/config.json")
        return
    cfg = json.loads(cfg_path.read_text())
    cases = cfg.get("configs", [cfg])
    if not cases or not isinstance(cases[0], dict):
        if cinematic:
            raise ValueError("El master de sonido necesita una configuración de episodio")
        return
    config = cases[0]
    audio = deepcopy(config.get("audio", {"src": "assets/song.mp3"}))
    original = audio.get("originalSrc", audio.get("src", "assets/song.mp3"))
    if not cinematic and "cinematicStyle" not in audio:
        return
    if cinematic:
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", cinematic["style"]):
            raise ValueError("Estilo de audio inválido")
        output = f"assets/mix-{cinematic['style']}.mp3"
        report = root / "work/escena/mezcla.json"
        with tempfile.TemporaryDirectory(prefix=".atlas-mix-", dir=root / "assets") as directory:
            stage = Path(directory)
            scene_file = stage / "scene.json"
            scene_file.write_text(json.dumps(scene), encoding="utf-8")
            mixer = Path(__file__).with_name("mixdown.mjs")
            command = ["node", str(mixer), "--root", str(root), "--scene", str(scene_file),
                       "--style", cinematic["style"], "--output", str(stage / "mix.mp3"),
                       "--plan", str(stage / "plan.json")]
            if library:
                command.extend(["--library-root", str(library.resolve())])
            subprocess.run(command, check=True)
            plan = json.loads((stage / "plan.json").read_text())
            plan.update(output=output, scene="assets/scene.json")
            report.parent.mkdir(parents=True, exist_ok=True)
            (stage / "mix.mp3").replace(root / output)
            (stage / "plan.json").write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n",
                                            encoding="utf-8")
            (stage / "plan.json").replace(report)
        audio.update(src=output, originalSrc=original, narrationSrc="assets/song.mp3",
                     cinematicStyle=cinematic["style"])
    else:
        audio["src"] = original
        for field in ("originalSrc", "cinematicStyle", "narrationSrc"):
            audio.pop(field, None)
    config["audio"] = audio
    with tempfile.NamedTemporaryFile(dir=cfg_path.parent, mode="w", encoding="utf-8",
                                    delete=False) as stream:
        json.dump(cfg, stream, ensure_ascii=False, indent=2)
    staged_config = Path(stream.name)
    staged_config.chmod(cfg_path.stat().st_mode & 0o777)
    staged_config.replace(cfg_path)
