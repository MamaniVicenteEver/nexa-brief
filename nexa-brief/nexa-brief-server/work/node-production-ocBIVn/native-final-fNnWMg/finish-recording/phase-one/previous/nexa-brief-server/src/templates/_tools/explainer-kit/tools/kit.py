#!/usr/bin/env python3
"""kit.py · la ÚNICA puerta de entrada a las herramientas del explainer-kit.

Cualquier agente (Claude, Codex, DeepSeek…) sigue estos pasos en orden. En el pipeline,
el host ejecuta voice y transcribe entre las dos corridas del agente; los ejemplos
de estos comandos son para uso manual fuera del pipeline.
Correr siempre desde nexa-brief-server/ con el Python del proyecto:

  K=src/templates/_tools/explainer-kit/tools/kit.py
  .venv/bin/python $K new <diseño> <video-id> --title "Título" [--minutes 10]  # 1. carpeta del video (duración objetivo: lengths.json)
  .venv/bin/python $K status <video-id>                             #    qué falta (en cualquier momento)
  .venv/bin/python $K components <video-id>                         # 3c. control de los componentes propios (assets/components/)
  .venv/bin/python $K library                                       # biblioteca de componentes propios entre videos
  .venv/bin/python $K voice <video-id> --background                 # 4. narración (Gemini, rotando claves/modelos) + control
  .venv/bin/python $K voice <video-id> --wait [--timeout 20]     #    consultar hasta terminar
  .venv/bin/python $K transcribe <video-id> --background            # 5. iniciar Whisper desacoplado
  .venv/bin/python $K transcribe <video-id> --wait [--timeout 20]  #    consultar hasta terminar (+ cierre)
  .venv/bin/python $K outro <video-id>                              #    vuelve a pegar el cierre con voz del canal (outro/)
  .venv/bin/python $K check <video-id>                              # 7. valida el storyboard contra la transcripción
  .venv/bin/python $K sheet <video-id> [--orient 9x16|16x9|both]    # 8. hoja de capturas (1 por plano) para revisar
  .venv/bin/python $K manifest <video-id>                           # 9. manifest.json con todo lo que se sabe del video
  .venv/bin/python $K render <video-id> [--formats 9x16,16x9]       # 10. mp4 cuadro a cuadro (opcional)
  .venv/bin/python $K preview <video-id>                            #    tiempos sintéticos para previsualizar SIN voz
  .venv/bin/python $K new <diseño> <id> --folder sandbox/nodehistory  #    video de PRUEBA (casa de pruebas, no sale en la app)
  .venv/bin/python $K promote <video-id>                            #    pasa un video de prueba listo a producción
  .venv/bin/python $K poster <video-id>                             #    portada render/poster.jpg (la tarjeta de la app)
  .venv/bin/python $K catalog                                        #    regenera CATALOG.md (después de crear componentes)
  .venv/bin/python $K delegate <video-id> <rol> --prompt-file work/x.md [--out …] [--context PLAN.md]
                                                                    #    borradores DeepSeek/Codex (roles: src/skills/models/roles.json)
  .venv/bin/python $K usage <video-id>                              #    usage.json: modelos, tokens e iteraciones del video

Los comandos voice, transcribe, sheet, render, components y delegate aceptan --background
y --wait [--timeout 20] para tareas largas; salida 2 significa que siguen en curso.

Cada comando con <video-id> queda anotado en <video>/work/usage.jsonl (tools/usage.py): así se
cuentan las vueltas (check, components, sheet…) y los tokens de la voz y lo delegado.

Los pasos 2 (investigación + PLAN.md), 3 (guion), 3b (medios) y 6 (storyboard) los hace el agente
siguiendo AGENTS.md y guides/; este script no "piensa", solo ejecuta y verifica.
"""
import argparse, datetime, hashlib, json, os, pathlib, re, shutil, subprocess, sys, uuid

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from places import KIT, SERVER, TEMPLATES, find_video, folder_for_design  # noqa: E402
sys.path.insert(0, str(SERVER))
from src.core.explainer.promote import PromoteError, promote  # noqa: E402
from lengths import of_script  # noqa: E402
from scene_count import storyboard_moments  # noqa: E402
import outro as outro_tool  # noqa: E402
import usage  # noqa: E402
import registro  # noqa: E402
import transcribe_job  # noqa: E402
import job  # noqa: E402
import kit_job  # noqa: E402
import component_library  # noqa: E402
from src.config.content_paths import content_key, production_root, sandbox_root  # noqa: E402
from src.config.profile_layout import layout_for_settings  # noqa: E402
from src.config.settings import settings  # noqa: E402
from src.core.explainer.render_paths import full_render_files, latest_render  # noqa: E402
from src.core.explainer.native_playback import RECORDING_FORMATS  # noqa: E402
from src.core.explainer.production_templates import managed_recording_category, shared_demo  # noqa: E402
PY = sys.executable
TOOLS = KIT / "tools"

