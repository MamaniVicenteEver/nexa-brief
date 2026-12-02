"""Package prompts combined with the common stage contracts."""

from src.core.agent.prompt_loader import load_prompt
from src.core.agente.designs import rough, rough_catalog

from .config import DESIGN, design_flow, package
from .publication import brief_publication


def brief(record, stage, root=None):
    if stage == "publicacion":
        return brief_publication(record, root)
    instruction = load_prompt(package(), design_flow().step(stage))
    if stage != "escenas":
        result = rough.brief(record, stage, root)
        result["instrucciones"] += "\n\n" + instruction
        return result
    return {
        "etapa": stage,
        "instrucciones": instruction + (
            " If the script defines a final question, use common.question with that exact text and "
            "anchor its end to the start of the closing."
        ),
        "limites": {
            "piezas": rough_catalog.public_catalog(DESIGN),
            "formato": {"planos": [
                {"tipo": "imperio.introv1", "segundo": 0, "duracion": 8, "parametros": {"text": "EXAMPLE TITLE"}},
                {"tipo": "imperio.city", "ancla": "exact spoken phrase",
                 "parametros": {"target": [0, 51.48], "label": "GREENWICH"}},
            ]},
            "reglas": {"duracion_o_hasta": "provide at most one duration or until",
                       "segundo_o_ancla": "provide exactly one second or anchor"},
        },
    }
