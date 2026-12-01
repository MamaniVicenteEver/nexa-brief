"""Read repository-owned stage instructions without serving file paths."""

from pathlib import Path

from src.core.agent.orchestrator import Step
from src.core.agent.registry import DesignPackage


def prompt_file(package: DesignPackage, name: str | None) -> Path:
    if not name or Path(name).name != name or not name.endswith(".md"):
        raise ValueError("A prompt must be a Markdown file name")
    directory = package.flow_dir / "prompts"
    path = directory / name
    if directory.is_symlink() or path.is_symlink():
        raise ValueError("Prompt paths may not use symbolic links")
    return path


def load_prompt(package: DesignPackage, step: Step, *, publication_default: Path | None = None) -> str:
    path = prompt_file(package, step.prompt or f"{step.id}.md")
    if not path.is_file() and not step.prompt and step.id == "publication" and publication_default:
        path = publication_default
    prompt = path.read_text(encoding="utf-8").strip()
    if not prompt:
        raise ValueError("Stage prompt is empty")
    return prompt