def vdir(vid):
    d = find_video(vid)
    if d is not None:
        return d
    from places import folders
    existentes = [r / vid for r in [production_root() / f for f in folders()] + [sandbox_root() / f for f in folders()] if (r / vid).is_dir()]
    if existentes:
        sys.exit(f"el video {vid} existe en {existentes[0]} pero no está registrado en el perfil. Registralo con: kit.py register {vid}")
    sys.exit(f"no existe el video {vid} en el perfil (categorías: {', '.join(folders())}). No lo muevas ni lo copies: revisá el id.")
def jload(p, default=None):
    try: return json.loads(pathlib.Path(p).read_text())
    except Exception: return default
def jsave(p, data): pathlib.Path(p).write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
def run(cmd, **kw):
    print("$", " ".join(str(c) for c in cmd)[:300], flush=True)
    if os.environ.get("NEXA_KIT_JOB_FD"):
        kw.setdefault("pass_fds", (int(os.environ["NEXA_KIT_JOB_FD"]),))
    return subprocess.run([str(c) for c in cmd], **kw)
def design_of(d): return (jload(d / "assets" / "config.json", {}) or {}).get("design") or (jload(d / "manifest.json", {}) or {}).get("design", "binary")

def rendered_files(d):
    return full_render_files(d)

def render_reference(d, orientation):
    if layout_for_settings(settings).schema_version < 2:
        return f"render/{d.name}-{orientation}.mp4"
    rendered = latest_render(d, orientation)
    return content_key(rendered) if rendered else None

# ---------------------------------------------------------------- new
def cmd_new(a):
    D = jload(KIT / "designs" / a.design / "design.json")
    if not D: sys.exit(f"diseño desconocido: {a.design} (ver designs/index.json)")
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{2,60}", a.id): sys.exit("video-id: minúsculas, números y guiones (p. ej. muro-de-berlin)")
    # carpeta de la categoría: --folder (la elige el backend) o la del diseño en niches.json
    folder = a.folder or folder_for_design(a.design)
    parts = pathlib.PurePosixPath(folder).parts
    if folder.startswith("/") or "\\" in folder or any(p.startswith(".") for p in folder.split("/")):
        sys.exit("carpeta inválida: usá una categoría o sandbox/<categoría>")
    root = sandbox_root().joinpath(*parts[1:]) if parts[0] == "sandbox" else production_root().joinpath(*parts)
    d = find_video(a.id) or root / a.id
    if d.exists() and not a.force: sys.exit(f"ya existe {d} (usar --force para regenerar SOLO las plantillas faltantes)")
    preview = "assets/thumbnails" if layout_for_settings(settings).schema_version >= 2 else "render"
    for sub in ["assets/media", "work/results/test", preview]: (d / sub).mkdir(parents=True, exist_ok=True)
    T = KIT / "templates"
    title = a.title or a.id.replace("-", " ").capitalize()
    def put(rel, text):
        p = d / rel
        if not p.exists() or rel == "index.html": p.write_text(text)
    kit_rel = "/_tools/explainer-kit" if layout_for_settings(settings).schema_version >= 2 else os.path.relpath(KIT, d)
    put("index.html", (T / "index.html").read_text().replace("{{DESIGN}}", a.design).replace("{{TITLE}}", title).replace("{{KIT}}", kit_rel))
    put("PLAN.md", (T / "PLAN.md").read_text().replace("{{TITLE}}", title).replace("{{DESIGN}}", f"{a.design} ({D['name']})"))
    guide = (f"# Producción {a.id}\n\nDiseño: {a.design} ({D['name']}).\n"
             "Lee PLAN.md y assets/config.json; el guion está en assets/script.json y la composición en assets/storyboard.json.\n"
             "Mantén los recursos necesarios en assets/. Agrupa capturas, scripts y reportes temporales en work/results/test/.\n"
             "No disperses archivos de prueba por la raíz ni por assets/. No modifiques motores compartidos.\n"
             "Los comandos del kit se ejecutan mediante el CLI _tools/explainer-kit/tools/kit.py del repositorio.\n"
             "El servidor registra metadatos y logs: no abras data/ ni .system/ ni sesiones de cuentas.\n"
             "No publiques ni borres originales durante una revisión visual. Conserva el ID del video.\n")
    put("AGENTS.md", guide)
    put("CLAUDE.md", guide)
    put("assets/media/CREDITS.md", f"# Créditos de medios · {title}\n\narchivo — título — autor — licencia — URL de la fuente\n")
    if not (d / "assets/config.json").exists():
        config = {"id": a.id, "design": a.design, "title": title, "quality_policy_version": 5,
                  "audio": {"src": "assets/song.mp3"}, "lyricsUrl": "assets/lyrics.json", "storyboardUrl": "assets/storyboard.json", "seed": int(hashlib.sha1(a.id.encode()).hexdigest()[:6], 16) % 9999}
        if a.design == "imperio" and d.parent.name == "nodeatlas":
            config["outro"] = {"dur": 6, "fadeOut": False}
        jsave(d / "assets/config.json", {"activeId": a.id, "configs": [config]})
    if not (d / "assets/script.json").exists():
        script = {"id": a.id, "design": a.design, "title": title.upper(), "kicker": "", "language": "es-419",
                  "voice_direction": "", "segments": [{"id": "s01", "tone": "intriga", "intensity": 0.7, "text": "…"}]}
        if a.minutes:
            script["target_minutes"] = a.minutes
        jsave(d / "assets/script.json", script)
    if not (d / "assets/storyboard.json").exists():
        jsave(d / "assets/storyboard.json", {"version": 1, "family": D["family"], "title": title, "defaults": {"offset": -0.12},
              "beats": [{"t": 0, "use": f"{D['family']}.title", "params": {"text": title.upper()}, "until": "…"}]})
    if not (d / "publish.json").exists():
        jsave(d / "publish.json", {"youtube_title": "", "youtube_description": "", "youtube_tags": [], "tiktok_caption": "", "tiktok_hashtags": [], "thumbnail_text": ""})
    if not (d / "manifest.json").exists():
        jsave(d / "manifest.json", {"video_id": a.id, "design": a.design, "design_name": D["name"], "channel": D["channel"]["name"],
              "status": "nuevo", "created": datetime.date.today().isoformat(), "title": title})
    (d / preview / ".gitignore").write_text("*.mp4\n"); (d / "work" / ".gitignore").write_text("*\n!.gitignore\n")
    try:
        registro.registrar(a.id, d, details={"design": a.design, "title": title, "origen": "kit new"})
    except Exception as e:
        sys.exit(f"carpeta creada en {d}, pero no se pudo registrar en el perfil: {e}. No la muevas; corregí el registro con kit.py register {a.id}.")
    print(f"✓ {content_key(d)} listo. Siguiente: completar PLAN.md (AGENTS.md, paso 2).")

