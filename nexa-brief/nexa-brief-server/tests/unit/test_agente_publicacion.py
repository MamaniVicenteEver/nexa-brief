"""Paquete de publicación v2 del modo asistente: contexto para la IA, componentes del Showcase y validación
con las reglas de la app. Usa un episodio sintético en una carpeta temporal."""
from __future__ import annotations

import copy
import json
from pathlib import Path

from PIL import Image

from src.config.settings import settings
from src.core.agente import flow, publicacion
from src.core.agente.designs import noticiero
from src.core.agente.flow import StageError

DESIGN = noticiero.DESIGN
CATEGORIA = "node_politics"
INICIOS = {"s01": 0.5, "s02": 30.5, "s03": 60.5, "s04": 90.5, "s05": 120.5}
SEGMENTOS = [
    ("s01", "Hoy abrimos con la cumbre de Shenzhen y la reunion anunciada por la Casa Blanca."),
    ("s02", "Moscu confirmo que el ejercito derribo drones ucranianos sobre su territorio durante la noche."),
    ("s03", "En Bolivia el precio regulado del diesel subio y los transportistas piden revisar el plan."),
    ("s04", "La CEPAL publico nuevos datos sobre migracion en America Latina y el Caribe."),
    ("s05", "Cerramos con la reunion entre Argentina y Polonia y lo que sigue en la agenda diplomatica."),
]


def _episodio(tmp_path: Path) -> Path:
    root = tmp_path / "video"
    (root / "assets" / "media").mkdir(parents=True)
    for name in ("trump", "xi"):
        Image.new("RGB", (640, 480), (90, 110, 130)).save(root / "assets" / "media" / f"{name}.jpg", "JPEG")
    (root / "assets" / "script.json").write_text(json.dumps({"segments": [
        {"id": sid, "text": text} for sid, text in SEGMENTOS]}), encoding="utf-8")
    lyrics = []
    for i, (_sid, text) in enumerate(SEGMENTOS):
        base = 30.0 * i + 0.5
        lyrics.append({"words": [{"word": w, "start": base + j * 0.5, "end": base + j * 0.5 + 0.4}
                                 for j, w in enumerate(text.split())]})
    (root / "assets" / "lyrics.json").write_text(json.dumps({"segments": lyrics}), encoding="utf-8")
    (root / "manifest.json").write_text(json.dumps({"duration_seconds": 150.0, "status": "en publicacion"}))
    (root / "research.json").write_text(json.dumps({"sources": [
        {"titulo": "Reuters, mundo", "url": "https://www.reuters.com/world/", "fecha": "2026-11-24"},
        {"titulo": "EFE", "url": "https://efe.com/", "fecha": "2026-11-25"},
    ]}), encoding="utf-8")
    (root / "licencias.json").write_text(json.dumps({"medios": [
        {"id": "trump", "archivo": "assets/media/trump.jpg", "muestra": "Retrato", "licencia": "dominio publico",
         "credito": "Autor A", "url": "https://commons.wikimedia.org/wiki/File:A.jpg"},
        {"id": "xi", "archivo": "assets/media/xi.jpg", "muestra": "Retrato", "licencia": "CC BY 4.0",
         "credito": "Autor B", "url": "https://commons.wikimedia.org/wiki/File:B.jpg"},
    ]}), encoding="utf-8")
    (root / "assets" / "media" / "CREDITS.md").write_text(
        "trump.jpg — Retrato — Autor A — dominio publico — https://commons.wikimedia.org/wiki/File:A.jpg\n"
        "xi.jpg — Retrato — Autor B — CC BY 4.0 — https://commons.wikimedia.org/wiki/File:B.jpg\n", encoding="utf-8")
    return root


