"""Adaptador de escenas nativas: usa la cola, aislamiento y presupuesto del productor."""

from __future__ import annotations

from src.core.agent.registry import definition_file, packages

import asyncio
import hashlib
import json
import os
import re
import shutil
import signal
import sys
from pathlib import Path

from src.config.settings import settings
from src.core.ports.agent_port import AgentScope
from src.core.explainer.episode_runtime import ATLAS_ENGINE_URL, validate_atlas_episode_runtime

NATIVE_DESIGNS = {
    "cara-a-cara": {"name": "Cara a Cara", "category": "node_actualidad", "default": "mobile"},
    "mapas-satelitales": {
        "name": "Mapas satelitales",
        "category": "node_history",
        "default": "dynamic",
    },
    "atlas-en-movimiento": {
        "name": "Atlas en Movimiento",
        "category": "node_atlas",
        "default": "v4-atlas",
    },
    "atlas-cinematico": {
        "name": "Atlas Cinemático",
        "category": "node_atlas",
        "default": "satelite-realista",
        "scene_schema": "atlas-v1",
    },
    "sandbox-a476d9552a6cf43f01c78eb8": {
        "name": "Atlas noticiero",
        "category": "node_atlas",
        "default": "noticiero-globo",
        "scene_schema": "atlas-news",
    },
}

# Native rendering format belongs to the production adapter. Keep this mapping
# local so the renderer can classify scenes before or without loading MCP data.
NATIVE_SCENE_SCHEMAS = {
    "atlas-cinematico": "atlas-v1",
    "sandbox-a476d9552a6cf43f01c78eb8": "atlas-news",
}
_NATIVE_DESIGN_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,127}$")


def _native_design_definition(design):
    """Read a local public design definition without consulting the MCP registry."""
    if not isinstance(design, str) or not _NATIVE_DESIGN_ID.fullmatch(design):
        return {}
    try:
        path = definition_file(settings.templates_dir, design)
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return value if isinstance(value, dict) else {}


def refresh_native_designs():
    from src.core.explainer.production_templates import definitions
    for design, _ in definitions(settings.templates_dir):
        if design.get('engine_id') == 'nodehistory/_atlas':
            known = NATIVE_DESIGNS.get(design['id'], {})
            NATIVE_DESIGNS[design['id']] = {
                'name': design['name'],
                'category': design.get('category_path') or 'node_atlas',
                'default': known.get('default') or 'satelite-realista',
                'scene_schema': scene_schema(design['id']),
            }
    return NATIVE_DESIGNS


def scene_schema(design):
    definition = _native_design_definition(design)
    explicit = definition.get("native_scene_schema", definition.get("scene_schema"))
    if explicit is not None:
        return explicit if explicit in {"atlas-news", "atlas-v1"} else None
    known = NATIVE_SCENE_SCHEMAS.get(design)
    if known:
        return known
    if definition.get("engine_id") == "nodehistory/_atlas":
        from src.core.explainer.production_templates import definitions
        if any(row.get("id") == design for row, _ in definitions(settings.templates_dir)):
            return "atlas-news"  # preserve previously registered legacy demos
    return None


def is_news(design):
    return scene_schema(design) == 'atlas-news'


def is_atlas_cinematic(design):
    return scene_schema(design) == 'atlas-v1'


def service():
    # Composición del adaptador de host; el agente recibe únicamente contratos públicos.
    from src.adapters.showcase.styles import PublicStyleDefinitions
    from src.core.showcase.service import ShowcaseService

    return ShowcaseService(PublicStyleDefinitions(settings.templates_dir))