# ---------------------------------------------------------------- register
def cmd_register(a):
    """Registra en el perfil un video que ya existe en productions/ o sandbox/. No mueve nada."""
    from places import folders
    candidatas = []
    for root in [production_root() / f for f in folders()] + [sandbox_root() / f for f in folders()]:
        d = root / a.id
        if d.is_dir() and ((d / "manifest.json").exists() or (d / "index.html").exists()):
            candidatas.append(d)
    if len(candidatas) != 1:
        sys.exit(f"{a.id}: encontré {len(candidatas)} carpetas candidatas {[str(c) for c in candidatas]}; no registro nada")
    r = registro.registrar(a.id, candidatas[0])
    print(f"✓ {a.id}: {r['estado']} · {r['folder_key']}")

# ---------------------------------------------------------------- status
def cmd_status(a):
    d = vdir(a.id); A = d / "assets"
    sc = jload(A / "script.json", {}); sb = jload(A / "storyboard.json", {}); ly = jload(A / "lyrics.json", {})
    media = [p for p in (A / "media").glob("*") if p.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp", ".mp4")]
    plan = (d / "PLAN.md").read_text() if (d / "PLAN.md").exists() else ""
    T = of_script(sc, design_of(d))
    words = sum(len(s.get("text", "").split()) for s in sc.get("segments", []))
    local = (jload(A / "components" / "catalog.json", {}) or {}).get("comps", [])
    quality = jload(KIT / "catalog.json", {}).get("quality", {})
    quality.update(jload(KIT / "designs" / design_of(d) / "quality.json", {}) or {})
    quality_min = quality.get("custom_min", 0) if sc.get("target_minutes", 0) >= quality.get("custom_min_minutes", float("inf")) else 0
    component_min = max(T["domain_components"], quality_min)
    facts = 8 if T["legacy"] else max(8, int(T["minutes"] * 2))
    steps = [
        (f"2 PLAN.md completo (≥ {facts} hechos con fuente)", bool(plan) and "{{" not in plan and len(re.findall(r"^\|\s*\d+\s*\|.*https?://", plan, re.M)) >= facts),
        (f"3 guion (script.json): {words} palabras, objetivo {T['words'][0]}–{T['words'][1]}", len(sc.get("segments", [])) >= T["segments"][0] and "…" not in json.dumps(sc) and T["words"][0] <= words),
        (f"3b medios + CREDITS.md (≥ {T['photos'][0]} fotos)", len(media) >= T["photos"][0] and len((A / "media/CREDITS.md").read_text().splitlines()) > 3 if (A / "media/CREDITS.md").exists() else False),
        (f"3c componentes propios: {len(local)} registrados (mínimo {component_min}; check exige usarlos)" if quality_min else
         f"3c componentes propios: {len(local)} registrados (objetivo orientativo {component_min}; si no, justificar en PLAN §7a)",
         len(local) >= component_min or (not quality_min and bool(re.search(r"sin componentes propios:\s*(?!<motivo>)\w", plan, re.I)))),
        ("4 voz (song.mp3)", (A / "song.mp3").exists() and not (ly.get("metadata") or {}).get("fake")),
        ("5 transcripción (lyrics.json)", bool(ly.get("segments")) and not (ly.get("metadata") or {}).get("fake")),
        ("5b cierre con voz del canal (kit.py outro)", outro_tool.spec_for(d) is None or bool((ly.get("metadata") or {}).get("outro"))),
        (f"6 storyboard ({len(sb.get('beats', []))} beats; ≥ {max(15, T['beats'][0])} momentos narrados)", storyboard_moments(sb, ly) >= max(15, T["beats"][0])),
        ("8 hoja de revisión", any((d / "work/results/test").glob("sheet-*.png")) or any((d / "work").glob("sheet-*.png"))),
        ("9 manifest", (jload(d / "manifest.json", {}) or {}).get("status") in ("listo", "renderizado")),
        ("10 render", bool(rendered_files(d))),
    ]
    target = "formato corto anterior (3–4,5 min)" if T["legacy"] else f"objetivo {T['minutes']:g} min"
    print(f"{a.id} · diseño {design_of(d)} · {target}")
    for name, ok in steps: print(f"  {'✓' if ok else '·'} {name}")

# ---------------------------------------------------------------- voice / transcribe
def cmd_voice(a):
    d = vdir(a.id); work = d / "work"
    cmd = [PY, TOOLS / "narrate.py", d / "assets/script.json", work / "narration", "--design", design_of(d)]
    if a.voice: cmd += ["--voice", a.voice]
    if a.model: cmd += ["--model", a.model]
    if a.parts: cmd += ["--parts", str(a.parts)]
    if a.dry: cmd += ["--dry"]
    if run(cmd).returncode: sys.exit(1)
    if not a.dry:
        shutil.copy(work / "narration.mp3", d / "assets/song.mp3")
        print("✓ assets/song.mp3 · revisar work/narration.qc.json (faltan / sobran). Siguiente: kit.py transcribe")

def cmd_transcribe(a):
    d = vdir(a.id)
    if a.wait:
        sys.exit(transcribe_job.wait(d, a.timeout))
    sys.exit(transcribe_job.launch(d, a.background))

def cmd_outro(a):
    outro_tool.apply(vdir(a.id))

def cmd_preview(a):
    d = vdir(a.id)
    if (d / "assets/song.mp3").exists() and not a.force: sys.exit("ya hay voz real; preview pisaría song.mp3/lyrics.json (usar --force)")
    run([PY, TOOLS / "fake_timing.py", d / "assets/script.json", d / "assets/lyrics.json", d / "assets/song.mp3"])
    outro_tool.apply(d)

# ---------------------------------------------------------------- check / sheet
def cmd_components(a):
    """3c · control de los componentes propios del video (tools/components.py)."""
    cmd = [PY, TOOLS / "components.py", vdir(a.id)]
    if a.only: cmd += ["--only", a.only]
    sys.exit(run(cmd).returncode)

def cmd_library(a):
    for item in component_library.refresh():
        params = ", ".join(item["params"])
        sheet = item["sheet"] if item["sheet_exists"] else item["sheet"] + " (pendiente)"
        print(f"{item['name']} · {item['summary']}\n  params: {params}\n  hoja: {sheet}\n  origen: {item['video']} · JS: {item['source']}")

def cmd_check(a):
    # También acepta un beat/storyboard JSON aislado para comprobar common.capas
    # sin crear un video ni ejecutar las fases editoriales de una producción.
    source = pathlib.Path(a.id)
    if source.is_file() and source.suffix.lower() == ".json":
        sys.exit(run([PY, TOOLS / "capas.py", "scene-check", source]).returncode)
    sys.exit(run([PY, TOOLS / "check_storyboard.py", vdir(a.id)]).returncode)

def cmd_sheet(a):
    d = vdir(a.id)
    for o in (["9x16", "16x9"] if a.orient == "both" else [a.orient]):
        out = d / "work/results/test" / f"sheet-{o}.png"
        out.parent.mkdir(parents=True, exist_ok=True)
        result = run([PY, TOOLS / "shoot.py", out, a.id, "--page", "/" + content_key(d / "index.html"), "--times", "beats", "--orient", o, "--thumb", "330" if o == "9x16" else "220"])
        if result.returncode: sys.exit(result.returncode)
        print(f"✓ {out} — MIRARLA: un cuadro por plano (AGENTS.md, paso 8)")

# ---------------------------------------------------------------- manifest
def audio_dur(p):
    try: return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)], capture_output=True, text=True).stdout.strip())
    except Exception: return None

