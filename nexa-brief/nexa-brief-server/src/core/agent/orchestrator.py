"""Load a packaged flow while preserving the running backend's stage IDs."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, model_validator

from src.core.agent.registry import DesignPackage

_INPUTS = {
    "direction": "direccion",
    "research": "investigacion", "script": "guion", "media": "medios",
    "scenes": "escenas", "publication": "publicacion",
}
_STAGE_TYPES = set(_INPUTS) | {"voice", "transcription", "review"}


class Step(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    depends_on: list[str] = Field(default_factory=list)
    prompt: str | None = None


class DesignFlow(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version: int = Field(ge=1)
    scene_schema: str
    review_formats: list[str]
    short_test_minutes: int | None = Field(default=None, gt=0)
    standard_minutes: tuple[int, int] | None = None
    fixed_duration_seconds: tuple[int, int] | None = None
    research_limits: dict[str, int]
    media_limits: dict[str, int]
    publication_strategies: dict[str, str] = Field(default_factory=dict)
    stages: list[Step]

    @model_validator(mode="after")
    def check_stages(self):
        known = set()
        ids = [step.id for step in self.stages]
        if "direction" in ids:
            if ids[:2] != ["direction", "research"] or "direction" not in self.stages[1].depends_on:
                raise ValueError("Direction must precede and feed research")
        elif ids[:1] != ["research"]:
            raise ValueError("The first stage must be research")
        for step in self.stages:
            if step.id not in _STAGE_TYPES or step.id in known:
                raise ValueError(f"Invalid or duplicated stage: {step.id}")
            if not set(step.depends_on).issubset(known):
                raise ValueError(f"Invalid stage dependencies: {step.id}")
            known.add(step.id)
        if not set(self.review_formats) or set(self.review_formats) - {"16x9", "9x16"}:
            raise ValueError("Invalid review formats")
        if self.fixed_duration_seconds is not None:
            if self.short_test_minutes is not None or self.standard_minutes is not None:
                raise ValueError("Fixed and selectable durations cannot be combined")
            if not 0 < self.fixed_duration_seconds[0] <= self.fixed_duration_seconds[1]:
                raise ValueError("Invalid fixed duration")
        elif self.short_test_minutes is None or self.standard_minutes is None:
            raise ValueError("A selectable duration range is required")
        elif not 0 < self.standard_minutes[0] <= self.standard_minutes[1]:
            raise ValueError("Invalid standard duration")
        return self

    def input_steps(self) -> list[Step]:
        return [step for step in self.stages if step.id in _INPUTS]

    def step(self, backend_stage: str) -> Step:
        for step in self.input_steps():
            if _INPUTS[step.id] == backend_stage:
                return step
        raise ValueError("No instructions for this stage")

    def next_input(self, backend_stage: str) -> str:
        steps = self.input_steps()
        index = steps.index(self.step(backend_stage)) + 1
        return _INPUTS[steps[index].id] if index < len(steps) else "listo"


def load_flow(package: DesignPackage) -> DesignFlow:
    path = package.flow_dir / "flow.json"
    if path.is_symlink():
        raise ValueError("Flow files may not be symbolic links")
    flow = DesignFlow.model_validate_json(path.read_text(encoding="utf-8"))
    schema = package.manifest.get("agent_scene_schema") or package.manifest.get("native_scene_schema")
    if flow.scene_schema != schema:
        raise ValueError("Flow and design use different scene schemas")
    return flow