def atlas_cinematic_styles():
    """Native style catalog sourced from the engine, independent of MCP registration."""
    engine = settings.templates_dir / "nodeatlas/atlas-cinematico/_atlas"
    try:
        catalog = json.loads((engine / "components.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ValueError("No se pudo leer el catálogo nativo de Atlas Cinemático") from exc
    if not isinstance(catalog, dict) or not isinstance(catalog.get("components"), list):
        raise ValueError("El catálogo nativo de Atlas Cinemático no es válido")
    look_ids = {
        str(component.get("demo", {}).get("look"))
        for component in catalog["components"]
        if isinstance(component, dict) and component.get("target") == "looks"
        and isinstance(component.get("demo"), dict)
    }
    labels = {
        "historico-papel": "Histórico en papel", "politico": "Político", "tactico": "Táctico",
        "satelite-noticiero": "Satélite de noticiero", "oscuro": "Oscuro",
        "noticiero-globo": "Noticiero globo", "claro": "Claro", "espacio": "Espacio",
        "satelite-etiquetado": "Satélite etiquetado", "satelite-realista": "Satélite realista",
    }
    options = []
    for ident in sorted(item for item in look_ids if item and (engine / "looks" / f"{item}.json").is_file()):
        path = engine / "looks" / f"{ident}.json"
        options.append({
            "id": ident, "name": labels.get(ident, ident.replace("-", " ").capitalize()),
            "idea": "Look geográfico del motor Atlas; se puede cambiar durante el relato con una entrada looks[].",
            "formats": ["9x16", "16x9"], "revision": hashlib.sha256(path.read_bytes()).hexdigest()[:16],
            "description": "Proyección, relieve, satélite, fronteras, etiquetas y colores del mapa.",
        })
    if not options:
        raise ValueError("Atlas Cinemático no tiene looks nativos disponibles")
    default = "satelite-realista" if any(row["id"] == "satelite-realista" for row in options) else options[0]["id"]
    return {
        "schema_version": 1, "design_id": "atlas-cinematico", "default": default, "styles": options,
        "options": [],
        "revision": hashlib.sha256("".join(row["revision"] for row in options).encode()).hexdigest()[:16],
        "contract_url": "/api/v1/showcase/designs/atlas-cinematico/catalog",
        "guide_url": "/api/v1/showcase/designs/atlas-cinematico/production-guide",
    }


def atlas_cinematic_selected_style(style_id=None):
    listing = atlas_cinematic_styles()
    chosen = style_id or listing["default"]
    row = next((item for item in listing["styles"] if item["id"] == chosen), None)
    if row is None:
        raise ValueError("El estilo elegido no está disponible para Atlas Cinemático")
    engine = settings.templates_dir / "nodeatlas/atlas-cinematico/_atlas"
    raw = json.loads((engine / "looks" / f"{chosen}.json").read_text(encoding="utf-8"))
    return {
        "id": chosen, "name": row["name"], "format": "16x9", "revision": row["revision"],
        "tokens": {"family": "atlas-cinematic", "look": raw}, "unavailable_components": [],
    }, listing


def selected_style(design, estilo=None):
    if design == "cara-a-cara":
        from src.core.explainer.cara_a_cara_production import selected_style as choose
        return choose(estilo)
    if is_atlas_cinematic(design):
        return atlas_cinematic_selected_style(estilo)
    from src.core.showcase.ports import ShowcaseInvalid, ShowcaseNotFound

    try:
        api = service()
        listing = api.styles(design)
        chosen = estilo or listing["default"]
        return api.style(design, chosen), listing
    except (ShowcaseInvalid, ShowcaseNotFound) as exc:
        raise ValueError(str(exc)) from exc


def _json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def atlas_direction_contract(estilo):
    path = (settings.templates_dir / "nodeatlas/atlas-en-movimiento/direccion-editorial.json")
    contract = json.loads(path.read_text(encoding="utf-8"))
    if estilo != "v3-cine":
        contract.pop("luz")
    return contract


def prepare_context(video_dir, design, estilo):
    api = service()
    atlas_cinematic = is_atlas_cinematic(design)
    catalog = api.catalog(design) if atlas_cinematic else api.catalog(design, estilo)
    context = video_dir / "work/agent-context"
    (context / "entries").mkdir(parents=True, exist_ok=True)
    index = []
    for entry in catalog.entries:
        if entry.section == "sprites" or entry.id.startswith("sprite-"):
            continue
        _json(
            context / "entries" / (entry.id + ".json"),
            entry.model_dump(exclude_none=True),
        )
        index.append({"id": entry.id, "summary": entry.summary})
    listing = atlas_cinematic_styles() if atlas_cinematic else api.styles(design)
    _json(
        context / "index.json",
        {
            "design": design,
            "estilo": estilo,
            "styles": listing["styles"],
            "entries": index,
        },
    )
    quick = (
        "Diseño: "
        + design
        + "; estilo elegido: "
        + estilo
        + ". No leer ni copiar motores.\n"
        "Lee index.json y solo entries/<id>.json de las piezas elegidas. appearance describe la tipografía, "
        "tamaños y ranuras de este estilo. Hereda esos valores; usa excepciones locales solo si hacen falta.\n"
        "Un episodio es guion, medios con crédito y scene.json. No se duplican componentes. "
        "No renderizar ni generar voz: el host hace voz y transcripción una vez, y genera la escena.\n"
    )
    if is_news(design):
        quick += ('Después de recibir lyrics.json escribe assets/scene.json con format:"atlas-v1", '
            'look:"noticiero-globo", attribution:false, duration, camera, layers y hud. '
            'Usa exclusivamente los tipos y parámetros de los contratos elegidos. '
            'Una escena es datos: no escribas JavaScript, generadores ni motores. '
            'Los tiempos usan anclas exactas de la voz.\n')
    elif atlas_cinematic:
        quick += (
            'Atlas Cinemático usa el motor nativo atlas-v1: la escena contiene format, duration, look, looks, camera, layers, hud, places, regions y data. '
            'El look inicial coincide con el estilo elegido; los eventos looks[] pueden introducir otros looks disponibles. Usa los contratos elegidos y anclas reales de voz. '
            'El HUD de retratos persistentes es opcional y no es el HUD de noticias. No crees motores, código, scripts ni renderizadores dentro del episodio. '
            'No renderices ni generes voz: el host se ocupa de voz, transcripción y validación.\n'
        )
    elif design == "atlas-en-movimiento":
        _json(context / "direccion-editorial.json", atlas_direction_contract(estilo))
        quick += (
            "Obligatorio: index.html carga el motor central; no crear engine/, components/ ni un renderizador propio. "
            "Los componentes nuevos se implementan y registran en el motor compartido, nunca en el episodio. "
            "En cada segmento escribe plan: {camara:{center:[lon,lat],zoom:5}, texto:{fecha,lugar,titular}, "
            "componentes:[{tipo:<id>,offset:0,dur:8,...parámetros}], medios:[...]}. "
            "El host usa el generador universal existente build_scene.py; no escribas otro generador. "
            "Cada segmento necesita plan y una pieza visual que represente el hecho, además del texto.\n"
            "Lee direccion-editorial.json. En V3 Cine, plantea la luz en revelaciones y valora un solo fondo "
            "adecuado a la historia. Cine usa por defecto un fondo continuo y los sonidos de los componentes; "
            "usa sfxCine solo para excepciones. En los otros estilos, declara sonido si se solicita. "
            "El host resuelve las anclas de voz y verifica el master cuando hay un plan de sonido.\n"
        )
    else:
        quick += (
            "Después de recibir lyrics.json escribe assets/scene.json: {version:1,estilo,estiloRevision:1,"
            "camera:[{t:0,c:[lon,lat],span:30}],layers:[{type:'label',t:'@frase',at:[lon,lat],text:'...'}]}. "
            "Usa tipos map.layer.<type> del índice, anclas exactas, lugares por nombre y regiones con fuente.\n"
        )
    (context / "QUICK.md").write_text(quick, encoding="utf-8")


def prompt(record, phase, qc=""):
    if record["design"] == "cara-a-cara":
        from src.core.explainer.cara_a_cara_production import prompt as build
        return build(record, phase, qc)

    common = (
        f"Prepara {record['design']} con estilo {record['estilo']}; tema: {record['topic']}. "
        f"Duración: {record.get('target_minutes', 10)} minutos. "
        "Trabaja solo en esta carpeta usando lectura y escritura. Lee BRIEF.md y work/agent-context/QUICK.md; "
        "después index.json y únicamente los contratos de las piezas elegidas. "
        "No leas motores, no ejecutes CLI, no delegues, no renderices ni generes voz. "
        "No inventes fuentes ni afirmes haber investigado si el brief no aporta evidencia; registra lo pendiente en PLAN.md. "
        "Cada afirmación requiere fuente y cada medio, crédito. No edites audio ni transcripción. "
    )
    if record.get("description"):
        common += "Descripción del pedido: " + record["description"] + ". "
    if is_atlas_cinematic(record["design"]):
        common += (
            "Este es Atlas Cinemático, no el noticiero: entrega una escena atlas-v1 con layers geográficas y HUD opcional de retratos persistentes. "
            "El estilo elegido establece scene.look; si se cambia el look durante el relato usa looks[] con anclas exactas. No escribas un HUD de titulares "
            "de noticiero salvo que el episodio tenga una necesidad documentada. Usa components.json y sus contratos, conserva camera/layers de escenas "
            "distintas, y cita research.sources/data mediante los fact IDs. El host ejecuta el verificador Atlas oficial antes de aceptar la escena. "
        )
    elif record["design"] == "atlas-en-movimiento":
        common += (
            "Está prohibido crear o copiar engine/, components/, scripts de renderizado o build_scene.py en este episodio. "
            "Usa el motor central mediante JSON. Si falta una pieza, registra la necesidad en PLAN.md para implementarla "
            "en la biblioteca principal y en Showcase; no fabriques un motor alternativo. "
        )
    if record.get("narrative_id"):
        from src.core.explainer import narrative
        from src.core.explainer.narrative.prompts import script_level_rules
        story = narrative.get_service().get(record["narrative_id"])
        contract = {"id": story.id, "acts": [
            {"act": act.id, "intensity": act.intensity, "function": act.function,
             "rules": act.rules, "tones": story.voice.allowed_tones.get(act.id, [])}
            for act in story.spoken_acts], "script_rules": script_level_rules(story,record.get("title_level"))}
        if story.question:
            contract["question"] = story.question.model_dump(include={"act","screen_max_words","tone","delivery_note"})
        common += ("Cada segmento lleva act e intensity; maxima >= 0.9, alta >= 0.7, media >= 0.4. "
                   "La pregunta final lleva on_screen_question con el límite de palabras indicado. "
                   "Contrato narrativo: " + json.dumps(contract,ensure_ascii=False) + ". ")
    if phase == "guion":
        return common + (
            "Escribe assets/script.json conservando title, design, target_minutes y escena.estilo. "
            "Incluye segments con id, text, tone, intensity y un plan visual por segmento. "
            "Conserva la narrativa y sus actos si figuran en assets/config.json; usa unos 130 vocablos por minuto. "
            'Escribe PLAN.md y publish.json. Solicita imágenes con work/media-requests.json: {"version":1,"requests":[{"id":"foto1","anchor":"frase exacta","shows":"sujeto visible","queries":["consulta concreta en inglés","segunda consulta"]}]}; hasta 16 solicitudes, sin URLs. '
            'Al terminar escribe work/phase.json con {"phase":"script_ready"}.'
        )
    return common + (
        "Usa la voz y las anclas reales de assets/lyrics.json. Escribe assets/scene.json con el estilo elegido "
        "y los componentes de sus contratos. Conserva el guion. Revisa que cada segmento tenga apoyo visual y "
        "que toda ruta de medio exista. Guarda lo que requiera revisión en PLAN.md. "
        + qc
    )


NEWS_INDEX = "nodeatlas/atlas-cinematico/_atlas/noticiero/plantilla/index.html"


def news_index_source():
    return settings.templates_dir / NEWS_INDEX


def write_news_index(root):
    target = Path(root) / "index.html"
    if target.is_symlink():
        target.unlink()
    shutil.copyfile(news_index_source(), target)


def news_index_problems(root):
    target = Path(root) / "index.html"
    if target.is_symlink() or not target.is_file():
        return ["falta index.html de la plantilla del motor"]
    if target.read_bytes() != news_index_source().read_bytes():
        return ["index.html no coincide con la plantilla del motor de noticiero"]
    return []


def scaffold(rec, root):
    if root.exists():
        raise ValueError("La carpeta del nuevo episodio ya existe")
    (root / "assets/media").mkdir(parents=True)
    (root / "work").mkdir()
    _json(
        root / "assets/config.json",
        {
            "configs": [
                {
                    "design": rec["design"],
                    "estilo": rec["estilo"],
                    "sceneUrl": "assets/scene.json",
                    "lyricsUrl": "assets/lyrics.json",
                    "audio": {"src": "assets/song.mp3"},
                    **{key: rec[key] for key in ("narrative_id", "title_level") if rec.get(key)},
                }
            ]
        },
    )
    default_voice = "Charon"
    if is_atlas_cinematic(rec["design"]) or rec["design"] == "mapas-satelitales":
        packaged = packages(settings.templates_dir).get(rec["design"])
        profile_path = (
            packaged.root / "profiles/voices.json" if packaged is not None
            else settings.templates_dir / "nodeatlas/atlas-cinematico/_atlas/voice.json"
        )
        profile = json.loads(profile_path.read_text(encoding="utf-8"))
        voice = profile.get("voice") if isinstance(profile, dict) else None
        if not isinstance(voice, dict) or not isinstance(voice.get("voice"), str):
            raise ValueError("El perfil de voz de Atlas Cinemático no es válido")
        default_voice = voice["voice"]
    _json(
        root / "assets/script.json",
        {
            "title": rec["topic"],
            "design": rec["design"],
            "voice": rec.get("voice") or default_voice,
            "language": "es",
            "target_minutes": rec["target_minutes"],
            "escena": {"estilo": rec["estilo"]},
            "segments": [],
        },
    )
    _json(
        root / "manifest.json",
        {
            "title": rec["topic"],
            "design": rec["design"],
            "native_scene": True,
            "estilo": rec["estilo"],
            "style_revision": rec["style_revision"],
            **{key: rec[key] for key in ("narrative_id", "title_level") if rec.get(key)},
            "status": "en progreso",
        },
    )
    _json(root / "publish.json", {})
    (root / "PLAN.md").write_text(
        "# Plan del episodio\n\nFuentes, guion, plan visual y revisión pendientes.\n"
    )
    if is_news(rec["design"]):
        write_news_index(root)
        return
    prefix = "/api/v1/explainer/files/"
    scripts = [f'<script src="{prefix}sandbox/_proto/proto.js"></script>']
    if rec["design"] == "mapas-satelitales":
        libs = [
            "d3-array.min.js",
            "d3-geo.min.js",
            "topojson-client.min.js",
            "countries-50m.js",
        ]
        scripts = [
            f'<script src="{prefix}_tools/explainer-kit/vendor/geo/{lib}"></script>'
            for lib in libs
        ] + scripts
        from src.core.explainer.engine_locations import engine_root
        engine_relative = engine_root(settings.templates_dir, 'nodehistory/_mapas').relative_to(settings.templates_dir).as_posix()
        scripts += [f'<script src="{prefix}bundled/{engine_relative}/{name}.js"></script>'
                    for name in ["geo", "camera", "flags", "layers", "mapas"]]
    elif is_atlas_cinematic(rec['design']):
        engine_relative = (settings.templates_dir / 'nodeatlas/atlas-cinematico/_atlas').relative_to(settings.templates_dir).as_posix()
        scripts += [f'<script type="module" src="{prefix}bundled/{engine_relative}/atlas.js"></script>']
    else:
        scripts += [
            f'<script type="module" src="{ATLAS_ENGINE_URL}"></script>'
        ]
    (root / "index.html").write_text(
        '<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Video</title><style>html,body{margin:0;background:#000;overflow:hidden}#stage,canvas{position:fixed;inset:0}</style><body><audio id="audio" preload="auto"></audio><div id="stage"></div>'
        + "\n".join(scripts)
        + "</body></html>",
        encoding="utf-8",
    )
    if rec["design"] == "atlas-en-movimiento":
        validate_atlas_episode_runtime(root)


def write_atlas_cinematic_index(root):
    """Restore the stable Atlas Cinemático page after scene delivery or recovery."""
    prefix = "/api/v1/explainer/files/"
    engine_relative = (settings.templates_dir / "nodeatlas/atlas-cinematico/_atlas").relative_to(settings.templates_dir).as_posix()
    scripts = [
        f'<script src="{prefix}sandbox/_proto/proto.js"></script>',
        f'<script type="module" src="{prefix}bundled/{engine_relative}/atlas.js"></script>',
    ]
    page = (
        '<!doctype html><html lang="es"><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1"><title>Atlas Cinemático</title>'
        '<style>html,body{margin:0;background:#000;overflow:hidden}#stage,#stage canvas{position:fixed;inset:0}</style>'
        '<body><audio id="audio" preload="auto"></audio><div id="stage"></div>'
        + "\n".join(scripts) + "</body></html>"
    )
    (root / "index.html").write_text(page, encoding="utf-8")


def prepare_atlas_cinematic_scene(rec, scene, config):
    """Stamp the selected Atlas look without translating native layers to Showcase items."""
    style, _listing = selected_style(rec["design"], rec.get("estilo"))
    if style["revision"] != rec.get("style_revision"):
        raise ValueError("La revisión del estilo cambió; vuelve a seleccionar el estilo")
    if scene.get("format") != "atlas-v1":
        raise ValueError("Atlas Cinemático requiere format atlas-v1")
    if scene.get("look") not in (None, rec.get("estilo")):
        raise ValueError("El look inicial debe coincidir con el estilo seleccionado")
    if not (scene.get("layers") or scene.get("hud")):
        raise ValueError("La escena de Atlas Cinemático no tiene capas ni HUD")
    result = dict(scene)
    result.update(look=rec["estilo"], estilo=rec["estilo"], estiloRevision=style["revision"])
    cfg = json.loads(json.dumps(config))
    cases = cfg.setdefault("configs", [{}])
    if not isinstance(cases, list) or len(cases) != 1 or not isinstance(cases[0], dict):
        raise ValueError("Atlas Cinemático admite una configuración por episodio")
    cases[0].update(estilo=rec["estilo"], sceneUrl="assets/scene.json")
    cases[0].setdefault("lyricsUrl", "assets/lyrics.json")
    cases[0].setdefault("audio", {"src": "assets/song.mp3"})
    return {"scene": result, "config": cfg, "style_revision": style["revision"]}


def check_atlas_cinematic_scene(root, *, ready=True):
    """Run the engine-owned checker without importing the MCP scene adapter."""
    script = settings.templates_dir / "nodeatlas/atlas-cinematico/_atlas/produce.mjs"
    if not script.is_file():
        raise ValueError("No está disponible el verificador oficial Atlas Cinemático")
    try:
        result = subprocess.run(
            ["node", str(script), "check", str(root), *( ["--ready"] if ready else [])],
            capture_output=True, text=True, timeout=180, check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        raise ValueError("No se pudo ejecutar el verificador oficial Atlas Cinemático") from None
    decoder = json.JSONDecoder()
    payload = None
    for start, char in enumerate(result.stdout):
        if char != "{":
            continue
        try:
            candidate, _end = decoder.raw_decode(result.stdout[start:])
        except ValueError:
            continue
        if isinstance(candidate, dict) and "ok" in candidate:
            payload = candidate
            break
    if result.returncode or not payload or not payload.get("ok"):
        raise ValueError("El verificador oficial Atlas Cinemático rechazó la escena")
    return payload


def direct_narration_options(design):
    """Preserve the existing direct-producer voice recipe while resolving packaged policy."""
    fallback = ["--design", "binary", "--lead", "1.2", "--tail", "6.0"]
    package = packages(settings.templates_dir).get(design)
    if package is None or (profile_path := package.profile("direct_narration")) is None:
        return fallback
    value = json.loads(profile_path.read_text(encoding="utf-8"))
    if (not isinstance(value, dict) or value.get("design") != "binary"
            or value.get("lead_seconds") != "1.2" or value.get("tail_seconds") != "6.0"):
        raise ValueError("El perfil de narración directa no es compatible")
    return ["--design", value["design"], "--lead", value["lead_seconds"], "--tail", value["tail_seconds"]]


async def command(argv, log_path, timeout):
    with log_path.open("ab", buffering=0) as log:
        process = await asyncio.create_subprocess_exec(
            *map(str, argv),
            stdout=log,
            stderr=log,
            stdin=asyncio.subprocess.DEVNULL,
            start_new_session=True,
        )
        try:
            await asyncio.wait_for(process.wait(), timeout)
        except (asyncio.TimeoutError, asyncio.CancelledError):
            try:
                os.killpg(process.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
            try:
                await asyncio.wait_for(process.wait(), 10)
            except asyncio.TimeoutError:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                await process.wait()
            raise
        if process.returncode:
            raise RuntimeError(
                f"Paso nativo falló (código {process.returncode}); revisa el log"
            )


def validate_prepared(rec, root):
    """Validar un lote ya preparado sin ejecutar agente, voz ni render."""
    if rec["design"] == "cara-a-cara":
        from src.core.explainer.cara_a_cara_production import validate_prepared as validate
        return validate(rec, root)
    if rec["design"] == "atlas-en-movimiento":
        validate_atlas_episode_runtime(root)
    from src.core.explainer.producer import _read_phase, _script_hash
    from src.core.showcase.prepare import prepare_scene

    marker = _read_phase(root)
    if marker.get("phase") != "scene_ready" or marker.get("script_sha256") != _script_hash(root):
        raise ValueError("La voz/escena no corresponde al guion; usa Retomar")
    if not all((root / "assets" / name).is_file() for name in ("song.mp3", "lyrics.json", "scene.json")):
        raise ValueError("Faltan voz, transcripción o escena; usa Retomar")
    if is_atlas_cinematic(rec["design"]):
        current, _ = selected_style(rec["design"], rec.get("estilo"))
        if current["revision"] != rec["style_revision"]:
            raise ValueError("La revisión del estilo cambió; vuelve a seleccionar el estilo")
        scene = json.loads((root / "assets/scene.json").read_text(encoding="utf-8"))
        config = json.loads((root / "assets/config.json").read_text(encoding="utf-8"))
        check_atlas_cinematic_scene(root, ready=True)
        prepare_atlas_cinematic_scene(rec, scene, config)
        return
    api = service()
    if api.style(rec["design"], rec["estilo"])["revision"] != rec["style_revision"]:
        raise ValueError("La revisión del estilo cambió; vuelve a seleccionar el estilo")
    scene = json.loads((root / "assets/scene.json").read_text())
    if not (scene.get('hud') if is_news(rec['design']) else scene.get("layers" if rec["design"] == "mapas-satelitales" else "items")):
        raise ValueError("La escena no tiene componentes; usa Retomar")
    prepare_scene(api, rec["design"], estilo=rec["estilo"], scene=scene,
                  config=json.loads((root / "assets/config.json").read_text()), format="16x9")


async def run(owner, rec, resume):
    if rec["design"] == "cara-a-cara":
        from src.core.explainer.cara_a_cara_production import run as produce
        return await produce(owner, rec, resume)

    from src.core.explainer.producer import (
        _read_phase,
        _write_phase,
        _script_hash,
        _validate_script,
        ProductionState,
        KIT_DIR,
        host_timeout_seconds,
        agent_timeout_seconds,
    )
    from src.core.explainer.agent_context import ensure_private_workspace

    root = owner._root(rec) / rec["video_id"]
    log = Path(rec["log_path"])
    log.parent.mkdir(parents=True, exist_ok=True)
    if not resume:
        scaffold(rec, root)
        owner._prepare_video(rec, root)
    current_style, _ = selected_style(rec["design"], rec["estilo"])
    if current_style["revision"] != rec["style_revision"]:
        raise ValueError(
            "La revisión del estilo cambió desde el pedido; vuelve a seleccionar el estilo"
        )
    prepare_context(root, rec["design"], rec["estilo"])
    ensure_private_workspace(root)
    scope = AgentScope(
        writable_dir=str(root.resolve()), os_sandbox_dir=str(root.resolve())
    )
    timeout = max(
        settings.agent_production_timeout_seconds,
        agent_timeout_seconds(rec.get("target_minutes")),
    )
    marker = _read_phase(root)
    digest = _script_hash(root)
    if marker.get("phase") not in {
        "script_ready",
        "voice_ready",
        "storyboard",
        "scene_ready",
    }:
        await owner._update(
            rec["production_id"], state=ProductionState.producing.value, phase="guion"
        )
        result = await owner._run_agent(
            rec, root, log, scope, timeout, "guion", resume=resume
        )
        if not result.ok:
            raise RuntimeError("El agente no terminó el guion; usa Retomar")
    if rec["design"] == "atlas-en-movimiento":
        validate_atlas_episode_runtime(root)
    errors = _validate_script(root, rec.get("narrative_id"), rec.get("target_minutes"))
    if errors:
        raise ValueError("; ".join(errors))
    digest = _script_hash(root)
    tools = KIT_DIR / "tools"
    if (
        marker.get("script_sha256") != digest
        or not (root / "assets/song.mp3").is_file()
    ):
        _write_phase(root, "script_ready", digest)
        from src.core.explainer import host_media

        host_media.initialize_legacy_requests(
            root, rec.get("media") or [], allow_existing_references=resume
        )
        media = await host_media.prepare(root, rec["production_id"])
        if media.get("request_count"):
            host_media.apply_selection(
                root, rec["production_id"], media, require_nonempty=True
            )
        await owner._update(rec["production_id"], phase="voice")
        await command(
            [
                sys.executable,
                tools / "narrate.py",
                root / "assets/script.json",
                root / "work/narration",
                *direct_narration_options(rec["design"]),
            ],
            log,
            host_timeout_seconds(rec.get("target_minutes")),
        )
        shutil.copy2(root / "work/narration.mp3", root / "assets/song.mp3")
        _write_phase(root, "voice_ready", digest)
    if (
        marker.get("phase") not in {"storyboard", "scene_ready"}
        or marker.get("script_sha256") != digest
        or not (root / "assets/lyrics.json").is_file()
    ):
        await owner._update(rec["production_id"], phase="transcribe")
        await command(
            [
                sys.executable,
                tools / "transcribe.py",
                root / "assets/song.mp3",
                root / "assets/script.json",
                root / "assets/lyrics.json",
            ],
            log,
            host_timeout_seconds(rec.get("target_minutes")),
        )
        _write_phase(root, "storyboard", digest)
    await owner._update(rec["production_id"], phase="storyboard")
    existing_scene = root / "assets/scene.json"
    if (
        marker.get("phase") != "scene_ready"
        or marker.get("script_sha256") != digest
        or not existing_scene.is_file()
    ):
        if rec["design"] == "atlas-en-movimiento":
            script_path = root / "assets/script.json"
            script = json.loads(script_path.read_text())
            script.setdefault("escena", {})["estilo"] = rec["estilo"]
            _json(script_path, script)
            audio = script["escena"].get("audioCine")
            mix = audio is not False and (rec["estilo"] == "v3-cine" or audio is not None)
            await command(
                [
                    sys.executable,
                    settings.templates_dir
                    / "nodeatlas/atlas-en-movimiento/tools/build_scene.py",
                    root,
                ],
                log,
                max(120, host_timeout_seconds(rec.get("target_minutes"))) if mix else 120,
            )
        else:
            result = await owner._run_agent(
                rec, root, log, scope, timeout, "storyboard", resume=True
            )
            if not result.ok:
                raise RuntimeError("La escena no está terminada; usa Retomar")
    if rec["design"] == "atlas-en-movimiento":
        validate_atlas_episode_runtime(root)
    scene_path = root / "assets/scene.json"
    scene = json.loads(scene_path.read_text())
    if is_atlas_cinematic(rec["design"]):
        if _script_hash(root) != digest:
            raise ValueError("El guion cambió durante la preparación; retoma para regenerar voz y tiempos")
        summary = check_atlas_cinematic_scene(root, ready=True)
        prepared = prepare_atlas_cinematic_scene(
            rec, scene, json.loads((root / "assets/config.json").read_text(encoding="utf-8"))
        )
        _json(scene_path, prepared["scene"])
        _json(root / "assets/config.json", prepared["config"])
        write_atlas_cinematic_index(root)
        _write_phase(root, "scene_ready", digest)
        manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
        manifest.update(
            estilo=rec["estilo"], style_revision=rec["style_revision"], status="en progreso",
            quality_issues=["Revisión visual estricta en 16:9 y 9:16 pendiente."],
        )
        _json(root / "manifest.json", manifest)
        from src.adapters.content.local_inventory import LocalContentInventory
        from src.core.content_registry import index_production_assets
        await index_production_assets(rec["video_id"], root, LocalContentInventory())
        await owner._update(
            rec["production_id"], state=ProductionState.incomplete.value, phase="review",
            video_status="en progreso", error="Revisión visual en ambos formatos pendiente.",
        )
        return summary
    if not (scene.get('hud') if is_news(rec['design']) else scene.get("layers" if rec["design"] == "mapas-satelitales" else "items")):
        raise ValueError("La escena necesita componentes visuales")
    if _script_hash(root) != digest:
        raise ValueError("El guion cambió; retoma para regenerar voz y tiempos")
    from src.core.showcase.prepare import prepare_scene

    api = service()
    prepared = prepare_scene(
        api,
        rec["design"],
        estilo=rec["estilo"],
        scene=scene,
        config=json.loads((root / "assets/config.json").read_text()),
        format="16x9",
    )
    _json(scene_path, prepared["scene"])
    _write_phase(root, "scene_ready", digest)
    _json(root / "assets/config.json", prepared["config"])
    manifest = json.loads((root / "manifest.json").read_text())
    manifest.update(
        estilo=rec["estilo"],
        style_revision=rec["style_revision"],
        status="en progreso",
        quality_issues=[
            "Revisión visual de escena nativa pendiente en ambos formatos."
        ],
    )
    _json(root / "manifest.json", manifest)
    from src.adapters.content.local_inventory import LocalContentInventory
    from src.core.content_registry import index_production_assets

    await index_production_assets(rec["video_id"], root, LocalContentInventory())
    await owner._update(
        rec["production_id"],
        state=ProductionState.incomplete.value,
        phase="review",
        video_status="en progreso",
        error="Revisión visual de escena nativa pendiente en ambos formatos.",
    )
