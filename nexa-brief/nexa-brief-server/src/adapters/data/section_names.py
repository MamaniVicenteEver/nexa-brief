"""Pure namespace-to-section mappings shared by runtime and offline import."""

COLLECTION_SECTIONS = {
    "content_videos": "videos", "explainer_runtime": "videos",
    "explainer_batches": "videos", "explainer_productions": "videos",
    "drafts": "videos", "media_plans": "videos",
    "video_localizations": "videos", "video_localization_revisions": "videos",
    "content_resources": "resources", "image_assets": "resources",
    "music_assets": "resources", "sound_assets": "resources", "video_assets": "resources",
    "template_configs": "resources", "research_assets": "resources", "showcase_designs": "designs",
    "sandbox_showcase": "designs",
    "editorial_requests": "jobs", "edition_batches": "jobs",
    "jobs": "jobs", "history_events": "jobs", "prototype_runs": "jobs", "sandbox_preparations": "jobs", "promo_chat_sessions": "jobs", "editorial_preparations": "jobs",
    "execution_logs": "logs", "publication_index": "publicaciones",
    "channel_publications": "publicaciones", "published_videos": "publicaciones",
    "notifications": "notifications", "schedule_slots": "schedule", "queue_entries": "schedule",
    "schedule_workflows": "schedule", "schedule_episodes": "schedule",
    "schedule_recording_batches": "schedule", "schedule_series": "schedule",
    "content_plan": "schedule", "channels": "channels", "channel_categories": "channels",
}
DOCUMENT_SECTIONS = {
    "prepared_video_deletions": "videos",
    "language_destinations": "channels",
    "video_series": "schedule",
    "media_aliases": "resources",
    "legacy_path_aliases": "resources",
    "content_video_details": "videos", "content_catalog_snapshots": "designs",
    "image_vision": "resources", "video_vision": "resources", "lyrics": "resources",
    "template_config_files": "resources", "stock_search_cache": "resources",
    "progress": "jobs", "draft_jobs": "videos", "template_originals": "videos",
}

