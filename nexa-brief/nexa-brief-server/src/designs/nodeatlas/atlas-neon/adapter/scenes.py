"""Atlas scene assembly using the shared storyboard service."""
from src.core.agente.designs import rough
scene_context = rough.scene_context
progress = rough.progress

def assemble(root, record: dict, plan: dict) -> dict:
    return rough.assemble(root, record, plan, family="atlas")

async def deliver_scene(producer, record: dict, scene: dict) -> dict:
    return await rough.deliver_scene(producer, record, scene, family="atlas")
