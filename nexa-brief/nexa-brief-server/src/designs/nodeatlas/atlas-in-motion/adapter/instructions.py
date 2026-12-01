"""Compose the existing Atlas in Motion instructions and runtime context."""

from __future__ import annotations

from pathlib import Path
from src.core.agente.designs import docs
from src.core.agente.flow import StageError
from .config import _target_limits, media_limits, research_limits, REVIEW_FORMATS, package, design_flow
from .runtime import _service
from .research import _available_claim_ids
from .script import _story_contract
from .scenes import _catalog_context, _style_context, scene_context
from src.core.agent.prompt_loader import prompt_file
from .publication import brief_publication


def _base(rec: dict) -> str:
    return (
        f"Video about «{rec['topic']}». Instructions: {rec.get('description') or 'none'}. "
        "Write editorial content in Latin American Spanish. Do not reuse facts, figures, names or scenes from examples. "
        f"Selected style: {rec.get('estilo') or 'design default'}."
    )


def _docs(stage: str) -> str:
    from src.core.agente.designs.english_guidance import translate_guidance
    if stage in {"investigacion", "medios"}:
        original = docs.read(prompt_file(package(), design_flow().step(stage).prompt), ["1.", "3."])
    elif stage == "guion":
        original = docs.read(prompt_file(package(), design_flow().step(stage).prompt), ["1.", "2.", "3."])
    elif stage == "escenas":
        original = docs.read(prompt_file(package(), design_flow().step(stage).prompt), ["3."])
    else:
        return ""
    return translate_guidance("atlas-en-movimiento", stage, original)


def brief(rec: dict, stage: str, root: Path | None = None) -> dict:
    if stage == "publicacion":
        return brief_publication(rec, root)
    if stage not in {"investigacion", "guion", "medios", "escenas"}:
        raise StageError([{"campo": "etapa", "problema": "no instructions available"}], "ERR_WRONG_STAGE")
    base = _base(rec)
    limits = {}
    if stage == "investigacion":
        limits = {**research_limits(), "hechos_min": max(6, int(float(rec.get("target_minutes") or 10) * 1.5))}
        instruction = (
            "Research the topic with verifiable sources and dates. Separate confirmed facts, disputed facts and context. "
            "Submit a facts ledger with short identifiers and one source link per row; do not invent quotations.\n\n"
            + _docs(stage)
        )
    elif stage == "guion":
        targets = _target_limits(rec)
        limits = {
            "segmentos": [max(targets["segments"][0], len(_story_contract(rec).get("actos_obligatorios", []))),
                          targets["segments"][1]],
            "palabras_total": targets["words"],
            "palabras_por_segmento_max": 2500,
            "claim_ids": {"opcional": True, "ids_disponibles": sorted(_available_claim_ids(root)) if root else [],
                          "regla": "si se envía, cada id debe existir como hecho respaldado por una fuente del ledger"},
            "loop": {"opcional": True, "opciones": ["abre", "cierra", "ninguno"]},
            **_story_contract(rec),
        }
        instruction = (
            "Write the script as spoken text, with one segment per narrative unit. Include ordered identifiers `s01`, `s02` and so on, "
            "text and tone. If the narrative contract requires them, add act, intensity and the on-screen question in the specified final act. "
            "Fact identifiers and the micro-loop are optional; if identifiers are used, choose only facts supported by the ledger. "
            "Do not write the scene plan yet; submit it after the voice is prepared and media are reviewed.\n\n" + _docs(stage)
        )
    elif stage == "medios":
        limits = {**media_limits(), "formatos": ["jpg", "png", "webp"], "credito": "autor, licencia y enlace de origen"}
        instruction = (
            "Find relevant images or documents licensed for publication. For each file provide an identifier, a description of what it shows "
            "and its credit information. Do not use material you cannot attribute. The later plan refers to each file by identifier, "
            "without a URL or path.\n\n" + _docs(stage)
        )
    else:
        service = _service()
        style = _style_context(service, rec)
        catalog = _catalog_context(service, rec)
        scene = scene_context(root, rec) if root else {"segmentos": [], "duracion_s": None, "imagenes_disponibles": []}
        limits = {
            "estilo": style,
            "formatos_revision": list(REVIEW_FORMATS),
            "piezas": catalog["piezas"],
            "segmentos_y_voz": scene["segmentos"],
            "duracion_s": scene["duracion_s"],
            "imagenes_disponibles": scene["imagenes_disponibles"],
            "formato_del_plan": {
                "lugares": {"Lugar declarado": [-65.2, -19.5]},
                "segmentos": [{"id": "s01", "plan": {
                    "camara": {"center": [-65.2, -19.5], "zoom": 5},
                    "texto": {"fecha": "FECHA DEL LEDGER", "lugar": "LUGAR", "titular": "TITULAR VERIFICADO"},
                    "componentes": [{"tipo": "army.advance", "ancla": "palabra exacta", "desfase_s": 0,
                                     "duracion_s": 8, "parametros": {"at": [-65.2, -19.5], "flag": "XX"}}],
                    "medios": [{"tipo": "document.clip", "ancla": "palabra exacta", "duracion_s": 6,
                                "parametros": {"medio_id": "id-de-imagen", "caption": "DOCUMENTO"}}],
                }}],
            },
            "reglas": {"ids": "conserva todos los ids sNN del guion en el mismo orden",
                       "apoyo_visual": "each segment needs a non-text visual that represents the fact",
                       "anclas": "use a word that appears in the segment transcript",
                       "medios": "use only available identifiers and preserve their credits"},
        }
        instruction = (
            "Before composing, search the paginated catalog by family or word with `buscar_componentes_atlas` and use "
            "`consultar_componente_atlas` for each selected type; in the English flow use `v2_search_atlas_components` and "
            "`v2_get_atlas_component`. Use the full schemas from those queries to prepare a plan valid in both formats. "
            "The complete catalog in this brief remains the compatibility reference. Then compose a visual plan using components "
            "available for the selected style. Assign each script segment a camera, brief factual text and catalog components. Choose each "
            "component for the fact it represents; use an exact voice anchor, an offset, and a duration or final exit segment. For images "
            "and documents, provide a media identifier already listed in the context. Visible data must be supported by the research. "
            "Do not add facts, paths, code or components outside the catalog.\n\n" + _docs(stage)
        )
    return {"etapa": stage, "instrucciones": base + " " + instruction, "limites": limits}
