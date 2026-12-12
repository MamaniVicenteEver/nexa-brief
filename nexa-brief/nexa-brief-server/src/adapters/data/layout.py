"""Catálogo de nombres lógicos → dónde vive cada cosa en el backend JSON.

Es el ÚNICO lugar que conoce la estructura de `data/`. Un backend de base de
datos mapearía estos mismos nombres lógicos a tablas/buckets (ej. "jobs" →
tabla `jobs`); los repositorios nunca cambian.

Para agregar una colección nueva: una línea acá + usar `collection("nombre")`.
"""

from __future__ import annotations

# name → (archivo relativo a data/, campo clave o None si no tiene PK)
COLLECTIONS: dict[str, tuple[str, str | None]] = {
    "jobs": ("jobs/jobs.json", "job_id"),
    "execution_logs": ("logs/index.json", "log_id"),
    "content_videos": ("content/videos.json", "video_id"),
    "content_resources": ("content/resources.json", "asset_id"),
    "showcase_designs": ("showcase/designs-collection.json", "id"),
    "sandbox_showcase": ("showcase/sandbox-projects.json", "id"),
    "history_events": ("jobs/history_events.json", "event_id"),
    "notifications": ("notifications/notifications.json", "notification_id"),
    "schedule_slots": ("schedule/slots.json", "slot_id"),
    "schedule_workflows": ("schedule/workflows.json", "workflow_id"),
    "editorial_requests": ("editorial/requests.json", "id"),
    "edition_batches": ("editorial/edition-batches.json", "id"),
    "schedule_episodes": ("schedule/episodes.json", "workflow_id"),
    "schedule_recording_batches": ("schedule/recording_batches.json", "batch_id"),
    "schedule_series": ("schedule/series.json", "series_id"),
    "queue_entries": ("schedule/queue.json", "entry_id"),
    "image_assets": ("library/images.json", "asset_id"),
    "music_assets": ("library/music.json", "asset_id"),
    "sound_assets": ("library/sounds.json", "asset_id"),
    "video_assets": ("library/videos.json", "asset_id"),
    "template_configs": ("library/template_configs.json", "job_id"),
    # Creación interactiva (ver docs/investigaciones/estudio-creacion-interactiva-2026-09.md)
    "drafts": ("studio/drafts.json", "draft_id"),
    "promo_chat_sessions": ("promos/chat-sessions.json", "session_id"),
    "media_plans": ("studio/media_plans.json", "plan_id"),
    # Explainer (NodeTech/History/Politics/Economy): producciones con agente local
    "explainer_runtime": ("explainer/runtime.json", "id"),
    "explainer_batches": ("explainer/batches.json", "batch_id"),
    "explainer_productions": ("explainer/productions.json", "production_id"),
    "video_localizations": ("explainer/localizations.json", "localization_id"),
    "video_localization_revisions": ("explainer/localization-revisions.json", "revision_id"),
    # Fábrica: ejecuciones del agente líder para prototipos del sandbox
    "prototype_runs": ("prototypes/runs.json", "run_id"),
    "editorial_preparations": ("explainer/editorial-preparations.json", "run_id"),
    "sandbox_preparations": ("prototypes/preparations.json", "run_id"),
    # Plan de contenido semanal (planificador con IA en Programación)
    "content_plan": ("schedule/content_plan.json", "item_id"),
    # canales/ ya tiene datos reales (cuentas conectadas): se conserva su ruta.
    "channels": ("canales/channels.json", None),
    "channel_categories": ("canales/categories.json", "category_id"),
    "channel_publications": ("canales/publications.json", None),
    "published_videos": ("canales/published_videos.json", None),
    # Archivo de publicaciones de imagen: esta lista es una proyección derivada.
    "publication_index": ("publicaciones/index.json", "publication_id"),
    # Investigaciones de los videos (pestaña Investigaciones de Recursos); ver core/library/research_library.py
    "research_assets": ("library/research.json", "research_id"),
}

# name → carpeta relativa a data/ (un .json por clave)
DOCUMENTS: dict[str, str] = {
    "language_destinations": "channels/language-destinations",
    "video_series": "schedule/video-series",
    "content_video_details": "content/video_details",
    "prepared_video_deletions": "content/prepared_video_deletions",
    "media_aliases": "content/media_aliases",
    "legacy_path_aliases": "content/legacy_path_aliases",
    "content_catalog_snapshots": "catalog/snapshots",
    "image_vision": "library/cache/image_vision",
    "video_vision": "library/cache/video_vision",
    "lyrics": "library/cache/lyrics",
    "template_config_files": "library/template_config_files",
    "progress": "progress",
    "draft_jobs": "studio/draft_jobs",          # Job serializado de cada draft (para retomarlo)
    "template_originals": "studio/template_originals",  # medios del «Video original» de cada plantilla
    "stock_search_cache": "library/cache/stock_search",
}

# name → carpeta relativa a data/ (archivos binarios, organizados por categoría)
FILES: dict[str, str] = {
    "images": "library/files/images",
    "music": "library/files/music",
    "sounds": "library/files/sounds",
    "videos": "library/files/videos",
    # Medios inmutables de publicaciones aprobadas.
    "publication_media": "publicaciones",
}

# Raíz del archivo de publicaciones. Los adapters de publicaciones son los
# únicos que resuelven rutas por debajo de este namespace.
PUBLICATIONS_ROOT = "publicaciones"
