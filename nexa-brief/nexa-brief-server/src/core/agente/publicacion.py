"""Paquete de publicación v2 del modo asistente.

La IA recibe el contexto (reglas vigentes de las estrategias, los tres componentes de miniatura del
Showcase, medios, segmentos con sus tiempos y un ejemplo con marcadores) y entrega los textos y la
elección de miniatura. El servidor calcula lo que no es texto (capítulos con tiempos reales, fuentes y
créditos del propio video), arma el paquete v2, lo valida con las mismas reglas de la app y solo
entonces renderiza las miniaturas y deja el video listo.
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Literal

import structlog
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from src.config.settings import settings
from src.core.agente.flow import StageError
from src.core.explainer.publishing.checks import check_package
from src.core.explainer.publishing.package import PublishPackage
from src.core.explainer.publishing.store import save_package
from src.core.explainer.publishing.strategies import ActiveStrategies, active_strategies

logger = structlog.get_logger(__name__)

OPCIONES = ("A", "B", "C")
ELEGIDA_A_CAMPO = {"A": "text_only", "B": "with_image", "C": "tabloid"}
COMPONENTES = {"A": "noticiero.miniatura-texto", "B": "noticiero.miniatura-texto-imagen",
               "C": "noticiero.miniatura-tabloide"}
MAX_CAPITULOS = 20
_VIEW = "/api/v1/explainer/files/_tools/explainer-kit/showcase/stage.html"


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


Opcion = Literal["A", "B", "C"]


class TituloYouTube(_Strict):
    opcion: Opcion
    texto: str = Field(min_length=3, max_length=100)
    estrategia: int = Field(ge=1, le=99, description="Número del gancho de la estrategia de títulos vigente.")
    emocion: str = Field(min_length=2, max_length=40)


class Facebook(_Strict):
    titulo: str = Field(min_length=3, max_length=100)
    primera_linea: str = Field(min_length=3, max_length=300)


class TikTok(_Strict):
    texto: str = Field(min_length=3, max_length=200)


class Titulos(_Strict):
    youtube: list[TituloYouTube] = Field(min_length=1, max_length=3)
    elegido: Opcion = "A"
    facebook: Facebook
    tiktok: TikTok


class TextoSolo(_Strict):
    lineas: list[str] = Field(min_length=2, max_length=3)
    resaltado: str = ""
    pareja: Opcion = "B"


class RevisionImagen(_Strict):
    imagen: str
    veredicto: Literal["elegida", "descartada"] = "elegida"
    razon: str = Field(min_length=3, max_length=300)


class TextoImagen(_Strict):
    texto: str = Field(min_length=2, max_length=120)
    imagen: str = Field(description="Id de un medio de la lista de medios (assets/media).")
    lado: Literal["left", "right"] = "right"
    composicion: str = Field(min_length=5, max_length=300)
    pareja: Opcion = "A"
    revision: list[RevisionImagen] = Field(default_factory=list)


class Tabloide(_Strict):
    texto: str = Field(min_length=2, max_length=120)
    imagen: str | None = Field(default=None, description="Id de un medio de la lista de medios.")
    acento: str = ""
    cifra: str = Field(default="", description="Cifra y leyenda con dígitos, del guion (ej.: «250 PUESTOS»).")
    paleta: Literal["brand", "alert"] = "brand"
    modo: Literal["impact", "split"] = "impact"
    marca: bool = False
    foco: list[float] | None = Field(default=None, description="[x, y, r] normalizados sobre la foto visible.")
    pareja: Opcion = "A"
    lado: Literal["left", "right"] = "right"
    revision: list[RevisionImagen] = Field(default_factory=list)


class Miniatura(_Strict):
    elegida: Opcion
    texto: TextoSolo
    texto_imagen: TextoImagen
    tabloide: Tabloide | None = None


class Capitulo(_Strict):
    segmento: str = Field(description="Id de un segmento del guion (s01, s02…).")
    titulo: str = Field(min_length=3, max_length=80)


class Descripcion(_Strict):
    gancho: str = Field(min_length=10, max_length=600)
    contexto: str = Field(min_length=10, max_length=1500)
    reflexion: str = Field(min_length=10, max_length=600)
    pregunta: str = Field(min_length=5, max_length=200)
    capitulos: list[Capitulo] = Field(min_length=1, max_length=MAX_CAPITULOS)
    agradecimiento: str | None = None
    agradecimiento_tema: str = ""


class Etiquetas(_Strict):
    youtube: list[str] = Field(min_length=1, max_length=20)
    hashtags_youtube: list[str] = Field(min_length=1, max_length=5)
    tiktok: list[str] = Field(min_length=1, max_length=6)
    facebook: list[str] = Field(min_length=1, max_length=4)


class PublicacionIn(_Strict):
    titulos: Titulos
    miniatura: Miniatura
    descripcion: Descripcion
    etiquetas: Etiquetas
    comentario_fijado: str = Field(min_length=10, max_length=600)


# ── contexto para la IA ─────────────────────────────────────────────────────

def _mmss(seconds: float) -> str:
    total = int(seconds)
    return f"{total // 60}:{total % 60:02d}"


def _segundos(at: str) -> int:
    minutos, segundos = at.split(":")
    return int(minutos) * 60 + int(segundos)


def _en_rango(bounds) -> list[int]:
    return [int(bounds[0]), int(bounds[1])]


def reglas(s: ActiveStrategies) -> dict:
    """Las reglas vigentes de cada pieza, tal como las valida el servidor."""
    t, th, d, p, g, pin, gr = s.title, s.thumbnail, s.description, s.platforms, s.tags, s.pinned, s.gratitude
    ganchos = [{"numero": int(k), "nombre": v.name, "emocion": v.emotion, "plantilla": v.template}
               for k, v in sorted(t.hook_strategies.items(), key=lambda kv: int(kv[0]))]
    return {
        "titulos": {"estrategia": t.id, "cantidad": t.options, "maximo_caracteres": t.max_chars,
                    "emociones_distintas": t.distinct_emotions, "ganchos": ganchos, "filtro": t.wow_filter},
        "miniaturas": {"estrategia": th.id,
                       "solo_texto": {"palabras": _en_rango(th.text_only.words),
                                      "renglones": _en_rango(th.text_only.lines),
                                      "maximo_por_renglon": th.text_only.max_chars_per_line},
                       "con_imagen": {"palabras": _en_rango(th.with_image.words)},
                       "criterios_imagen": th.image_criteria,
                       "no_repetir_del_titular_de_pareja": (
                           f"ninguna palabra de {th.min_shared_word_length} o más letras del título de la pareja")},
        "descripcion": {"estrategia": d.id, "capitulos_minimo": d.chapters.min_count,
                        "separacion_minima_segundos": d.chapters.min_gap_seconds,
                        "maximo_caracteres": d.max_chars},
        "plataformas": {"estrategia": p.id, "facebook_primera_linea_maximo": p.facebook_first_line_max_chars,
                        "tiktok_maximo": p.tiktok_caption_max_chars,
                        "hashtags_prohibidos": list(p.forbidden_hashtags)},
        "etiquetas": {"estrategia": g.id, "youtube_tags": _en_rango(g.youtube_tags),
                      "youtube_tags_maximo_caracteres": g.youtube_tags_max_chars,
                      "hashtags_obligatorios": {k: list(v) for k, v in s.category.required_hashtags.items()},
                      "hashtags_youtube": _en_rango(g.youtube_hashtags),
                      "tiktok": _en_rango(g.tiktok_hashtags), "facebook": _en_rango(g.facebook_hashtags)},
        "comentario_fijado": {"estrategia": pin.id, "apertura": pin.opener, "preguntas": pin.questions,
                              "maximo_caracteres": pin.max_chars,
                              "aperturas_prohibidas": list(pin.forbidden_openers), "tono": list(pin.tone)},
        "agradecimiento": {"estrategia": gr.id, "variantes": sorted(gr.variants)},
    }


def componentes(design_id: str) -> list[dict]:
    """Los tres componentes de miniatura, tal como están en el catálogo de Showcase del diseño."""
    path = settings.templates_dir / "_tools" / "design-definitions" / design_id / "catalog.json"
    entries = {e["name"]: e for e in json.loads(path.read_text(encoding="utf-8")).get("entries", [])}
    out = []
    # Los componentes de Rough son las mismas aperturas que utiliza el renderizador.
    rough = {"A": "rough.introv1", "B": "rough.introv2", "C": "common.tabloid"}
    names = rough if design_id == "rough" else COMPONENTES
    for option in OPCIONES:
        entry = entries.get(names[option])
        if entry is None:
            continue
        if design_id == "rough":
            # El catálogo contiene ejemplos editoriales y rutas internas. Solo se exponen
            # metadatos del contrato y un ejemplo genérico seguro para el cliente.
            params = {key: {k: spec[k] for k in ("type", "required", "options", "min", "max")
                            if spec.get(k) is not None}
                      for key, spec in entry.get("params", {}).items()}
            example = {"text": "TÍTULO DE EJEMPLO"}
            if option == "B":
                example["src"] = "id-de-imagen"
            out.append({"opcion": option, "componente": entry["name"], "nombre": entry.get("label", ""),
                        "resumen": entry.get("summary", ""), "uso": "", "parametros": params,
                        "ejemplo": example})
            continue
        out.append({
            "opcion": option,
            "componente": entry["name"],
            "nombre": entry.get("label", ""),
            "resumen": entry.get("summary", ""),
            "uso": (entry.get("data") or {}).get("uso", ""),
            "parametros": {k: {kk: vv for kk, vv in v.items() if vv not in (None, "")}
                           for k, v in entry.get("params", {}).items()},
            "ejemplo": entry.get("example", {}),
        })
    return out


def contexto(root: Path, *, design_id: str, categoria: str, ejemplo: dict, segmentos: list[dict],
             estrategias: ActiveStrategies | None = None) -> dict:
    """Lo que la IA necesita para escribir la publicación: reglas, componentes, medios, segmentos y ejemplo."""
    strategies = estrategias or active_strategies(categoria)
    licencias = _leer(root / "licencias.json", {"medios": []}).get("medios", [])
    if design_id == "rough":
        licencias = [m for m in licencias if str(m.get("archivo", "")).lower().endswith(".jpg")]
    return {
        "categoria": categoria,
        "reglas": reglas(strategies),
        "miniaturas": componentes(design_id),
        "medios": [{"id": m["id"], "muestra": m.get("muestra", ""), "credito": m.get("credito", ""),
                    "licencia": m.get("licencia", "")} for m in licencias],
        "segmentos": segmentos,
        "ejemplo": ejemplo,
    }


def _leer(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


# ── mapeo a paquete v2 ──────────────────────────────────────────────────────

_CAMPO = (
    ("thumbnail.text_only", "miniatura.texto"),
    ("thumbnail.with_image", "miniatura.texto_imagen"),
    ("thumbnail.tabloid", "miniatura.tabloide"),
    ("thumbnail.chosen", "miniatura.elegida"),
    ("thumbnail", "miniatura"),
    ("titles.youtube", "titulos.youtube"),
    ("titles.facebook", "titulos.facebook"),
    ("titles.tiktok", "titulos.tiktok"),
    ("titles.chosen", "titulos.elegido"),
    ("description.chapters", "descripcion.capitulos"),
    ("description", "descripcion"),
    ("tags", "etiquetas"),
    ("pinned_comment", "comentario_fijado"),
    ("sources", "fuentes"),
    ("credits", "creditos"),
)


def campo_mcp(path: str) -> str:
    """Traduce una ruta del paquete v2 a la ruta de la entrega que escribe la IA."""
    for origen, destino in _CAMPO:
        if path == origen or path.startswith(origen + ".") or path.startswith(origen + "["):
            return destino + path[len(origen):]
    return "publicacion" if not path else path


def _errores_pydantic(exc: ValidationError) -> list[dict]:
    return [{"campo": campo_mcp(".".join(str(p) for p in e["loc"])), "problema": e["msg"][:200]}
            for e in exc.errors()[:30]]


def _archivo(medio: str | None) -> str | None:
    return f"{medio}.jpg" if medio else None


def _lineas_fuentes(research: list[dict]) -> list[str]:
    out = []
    for s in research:
        partes = [str(s.get("titulo", "")).strip(), str(s.get("fecha", "")).strip(), str(s.get("url", "")).strip()]
        out.append(" · ".join(p for p in partes if p))
    return out


def _lineas_creditos(licencias: list[dict]) -> list[str]:
    out = []
    for m in licencias:
        archivo = Path(str(m.get("archivo", m.get("id", "")))).name
        out.append(f"{archivo} — {m.get('credito', '')} · {m.get('licencia', '')} · {m.get('url', '')}")
    return out


def paquete_datos(payload: PublicacionIn, *, categoria: str, inicios: dict[str, float],
                  research: list[dict], licencias: list[dict]) -> dict:
    """Arma el paquete v2 (datos) a partir de la entrega de la IA y de lo que ya sabe el servidor."""
    m = payload.miniatura
    texto_imagen = payload.miniatura.texto_imagen
    tabloide = m.tabloide
    capitulos = []
    for cap in payload.descripcion.capitulos:
        if cap.segmento not in inicios:
            raise StageError([{"campo": "descripcion.capitulos", "problema": f"el segmento {cap.segmento} no existe en el guion"}])
        capitulos.append({"at": _mmss(inicios[cap.segmento]), "title": cap.titulo})
    capitulos = sorted({c["at"]: c for c in capitulos}.values(), key=lambda c: _segundos(c["at"]))
    thumbnail = {
        "text_only": {"lines": m.texto.lineas, "highlight": m.texto.resaltado, "pair_title": m.texto.pareja},
        "with_image": {"text": texto_imagen.texto, "image": _archivo(texto_imagen.imagen),
                       "composition": texto_imagen.composicion, "pair_title": texto_imagen.pareja,
                       "image_side": texto_imagen.lado,
                       "image_review": [{"image": _archivo(r.imagen), "verdict": r.veredicto, "reason": r.razon}
                                        for r in texto_imagen.revision]},
        "chosen": ELEGIDA_A_CAMPO[m.elegida],
        "kicker": "",
    }
    if tabloide is not None:
        thumbnail["tabloid"] = {
            "text": tabloide.texto, "image": _archivo(tabloide.imagen), "image_side": tabloide.lado,
            "accent": tabloide.acento, "bullet": tabloide.cifra, "palette": tabloide.paleta,
            "mode": tabloide.modo, "marker": tabloide.marca, "focus": tabloide.foco, "pair_title": tabloide.pareja,
            "image_review": [{"image": _archivo(r.imagen), "verdict": r.veredicto, "reason": r.razon}
                             for r in tabloide.revision],
        }
    t = payload.titulos
    return {
        "schema_version": 2,
        "category": categoria,
        "preserve_opening": True,
        "thumbnail": thumbnail,
        "titles": {
            "youtube": [{"option": x.opcion, "text": x.texto, "strategy": x.estrategia, "emotion": x.emocion}
                        for x in t.youtube],
            "chosen": t.elegido,
            "facebook": {"title": t.facebook.titulo, "first_line": t.facebook.primera_linea},
            "tiktok": {"caption": t.tiktok.texto},
        },
        "description": {
            "hook": payload.descripcion.gancho, "context": payload.descripcion.contexto,
            "chapters": capitulos, "reflection": payload.descripcion.reflexion,
            "question": payload.descripcion.pregunta, "gratitude": payload.descripcion.agradecimiento,
            "gratitude_topic": payload.descripcion.agradecimiento_tema,
        },
        "sources": _lineas_fuentes(research),
        "credits": _lineas_creditos(licencias),
        "tags": {"youtube": payload.etiquetas.youtube, "youtube_hashtags": payload.etiquetas.hashtags_youtube,
                 "tiktok": payload.etiquetas.tiktok, "facebook": payload.etiquetas.facebook},
        "pinned_comment": payload.comentario_fijado,
    }


def validar(root: Path, data: dict, *, categoria: str, duration: float | None,
            estrategias: ActiveStrategies | None = None) -> tuple[PublishPackage, list[dict]]:
    """Valida el paquete con las reglas de la app: (paquete, avisos). Lanza StageError con los errores por campo."""
    try:
        package = PublishPackage.model_validate(data)
    except ValidationError as exc:
        raise StageError(_errores_pydantic(exc)) from None
    strategies = estrategias or active_strategies(categoria)
    issues = check_package(package, strategies, root, duration)
    errors = [{"campo": campo_mcp(i.field), "problema": i.message[:300]} for i in issues if i.level == "error"]
    if errors:
        raise StageError(errors[:40])
    avisos = [{"campo": campo_mcp(i.field), "problema": i.message[:300]} for i in issues if i.level != "error"]
    return package, avisos


def validar_final(root: Path, rec: dict, *, duration: float) -> None:
    """Comprueba el paquete guardado con las mismas reglas que usa la revisión de la app."""
    from src.core.explainer.catalog import get_video
    from src.core.explainer.publishing.store import load_package
    from src.core.explainer.publishing.strategies import strategies_for_review

    try:
        package = load_package(root)
        video = get_video(rec["video_id"])
        if package is None or video is None or Path(video.path).resolve() != root.resolve():
            raise ValueError("falta el paquete o el video")
        issues = check_package(package, strategies_for_review(video), root, duration)
    except Exception as exc:
        raise StageError([{"campo": "publicacion", "problema": "no se pudo validar el paquete guardado"}]) from exc
    errors = [{"campo": campo_mcp(i.field), "problema": i.message[:300]}
              for i in issues if i.level == "error"]
    if errors:
        raise StageError(errors[:40])


def inicios_de(segmentos: list[tuple[str, float, float]]) -> dict[str, float]:
    return {sid: t0 for sid, t0, _t1 in segmentos}


async def entregar(producer, rec: dict, root: Path, body: dict, *, categoria: str, design_id: str,
                   inicios: dict[str, float], duration: float | None, research: list[dict],
                   licencias: list[dict], estrategias: ActiveStrategies | None = None) -> dict:
    """Valida la publicación de la IA, guarda el paquete v2 y deja las miniaturas renderizándose."""
    from src.core.agente import flow
    from src.core.explainer import runtime
    from src.core.task_ownership import task_is_owned
    async with runtime.named_lock(f"agente-publicacion-{rec['production_id']}"):
        current = producer.get(rec["production_id"])
        if task_is_owned("agente-post", rec["production_id"]) or current.get("agente_stage") != "publicacion" or current.get("agente_wait") != "input":
            raise StageError([{"campo": "job", "problema": "la etapa de publicación no está disponible"}], "ERR_WRONG_STAGE")
        try:
            payload = PublicacionIn.model_validate(body)
        except ValidationError as exc:
            raise StageError(_errores_pydantic(exc)) from None
        data = paquete_datos(payload, categoria=categoria, inicios=inicios, research=research, licencias=licencias)
        strategies = estrategias or active_strategies(categoria)
        package, avisos = validar(root, data, categoria=categoria, duration=duration, estrategias=strategies)
        save_package(root, package, strategies)
        await flow.launch_owned_post(producer, rec["production_id"], "publicacion", agente_stage="publicacion", agente_wait="running",
                                     agente_post="running", agente_post_kind="publicacion", state="incomplete",
                                     phase="miniaturas", error=None, agente_msg="")
    return {"etapa": "miniaturas", "estado": "processing", "siguiente": "consultar_trabajo",
            "avisos": avisos[:20]}



# ── miniaturas en segundo plano ─────────────────────────────────────────────

_TASKS: dict[str, asyncio.Task] = {}


def lanzar_render(producer, production_id: str) -> None:
    task = asyncio.create_task(_renderizar(producer, production_id))
    _TASKS[production_id] = task
    task.add_done_callback(lambda _t: _TASKS.pop(production_id, None))


async def _renderizar(producer, production_id: str) -> None:
    from src.core.agente import flow, revision
    from src.core.explainer import thumbnails
    from src.core.explainer.catalog import get_video

    rec = producer.get(production_id)
    root = flow.root_of(producer, rec)
    try:
        async with revision.revision_lock():
            package = json.loads((root / "publish.json").read_text(encoding="utf-8"))
            hook = getattr(flow.adapter(rec), "prepare_publication", None)
            if hook is not None:
                await hook(producer, rec, root)
            opciones = ("A", "B") + (("C",) if package.get("thumbnail", {}).get("tabloid") else ())
            video = get_video(rec["video_id"])
            if video is None:
                raise RuntimeError("video fuera del catálogo")
            files = await thumbnails.render(video, options=opciones, orientation="16x9")
            faltan = [o for o in opciones if o not in files]
            if faltan:
                raise RuntimeError(f"miniaturas sin render: {faltan}")
            manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
            await flow.finish(producer, rec, root, duration=float(manifest.get("duration_seconds") or 0))
    except StageError as exc:
        logger.warning("agente_publicacion_final_invalida", production_id=production_id, fields=exc.fields)
        await producer._update(production_id, agente_post="done", agente_post_kind="publicacion",
                               agente_stage="publicacion", agente_wait="input", state="incomplete",
                               phase="publicacion", agente_msg="El paquete guardado no pasó la revisión final; corrige la publicación.",
                               error=None)
    except Exception as exc:  # noqa: BLE001 - al asistente solo llega el motivo general
        logger.error("agente_miniaturas_fallo", production_id=production_id, error=repr(exc)[:400])
        await producer._update(production_id, agente_post="failed", agente_post_kind="publicacion",
                               agente_wait="failed", state="failed",
                               agente_msg="no se pudieron renderizar las miniaturas; usa Reintentar",
                               error="no se pudieron renderizar las miniaturas; usa Reintentar")

