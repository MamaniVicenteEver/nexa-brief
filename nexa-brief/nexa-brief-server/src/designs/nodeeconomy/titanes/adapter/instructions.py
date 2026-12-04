"""Combine the TITANES prompts with the shared stage contracts."""

from src.core.agent.prompt_loader import load_prompt
from src.core.agente.designs import rough

from .config import design_flow, package
from .publication import brief_publication
from .research import media_limits, minimum_images
from .scenes import layer_catalog, public_components


def brief(record, stage, root=None):
    if stage == "publicacion":
        return brief_publication(record, root)
    prompt = load_prompt(package(), design_flow().step(stage))
    if stage in {"investigacion", "guion"}:
        result = rough.brief(record, stage, root)
        result["instrucciones"] += "\n\n" + prompt
        return result
    if stage == "medios":
        return {"etapa": stage, "instrucciones": prompt, "limites": {
            **media_limits(), "imagenes_min": minimum_images(record), "clips_min": 0,
        }}
    return {"etapa": stage, "instrucciones": prompt, "limites": {
        "piezas": public_components(), "capas_aprobadas": layer_catalog(),
        "formato": {"planos": [
            {"tipo": "titanes.introv1", "segundo": 0, "duracion": 6,
             "parametros": {"text": "TÍTULO DE EJEMPLO"}},
            {"tipo": "titanes.foto", "ancla": "frase exacta de la transcripción",
             "duracion": 7, "parametros": {"src": "id-de-imagen"},
             "muestra": "Sujeto visible", "busqueda": "Consulta utilizada",
             "revision_medio": "Cómo coincide la fotografía con lo narrado"},
        ]},
    }}
