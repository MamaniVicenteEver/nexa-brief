"""Contrato de etapas de un diseño de publicaciones de imagen."""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path


@dataclass(frozen=True)
class ImageStage:
    id: str
    prompt: str
    depends_on: tuple[str, ...]


@dataclass(frozen=True)
class ImageFlow:
    version: int
    stages: tuple[ImageStage, ...]

    def stage(self, stage_id: str) -> ImageStage:
        for stage in self.stages:
            if stage.id == stage_id:
                return stage
        raise ValueError(f"Etapa de imagen desconocida: {stage_id}")

    def next_stage(self, completed: set[str]) -> ImageStage | None:
        known = {stage.id for stage in self.stages}
        if completed - known:
            raise ValueError("Hay etapas completadas desconocidas")
        for stage in self.stages:
            if stage.id in completed and not set(stage.depends_on).issubset(completed):
                raise ValueError("Una etapa completada tiene dependencias pendientes")
        for stage in self.stages:
            if stage.id not in completed and set(stage.depends_on).issubset(completed):
                return stage
        return None


def load_image_flow(package_dir: Path) -> ImageFlow:
    """Carga un flujo y comprueba orden, dependencias y rutas de prompts."""
    package_dir = Path(package_dir)
    flow_file = package_dir / "agent-flow" / "flow.json"
    data = json.loads(flow_file.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or set(data) != {"version", "stages"}:
        raise ValueError("El flujo debe contener version y stages")
    if type(data["version"]) is not int or data["version"] < 1:
        raise ValueError("Versión de flujo inválida")
    if not isinstance(data["stages"], list) or not data["stages"]:
        raise ValueError("El flujo requiere etapas")

    stages = []
    seen: set[str] = set()
    for row in data["stages"]:
        if not isinstance(row, dict) or set(row) != {"id", "prompt", "depends_on"}:
            raise ValueError("Contrato de etapa inválido")
        stage_id, prompt, dependencies = row["id"], row["prompt"], row["depends_on"]
        if not isinstance(stage_id, str) or not stage_id.isidentifier() or stage_id in seen:
            raise ValueError("ID de etapa inválido o duplicado")
        if not isinstance(prompt, str) or Path(prompt).name != prompt or not prompt.endswith(".md"):
            raise ValueError("Nombre de prompt inválido")
        if not isinstance(dependencies, list) or any(not isinstance(dep, str) for dep in dependencies):
            raise ValueError("Dependencias inválidas")
        if len(set(dependencies)) != len(dependencies) or not set(dependencies).issubset(seen):
            raise ValueError("Dependencias desconocidas, duplicadas o fuera de orden")
        stages.append(ImageStage(stage_id, prompt, tuple(dependencies)))
        seen.add(stage_id)
    return ImageFlow(data["version"], tuple(stages))


def load_stage_prompt(package_dir: Path, stage: ImageStage) -> str:
    """Lee las instrucciones de una etapa dentro del paquete de diseño."""
    directory = Path(package_dir) / "agent-flow" / "prompts"
    path = directory / stage.prompt
    if (directory.is_symlink() or path.is_symlink() or
            Path(stage.prompt).name != stage.prompt or not stage.prompt.endswith(".md")):
        raise ValueError("Ruta de prompt inválida")
    text = path.read_text(encoding="utf-8").strip()
    if not text:
        raise ValueError("El prompt de la etapa está vacío")
    return text
