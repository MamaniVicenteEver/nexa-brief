from src.core.agent.prompt_loader import load_prompt
from src.core.agent.registry import packages
from src.config.settings import settings
from src.core.agente.designs import rough
from .config import DESIGN, design_flow

def brief(record, stage, root=None):
    result = rough.brief(record, stage, root)
    if stage == "publicacion":
        return result
    prompt = load_prompt(packages(settings.templates_dir)[DESIGN], design_flow().step(stage))
    base = f"Video about «{record['topic']}». Instructions: {record.get('description') or 'none'}. Produce the editorial content in Latin American Spanish."
    result["instrucciones"] = base + " " + prompt
    return result