def cmd_manifest(a):
    d = vdir(a.id); A = d / "assets"
    if design_of(d) == "cara-a-cara":
        from src.core.explainer.cara_a_cara_production import refresh_manifest
        result = refresh_manifest(d, a.id)
        print(f"✓ manifest.json · Cara a Cara · {result['status']}")
        return
    # El host ejecuta planes declarativos; el agente aislado no ejecuta CLI de audio.
    from cinematic_audio import apply_declared_plan
    music_result = apply_declared_plan(d)
    if music_result:
        print("✓ música de fondo · " + ("reutilizada" if music_result.get("reused") else "mezclada") + " · voz y efectos originales conservados")
    component_library.refresh(d)
    M = jload(d / "manifest.json", {}) or {}
    cfg = jload(A / "config.json", {}); C = cfg["configs"][0] if "configs" in cfg else cfg
    D = jload(KIT / "designs" / C.get("design", "binary") / "design.json", {})
    sc = jload(A / "script.json", {}); sb = jload(A / "storyboard.json", {}); ly = jload(A / "lyrics.json", {})
    qcj = jload(d / "work" / "narration.qc.json", {}) or {}
    pub = jload(d / "publish.json", {}) or {}
    words = sum(len(s["text"].split()) for s in sc.get("segments", []))
    credits = [l for l in (A / "media/CREDITS.md").read_text().splitlines() if " — " in l and not l.startswith("archivo")] if (A / "media/CREDITS.md").exists() else []
    uses = {}
    for b in sb.get("beats", []): uses[b["use"]] = uses.get(b["use"], 0) + 1
    files = {str(p.relative_to(d)): p.stat().st_size for p in sorted(d.rglob("*")) if p.is_file() and "work" not in p.parts and p.name != ".gitignore"}
    audio_src = (C.get("audio") or {}).get("src", "assets/song.mp3")
    audio_path = d / audio_src
    dur = audio_dur(audio_path) if audio_path.is_file() else None
    M.update({
        "video_id": a.id, "design": C.get("design"), "design_name": D.get("name"), "channel": (C.get("outro") or {}).get("channel") or D.get("channel", {}).get("name"),
        "pipeline_type": "explainer_kit", "title": sc.get("title") or C.get("title"), "kicker": sc.get("kicker"),
        "language": sc.get("language", "es-419"), "duration_seconds": round(dur, 2) if dur else None,
        "script": {"segments": len(sc.get("segments", [])), "words": words, "arc": [{"id": s["id"], "tone": s["tone"], "intensity": s.get("intensity")} for s in sc.get("segments", [])]},
        # work/ no viaja con el repo: sin el QC de la voz se conserva el bloque que ya tenía el manifest.
        "voice": {"voice": qcj.get("voice"), "provenance": qcj.get("provenance"), "wpm": qcj.get("wpm"), "wer_aprox": qcj.get("wer_aprox"), "faltan": qcj.get("faltan", [])[:10], "sobran": qcj.get("sobran", [])[:10]} if qcj else M.get("voice"),
        "transcript": {"words": sum(len(s.get("words", [])) for s in ly.get("segments", [])), "fake": bool((ly.get("metadata") or {}).get("fake"))},
        "storyboard": {"beats": len(sb.get("beats", [])), "moments": storyboard_moments(sb, ly), "components": uses, "lyrics_moments": uses.get("common.lyric", 0)},
        "media": credits,
        "video_formats": [{"id": "reels", "aspect_ratio": "9:16", "width": 1080, "height": 1920, "output_filename": render_reference(d, "9x16")},
                          {"id": "youtube", "aspect_ratio": "16:9", "width": 1920, "height": 1080, "output_filename": render_reference(d, "16x9")}],
        "files": files, "updated": datetime.datetime.now().isoformat(timespec="seconds"),
    })
    M["target_minutes"] = sc.get("target_minutes")
    chapters = chapter_times(sc, ly)
    if chapters: M["chapters"] = chapters
    else: M.pop("chapters", None)
    for k in ("youtube_title", "youtube_description", "youtube_tags", "tiktok_caption", "tiktok_hashtags", "thumbnail_text"):
        if pub.get(k): M[k] = pub[k]
    # el cierre con voz del canal es obligatorio si el canal/voz lo tiene grabado (outro/)
    has_outro = outro_tool.spec_for(d) is None or bool((ly.get("metadata") or {}).get("outro"))
    ok = all([M["duration_seconds"], M["transcript"]["words"], M["storyboard"]["moments"] >= 15, not M["transcript"]["fake"], has_outro])
    if not has_outro: print("⚠ falta el cierre con voz del canal: correr kit.py outro " + a.id)
    # No declarar listo un storyboard que incumple los checks; check también actualiza quality.
    check_inputs = [A / "config.json", A / "lyrics.json", A / "storyboard.json"]
    quality_ok = False
    if all(path.exists() for path in check_inputs):
        result = run([PY, TOOLS / "check_storyboard.py", d], capture_output=True, text=True)
        quality_ok = result.returncode == 0
        M["quality"] = (jload(d / "manifest.json", {}) or {}).get("quality", {})
        M["media_review"] = (jload(d / "manifest.json", {}) or {}).get("media_review", [])
        if not quality_ok:
            print("⚠ el check tiene errores; el manifest no queda listo:")
            for line in result.stdout.splitlines():
                if "✗" in line: print(line)
            if result.stderr: print(result.stderr.strip())
    M["status"] = ("renderizado" if rendered_files(d) else "listo") if ok and quality_ok else "en progreso"
    jsave(d / "manifest.json", M)
    print(f"✓ manifest.json · estado: {M['status']} · {M['duration_seconds']} s · {M['storyboard']['beats']} beats · {len(credits)} medios")

