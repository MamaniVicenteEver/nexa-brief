"""Stage instructions with the original public content."""
from src.core.agent.prompt_loader import load_prompt
from src.core.agent.registry import packages
from src.config.settings import settings
from src.core.agente.designs import rough
from .config import DESIGN, design_flow
from .catalog import public_catalog

def brief(record: dict, stage: str, root=None) -> dict:
    if stage == "publicacion":
        from .publication import brief_publication
        return brief_publication(record, root)
    package = packages(settings.templates_dir)[DESIGN]
    prompt = load_prompt(package, design_flow().step(stage))
    if stage != "escenas":
        result = rough.brief(record, stage, root)
        base = f"Video about «{record['topic']}». Instructions: {record.get('description') or 'none'}. Produce the editorial content in Latin American Spanish."
        result["instrucciones"] = base + " " + prompt
        return result
    return {"etapa":stage,"instrucciones":prompt,"limites":{
        "piezas":public_catalog(),"formato":{"planos":[
            {"tipo":"atlas.introv1","segundo":0,"duracion":5,"parametros":{"text":"EXAMPLE TITLE"}},
            {"tipo":"atlas.country","ancla":"exact spoken phrase","parametros":{"country":"Germany","label":"Germany"}}]},
        "reglas":{"duracion_o_hasta":"provide at most one of duration or until",
                  "segundo_o_ancla":"provide exactly one second or anchor"}}}
