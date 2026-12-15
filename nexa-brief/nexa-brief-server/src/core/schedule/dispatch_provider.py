"""Keep instances with different render destinations from sharing one dispatcher."""
from src.config.profile_layout import layout_for_settings
from src.config.settings import settings


def can_dispatch_schedule() -> bool:
    policy = layout_for_settings(settings).config_dir / "schedule-render-provider"
    try:
        provider = policy.read_text(encoding="utf-8").strip()
    except FileNotFoundError:
        return True
    return provider in {"local", "vps"} and provider == settings.effective_recording_target()