def _norm_words(text):
    import unicodedata
    s = unicodedata.normalize("NFD", text.lower())
    return re.findall(r"[a-zñ0-9]+", "".join(c for c in s if unicodedata.category(c) != "Mn"))

def chapter_times(sc, ly):
    """Capítulos de YouTube: [{at: 'm:ss', title}] desde los segmentos con "chapter" del guion.

    El inicio de cada capítulo es la primera palabra de su segmento en lyrics.json: se busca por
    sus primeras palabras (el guion dice los números en palabras y Whisper en cifras, así que si no
    aparecen se usa la posición proporcional en el guion). El primero siempre es 0:00 (YouTube).
    """
    segs = sc.get("segments", [])
    words = [w for s in ly.get("segments", []) for w in s.get("words", []) if w.get("word", "").strip()]
    if not words or not any(s.get("chapter") for s in segs): return []
    lyr = [(_norm_words(w["word"]) or [""])[0] for w in words]
    total = sum(len(s.get("text", "").split()) for s in segs) or 1
    out, done, cursor = [], 0, 0
    for s in segs:
        if s.get("chapter"):
            head = [w for w in _norm_words(s.get("text", "")) if not w.isdigit()][:3]
            idx = next((i for i in range(cursor, len(lyr) - len(head) + 1) if lyr[i:i + len(head)] == head), -1) if head else -1
            if idx < 0: idx = min(len(words) - 1, int(done / total * len(words)))
            cursor = idx
            sec = 0 if not out else int(words[idx]["start"])
            out.append({"at": f"{sec // 60}:{sec % 60:02d}", "title": s["chapter"]})
        done += len(s.get("text", "").split())
    return out

