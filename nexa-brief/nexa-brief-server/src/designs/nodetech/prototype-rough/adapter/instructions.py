from src.core.agent.prompt_loader import load_prompt
from src.core.agent.registry import packages
from src.config.settings import settings
from src.core.agente.designs import rough
from .config import DESIGN, design_flow
from .direction import ACTS, budget, selected


def brief(record, stage, root=None):
    base = f"Tema «{record['topic']}». Pedido «{record.get('description') or ''}». Español latinoamericano."
    plan = record.get("rough_direction")
    if stage == "direccion":
        result = {"etapa": stage, "limites": {"budget": budget(record)}}
    else:
        result = rough.brief(record, stage, root)
        if not plan:  # Mantener instrucciones y validación de producciones ya iniciadas.
            return result
        result["limites"].update(direction=selected(plan), budget=budget(record))
    if stage == "publicacion":
        result["instrucciones"] += (
            " El título, las tres miniaturas y la primera escena deben prometer la misma prueba para este público. "
            "Ajusta la idea visual a lo demostrado. Mantén la selección de recetas indicada y evita predicciones como certezas.")
    else:
        prompt = load_prompt(packages(settings.templates_dir)[DESIGN], design_flow().step(stage))
        result["instrucciones"] = base + " " + prompt
    if stage == "guion" and record.get("narrative_id") == "narrative_amarillista_v2":
        limits = result["limites"]
        for act in limits["actos"]:
            if act["id"] in ACTS:
                act.update(funcion=ACTS[act["id"]], reglas=[])
        limits["reglas_del_guion"] = ["Mantén los datos verificados y las restricciones de apertura. La tensión está en la prueba, no en gritar."]
    return result
