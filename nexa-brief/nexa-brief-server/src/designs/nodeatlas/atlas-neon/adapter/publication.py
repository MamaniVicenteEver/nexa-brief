"""Frozen publication rules and shared Atlas opening preparation."""
from pathlib import Path
from src.core.agente import publication
from src.core.agente.flow import StageError, root_of
from src.core.agente.designs import rough, noticiero
from src.core.explainer import narrative
from .config import DESIGN, design_flow

prepare_publication = rough.prepare_publication

def publication_rules(rec, root):
    from src.core.explainer.catalog import get_video
    from src.core.explainer.publishing.strategies import resolve_publication_rules
    video = get_video(rec["video_id"])
    if video is None or Path(video.path).resolve() != root.resolve():
        raise StageError([{"campo":"publicacion","problema":"could not retrieve the video rules"}])
    return resolve_publication_rules(root, video.category_path, video.design,
        overrides=design_flow().publication_strategies, freeze=True)

def brief_publication(rec, root):
    if root is None:
        raise StageError([{"campo":"job","problema":"the video is missing"}], "ERR_WRONG_STAGE")
    starts = noticiero._segment_start_times(root)
    rows = rough._load(root, "assets/script.json", {}).get("segments", [])
    segments = [{"segmento":f"s{i:02d}","inicio_s":round(starts.get(f"s{i:02d}",0),1),"texto":row.get("text","")[:140]} for i,row in enumerate(rows,1)]
    context = publication.publication_context(root, design_id=rec.get("design",DESIGN),
        category=rec["category_path"].split("/")[0], example_payload=rough._publication_example(),
        segments=segments, strategies=publication_rules(rec,root))
    question = next((row.get("on_screen_question") for row in rows if row.get("on_screen_question")), None)
    story = narrative.get_service().get(rec["narrative_id"]) if rec.get("narrative_id") else None
    context["pregunta_final"] = question
    context["comentario_repite_pregunta"] = bool(story and story.checks.pinned_repeats_question and question)
    return {"etapa":"publicacion","instrucciones":"Prepare titles, thumbnails, description, tags and a pinned comment according to the rules. The server adds credits and chapter times. The example shows only the structure: adjust counts, strategies and tags to the current rules. If pinned_comment_repeats_question (comentario_repite_pregunta in v1) is set, the first question in the pinned comment must exactly match final_question (pregunta_final in v1). If choosing a cover with an image, use an image already present and reviewed in the scenes; the chosen cover will also be the opening.","limites":context}

async def deliver_publication(producer, rec, body):
    root = root_of(producer, rec)
    manifest = rough._load(root, "manifest.json", {})
    return await publication.deliver(producer, rec, root, body, category=rec["category_path"].split("/")[0],
        design_id=rec.get("design",DESIGN), segment_starts=noticiero._segment_start_times(root),
        duration=float(manifest.get("duration_seconds") or 0) or None,
        research=rough._load(root,"research.json",{}).get("sources",[]),
        licenses=rough._load(root,"licencias.json",{}).get("medios",[]), strategies=publication_rules(rec,root))