def _entrega() -> dict:
    return {
        "titulos": {
            "youtube": [
                {"opcion": "A", "texto": "Cumbre en China: tres potencias en vilo", "estrategia": 13, "emocion": "Tension"},
                {"opcion": "B", "texto": "Europa pide silla en la paz de Ucrania", "estrategia": 14, "emocion": "Inquietud"},
                {"opcion": "C", "texto": "Aranceles y drones: el mundo esta semana", "estrategia": 6, "emocion": "Relevancia"},
            ],
            "elegido": "A",
            "facebook": {"titulo": "Cumbre en China con tres potencias",
                         "primera_linea": "La reunion anunciada por la Casa Blanca y lo que sigue en la agenda."},
            "tiktok": {"texto": "Resumen de la semana: China, Ucrania, Bolivia y mas. Que noticia te preocupa mas?"},
        },
        "miniatura": {
            "elegida": "B",
            "texto": {"lineas": ["TRES POTENCIAS", "EN LA MESA"], "resaltado": "POTENCIAS", "pareja": "B"},
            "texto_imagen": {"texto": "CITA EN SHENZHEN", "imagen": "trump", "lado": "right",
                             "composicion": "Retrato a la derecha; texto en la zona oscura a la izquierda.",
                             "pareja": "A",
                             "revision": [{"imagen": "trump", "veredicto": "elegida",
                                           "razon": "Retrato reconocible del protagonista de la cita."}]},
            "tabloide": None,
        },
        "descripcion": {
            "gancho": "La Casa Blanca anuncio una cita en Shenzhen, Moscu reporta drones derribados y el diesel sube en Bolivia.",
            "contexto": "Cada noticia se apoya en fuentes con fecha que aparecen abajo. Los datos provisionales se marcan asi.",
            "reflexion": "Los anuncios diplomaticos necesitan contexto para entender que se sabe de cada noticia.",
            "pregunta": "Que noticia de esta semana te preocupa mas y por que?",
            "capitulos": [
                {"segmento": "s01", "titulo": "China: cumbre anunciada"},
                {"segmento": "s02", "titulo": "Ucrania: drones y ataques"},
                {"segmento": "s03", "titulo": "Bolivia: precio del diesel"},
                {"segmento": "s04", "titulo": "Migracion en la region"},
                {"segmento": "s05", "titulo": "Argentina y Polonia"},
            ],
        },
        "etiquetas": {
            "youtube": ["resumen geopolitico", "noticias internacionales", "geopolitica semanal", "China Ucrania",
                        "Bolivia diesel", "Cumbre Shenzhen", "Ucrania drones", "CEPAL migracion",
                        "Argentina Polonia", "noticias de hoy"],
            "hashtags_youtube": ["#NodePolitics", "#NodeAtlas", "#Geopolitica"],
            "tiktok": ["#historia", "#NodePolitics", "#NodeAtlas", "#noticias"],
            "facebook": ["#Historia", "#NodePolitics"],
        },
        "comentario_fijado": ("Dato extra: la CEPAL reporto nuevos datos de migracion en la region. "
                              "Que tema te gustaria que investigaramos despues? Que papel deberia tener Europa en las negociaciones?"),
    }


def _datos(root: Path, entrega: dict) -> dict:
    research = json.loads((root / "research.json").read_text())["sources"]
    licencias = json.loads((root / "licencias.json").read_text())["medios"]
    return publicacion.paquete_datos(publicacion.PublicacionIn.model_validate(entrega), categoria=CATEGORIA,
                                     inicios=INICIOS, research=research, licencias=licencias)


def test_showcase_documents_the_three_miniature_components():
    from src.core.agent.registry import definition_file
    path = definition_file(settings.templates_dir, DESIGN, catalog=True)
    entries = {e["name"]: e for e in json.loads(path.read_text())["entries"]}
    for option, name in publicacion.COMPONENTES.items():
        assert name in entries, name
        assert entries[name]["data"]["native_name"] == "common.tabloid"
        assert entries[name]["data"]["opcion"] == option
        assert entries[name]["params"]["text"]["required"] is True
    assert [c["opcion"] for c in publicacion.componentes(DESIGN)] == ["A", "B", "C"]


def test_context_has_the_rules_the_server_enforces_and_no_internal_paths(tmp_path):
    root = _episodio(tmp_path)
    ctx = publicacion.contexto(root, design_id=DESIGN, categoria=CATEGORIA,
                               ejemplo={"titulos": {}}, segmentos=[{"segmento": "s01", "inicio_s": 0.5, "texto": "x"}])
    assert ctx["reglas"]["titulos"]["estrategia"] == "title_alarmista_v1"
    assert len(ctx["reglas"]["titulos"]["ganchos"]) == 14
    assert [m["opcion"] for m in ctx["miniaturas"]] == ["A", "B", "C"]
    assert [m["id"] for m in ctx["medios"]] == ["trump", "xi"]
    dump = json.dumps(ctx, ensure_ascii=False)
    assert "/home/" not in dump and ".py" not in dump and "src/" not in dump
    for marca in ("assets/", "work/", "explainer-kit", "kit.py", "_tools/", "_pizarra", "nodeaction"):
        assert marca not in dump, marca