# ---------------------------------------------------------------- render / catalog
def cmd_render(a):
    # --seconds N: preview corto (0..N s) en render/preview/ — no cuenta como "renderizado" en el manifest.
    d = vdir(a.id); sizes = {"9x16": "1080x1920", "16x9": "1920x1080"}
    layout = layout_for_settings(settings)
    native_design = (jload(d / "manifest.json", {}) or {}).get("design")
    allowed = RECORDING_FORMATS.get(native_design)
    formats = (a.formats or (allowed[0] if allowed else "9x16")).split(",")
    if (invalid := set(formats).difference(allowed or sizes)):
        sys.exit(f"Formato no admitido: {', '.join(sorted(invalid))}")
    category = None
    if layout.schema_version >= 3:
        category = managed_recording_category(d, settings.templates_dir, layout.productions_dir)
    external_out = os.environ.get("NEXA_RENDER_OUTPUT_DIR")
    recording_id = uuid.uuid4().hex[:8]
    managed = os.environ.get("NEXA_RENDER_MANAGED") == "1"
    if not external_out and layout.schema_version >= 3:
        external_out = str(layout.runtime_dir / "recordings" / a.id / recording_id)
    elif not external_out and layout.schema_version >= 2:
        external_out = str(layout.renders_dir / a.id / (f"preview-{a.seconds:g}s" if a.seconds else recording_id))
    out_dir = pathlib.Path(external_out) if external_out else (d / "render" / "preview" if a.seconds else d / "render")
    allowed_root = layout.runtime_dir / "recordings" if layout.schema_version >= 3 else layout.renders_dir
    if external_out and not out_dir.resolve().is_relative_to(allowed_root.resolve()):
        sys.exit("La grabación debe quedar dentro de renders del perfil seleccionado")
    if layout.schema_version >= 3:
        from src.adapters.data.runtime_paths import assert_profile_path
        assert_profile_path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    suffix = f"-{a.seconds:g}s" if a.seconds else ""
    final_paths = {}
    for i, f in enumerate(formats, start=1):
        print(f"@@format {f} {i} {len(formats)}", flush=True)
        page = (content_key(d / "index.html") if layout_for_settings(settings).schema_version >= 2
                else os.path.relpath(d / "index.html", TEMPLATES))
        cmd = [PY, TEMPLATES / "_tools/nodemotion/promo/compiler/render_promo.py", page, out_dir / f"{a.id}-{f}{suffix}.mp4", "--size", sizes[f], "--workers", "4"]
        if a.seconds: cmd += ["--to", str(a.seconds)]
        env = dict(os.environ)
        env["PYTHONUNBUFFERED"] = "1"
        r = run(cmd, cwd=TEMPLATES, env=env)
        if r.returncode: sys.exit(r.returncode)
        if layout.schema_version >= 3 and not managed:
            from src.config.media_paths import video_key
            destination = layout.renders_dir / video_key(category, a.id, recording_id, f, preview=bool(a.seconds))
            assert_profile_path(destination)
            destination.parent.mkdir(parents=True, exist_ok=True)
            assert_profile_path(destination)
            if destination.exists():
                sys.exit("El render ya existe; no se reemplaza un máster")
            from src.adapters.data.render_storage import move_completed_render
            move_completed_render(out_dir / f"{a.id}-{f}{suffix}.mp4", destination)
            final_paths[f] = destination
    if not a.seconds:
        if not allowed and shared_demo(settings.templates_dir, a.id) is None:
            cmd_manifest(a)
        try:
            from src.core.explainer.backup_event import write_render_event
            if layout.schema_version < 3 or not managed:
                write_render_event(d, TEMPLATES, settings.data_dir, a.id, formats, output_dir=out_dir,
                                   format_paths=final_paths if layout.schema_version >= 3 else None)
        except Exception as exc:
            # El video terminado sigue disponible; avisar si el marcador no pudo persistirse.
            print(f"⚠ Respaldo pendiente: no se pudo registrar ({type(exc).__name__})", file=sys.stderr)