def test_a_well_formed_publication_passes_the_app_rules(tmp_path):
    root = _episodio(tmp_path)
    data = _datos(root, _entrega())
    package, avisos = publicacion.validar(root, data, categoria=CATEGORIA, duration=150.0)
    assert package.description.chapters[0].at == "0:00"
    assert [c.at for c in package.description.chapters] == ["0:00", "0:30", "1:00", "1:30", "2:00"]
    assert package.preserve_opening is True and package.category == CATEGORIA


def test_a_wrong_strategy_is_reported_with_its_field(tmp_path):
    root = _episodio(tmp_path)
    entrega = _entrega()
    entrega["titulos"]["youtube"][0]["estrategia"] = 99
    try:
        publicacion.validar(root, _datos(root, entrega), categoria=CATEGORIA, duration=150.0)
    except StageError as exc:
        assert any(f["campo"].startswith("titulos.youtube") for f in exc.fields), exc.fields
    else:
        raise AssertionError("debió rechazar la estrategia 99")


def test_an_unknown_chapter_segment_is_rejected_before_validation(tmp_path):
    root = _episodio(tmp_path)
    entrega = _entrega()
    entrega["descripcion"]["capitulos"][0]["segmento"] = "s99"
    try:
        _datos(root, entrega)
    except StageError as exc:
        assert exc.fields[0]["campo"] == "descripcion.capitulos"
    else:
        raise AssertionError("debió rechazar el segmento inexistente")


def test_publication_stage_reports_needs_input_then_processing():
    rec = {"agente_stage": "publicacion", "agente_wait": "input", "agente_audio": "ready"}
    status = flow.public_status(rec)
    assert status["estado"] == "needs_input" and status["siguiente"] == "entregar_publicacion"
    rec["agente_post"], rec["agente_post_kind"] = "running", "publicacion"
    status = flow.public_status(rec)
    assert status["estado"] == "processing" and status["etapa"] == "miniaturas"
    assert status["siguiente"] == "consultar_trabajo"
    rec.update(agente_stage="listo", agente_wait="done", agente_post="done")
    assert flow.public_status(rec)["siguiente"] == "resultado"


def test_only_the_noticiero_publishes_by_stage():
    assert flow.publishes_by_stage({"design": DESIGN}) is True
    assert flow.publishes_by_stage({"design": "cara-a-cara"}) is False


def test_segment_ids_accept_the_mcp_format_and_the_script_names(tmp_path):
    root = _episodio(tmp_path)
    script = root / "assets" / "script.json"
    data = json.loads(script.read_text(encoding="utf-8"))
    for seg, nombre in zip(data["segments"], ["apertura", "diesel", "transporte", "fronteras", "comercio"]):
        seg["id"] = nombre
    script.write_text(json.dumps(data), encoding="utf-8")
    inicios = noticiero._inicios_por_segmento(root)
    assert inicios["s01"] == inicios["apertura"]
    assert inicios["s02"] == inicios["diesel"] and inicios["s05"] == inicios["comercio"]


def test_publication_category_follows_the_video_not_the_contract(tmp_path, monkeypatch):
    root = _episodio(tmp_path)

    class Video:
        category_path = "node_atlas/resumen"

    monkeypatch.setattr("src.core.explainer.catalog.load_video", lambda path: Video())
    assert noticiero._categoria_del_video(root) == "node_atlas"


def test_opening_chapter_includes_audio_lead_without_moving_later_chapters():
    payload = publicacion.PublicationInput.model_validate(_entrega())
    starts = {"opening": 1.62, "s01": 1.62, "s02": 30.9, "s03": 60.4, "s04": 90.0, "s05": 120.0}
    package = publicacion.build_package_data(payload, category=CATEGORIA, segment_starts=starts, research=[], licenses=[])
    assert [chapter["at"] for chapter in package["description"]["chapters"]] == [
        "0:00", "0:30", "1:00", "1:30", "2:00",
    ]