def cmd_poster(a):
    vdir(a.id)
    sys.exit(run([PY, TOOLS / "poster.py", a.id]).returncode)

def cmd_promote(a):
    """sandbox/<carpeta>/<id> → <carpeta>/<id> (producción): mueve la carpeta y corrige la ruta al motor."""
    d = find_video(a.id)
    if d is None:
        sys.exit(f"No existe {a.id}")
    from src.config.profile_layout import layout_for_settings
    from src.config.settings import settings
    if layout_for_settings(settings).schema_version >= 2:
        import asyncio
        from src.adapters.showcase.production import FilesystemDesignProduction
        from src.config.content_paths import sandbox_root
        try:
            folder, project = d.relative_to(sandbox_root()).parts
            workflow = FilesystemDesignProduction()
            status = workflow.inspect(folder, project)
            if not status['can_pass']:
                sys.exit('Verifica primero archivos y rutas desde Preparar para producción; --force no omite esta revisión')
            draft = status['draft']
            result = asyncio.run(workflow.move(folder, project, {'category':draft['category'], 'shared_categories':draft['shared_categories']}))
            print('Pasado a producción: ' + result['destination'])
            return
        except ValueError as exc:
            sys.exit(str(exc))
    try:
        plan = promote(d, force=a.force)
    except PromoteError as exc:
        sys.exit(exc.message)
    print(
        f"✓ {content_key(plan.source)} → "
        f"{content_key(plan.destination)} · ya aparece en la app (/plantillas)"
    )

def cmd_catalog(a):
    run([PY, TOOLS / "catalog.py"])

# ---------------------------------------------------------------- delegate / usage
def cmd_delegate(a):
    import delegate
    delegate.run(vdir(a.id), a.role, a.prompt_file, a.out, a.context)

def cmd_usage(a):
    directory = vdir(a.id)
    s = usage.summarize(directory)
    t = s["totals"]
    print(f"✓ {usage.summary_path(directory)} · {t['calls']} llamadas · entrada {t['input_tokens']:,} (caché {t['cached_input_tokens']:,})"
          f" · salida {t['output_tokens']:,} · razonamiento {t['reasoning_tokens']:,}")
    for name, b in s["by_provider"].items():
        print(f"  {name:<11} {b['calls']:>4} llamadas · {b['input_tokens']:>10,} entrada · {b['output_tokens']:>8,} salida · {b['seconds']:>8.0f} s")

def cmd_licencias(a):
    from licencias import generate
    directory = vdir(a.id)
    result = generate(directory, layout_for_settings(settings).root)
    print(f"✓ {directory}: {len(result['items'])} recursos · apto para publicar: {'sí' if result['summary']['apto_para_publicar'] else 'no'}")

# Comandos que se anotan en el registro de uso (los demás no tienen video o se anotan solos).
LOGGED = {"status", "components", "voice", "transcribe", "outro", "preview", "check", "sheet", "manifest", "render", "poster"}
PROVIDER_OF = {"transcribe": ("whisper", "large-v3")}   # voice anota cada pedido a Gemini desde narrate.py

def main():
    from edition_guard import reject_unsupported_edition
    reject_unsupported_edition()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("new"); p.add_argument("design"); p.add_argument("id"); p.add_argument("--title", default=""); p.add_argument("--folder", default="", help="carpeta de categoría (nodetech, nodehistory…)"); p.add_argument("--force", action="store_true")
    p.add_argument("--minutes", type=float, default=0, help="duración objetivo (lengths.json: 5 corto, 10 normal, 15 serio, 30 largo)")
    p = sp.add_parser("components"); p.add_argument("id"); p.add_argument("--only", default="", help="un solo componente")
    for name in ("status", "check", "manifest", "outro"): sp.add_parser(name).add_argument("id")
    sp.add_parser("register").add_argument("id")
    p = sp.add_parser("transcribe"); p.add_argument("id")
    mode = p.add_mutually_exclusive_group(); mode.add_argument("--background", action="store_true"); mode.add_argument("--wait", action="store_true")
    p.add_argument("--timeout", type=float, default=20, help="segundos de espera por consulta (0–30; solo con --wait)")
    p = sp.add_parser("voice"); p.add_argument("id"); p.add_argument("--voice", default=""); p.add_argument("--model", default=""); p.add_argument("--parts", type=int, default=0); p.add_argument("--dry", action="store_true")
    p = sp.add_parser("preview"); p.add_argument("id"); p.add_argument("--force", action="store_true")
    p = sp.add_parser("sheet"); p.add_argument("id"); p.add_argument("--orient", default="9x16")
    p = sp.add_parser("render"); p.add_argument("id"); p.add_argument("--formats"); p.add_argument("--seconds", type=float, default=0, help="preview: solo los primeros N segundos (render/preview/)")
    p = sp.add_parser("poster"); p.add_argument("id")
    p = sp.add_parser("promote"); p.add_argument("id"); p.add_argument("--force", action="store_true")
    sp.add_parser("catalog")
    sp.add_parser("library")
    p = sp.add_parser("delegate", help="delegar un borrador a DeepSeek o Codex según roles.json"); p.add_argument("id"); p.add_argument("role", nargs="?"); p.add_argument("--prompt-file")
    p.add_argument("--out", default=""); p.add_argument("--context", action="append", default=[])
    sp.add_parser("usage").add_argument("id")
    sp.add_parser("licencias").add_argument("id")
    for name in ("voice", "sheet", "render", "components", "delegate"):
        p = sp.choices[name]
        mode = p.add_mutually_exclusive_group(); mode.add_argument("--background", action="store_true"); mode.add_argument("--wait", action="store_true")
        p.add_argument("--timeout", type=float, default=20, help="segundos de espera por consulta (0–30; solo con --wait)")
    a = ap.parse_args()
    os.environ["NEXA_EXPLAINER_RESOURCE_BUDGET"] = "1"
    if os.environ.get("NEXA_EXPLAINER_PIPELINE_AGENT") == "1" and a.cmd in ("voice", "transcribe", "outro", "preview"):
        ap.error(f"{a.cmd} corresponde al host en el pipeline; termina la fase para solicitarlo")
    if a.cmd == "delegate" and not a.wait and (not a.role or not a.prompt_file):
        ap.error("delegate requiere rol y --prompt-file para iniciar")
    if a.cmd in ("voice", "transcribe", "sheet", "render", "components", "delegate") and (not 0 <= a.timeout <= 30 or (a.timeout != 20 and not a.wait)):
        ap.error("--timeout requiere --wait y debe estar entre 0 y 30 segundos")
    if a.cmd in ("voice", "sheet", "render", "components", "delegate") and not os.environ.get("NEXA_KIT_JOB_FD"):
        d = vdir(a.id)
        if a.wait:
            sys.exit(job.wait(d, a.cmd, a.timeout))
        args = [arg for arg in sys.argv[1:] if arg != "--background"]
        sys.exit(kit_job.launch(d, a.cmd, a.background, args))
    if a.cmd == "transcribe":
        cmd_transcribe(a)  # el worker registra una sola llamada real a Whisper
        return
    if a.cmd not in LOGGED or find_video(getattr(a, "id", "")) is None:
        globals()["cmd_" + a.cmd](a)
        return
    started, ok = datetime.datetime.now(), True
    try:
        globals()["cmd_" + a.cmd](a)
    except SystemExit as exc:
        ok = exc.code in (None, 0)
        raise
    finally:
        provider, model = PROVIDER_OF.get(a.cmd, ("kit", ""))
        usage.record(find_video(a.id), provider=provider, model=model, role=a.cmd, ok=ok,
                     seconds=(datetime.datetime.now() - started).total_seconds())

if __name__ == "__main__":
    from edition_guard import reject_unsupported_edition
    reject_unsupported_edition()
    # Do not acquire a resource slot before rejecting a host-only command.
    if os.environ.get("NEXA_EXPLAINER_PIPELINE_AGENT") == "1" and len(sys.argv) > 1 and sys.argv[1] in ("voice", "transcribe", "outro", "preview"):
        sys.exit(f"{sys.argv[1]} corresponde al host en el pipeline; termina la fase para solicitarlo")
    from src.core.explainer.runtime import heavy_tool_slot
    # A foreground launcher waits for its child; only the actual tool worker owns the budget.
    launcher = len(sys.argv) > 1 and sys.argv[1] in {"voice", "sheet", "components"} and not os.environ.get("NEXA_KIT_JOB_FD")
    background_query = "--wait" in sys.argv or "--background" in sys.argv
    if launcher or background_query or (len(sys.argv) > 1 and sys.argv[1] == "transcribe"):
        main()
    else:
        with heavy_tool_slot(sys.argv[1] if len(sys.argv) > 1 else ""):
            main()
