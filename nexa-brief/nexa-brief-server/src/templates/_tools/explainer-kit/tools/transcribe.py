#!/usr/bin/env python3
"""song.mp3 → lyrics.json (formato Whisper con tiempos por palabra) usando el guion como guía.

  · faster-whisper large-v3 con word_timestamps y el guion como `initial_prompt`
    (así acierta nombres propios: Turing, Bletchley Park, Hamilton…);
  · después alinea palabra por palabra con el guion (difflib) y, donde Whisper
    escribió distinto una palabra que el guion tiene (tildes, nombres), usa la del
    guion conservando los tiempos de Whisper. Los números quedan en cifras
    (1940, 1202), que se leen mejor en subtítulos.

Uso (desde nexa-brief-server/):
  .venv/bin/python src/templates/_tools/explainer-kit/tools/transcribe.py AUDIO.mp3 SCRIPT.json OUT_lyrics.json
"""
import asyncio
import copy
import difflib
import json
import os
import pathlib
import re
import sys
import unicodedata
from typing import Any
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import edition_context  # noqa: E402

SERVER_ROOT = pathlib.Path(__file__).resolve().parents[5]
sys.path.insert(0, str(SERVER_ROOT))


def _effective_transcription_provider() -> str:
    # This script is also invoked directly by the Explainer Kit, outside the API
    # process. Read the same selector there so all Explainer entry points agree.
    from src.config.settings import settings
    return settings.effective_transcription_provider()


def _transcription_backend(language: str) -> tuple[str, pathlib.Path | None]:
    """Use the mounted Mandarin model only when an operator configured it."""
    configured = os.environ.get("NEXA_MANDARIN_WHISPER_MODEL_DIR", "").strip() if language == "zh" else ""
    if not configured:
        return _effective_transcription_provider(), None
    directory = pathlib.Path(configured)
    if not directory.is_absolute() or not directory.is_dir():
        raise RuntimeError("NEXA_MANDARIN_WHISPER_MODEL_DIR debe apuntar a un directorio de modelo local accesible")
    return "local", directory


def _whisper_model(language: str, model_dir: pathlib.Path | None = None):
    from faster_whisper import WhisperModel

    options = {"device": "cpu", "compute_type": "int8"}
    if language == "zh":
        options["cpu_threads"] = 2
    if model_dir is not None:
        options["local_files_only"] = True
    return WhisperModel(str(model_dir) if model_dir is not None else "large-v3", **options)


def _transcribe_vps(audio: str | pathlib.Path, language: str) -> dict[str, Any]:
    """Submit only the audio to the private worker; keep script alignment local."""
    from src.adapters.private_media.client import PrivateMediaClient
    from src.adapters.lyrics.infrastructure.private_media_adapter import _normalize_result

    result = asyncio.run(
        PrivateMediaClient().transcribe(
            pathlib.Path(audio), model="large-v3", language=language,
        )
    )
    return _normalize_result(result, filename=pathlib.Path(audio).name, expected_model="large-v3")


def norm(w):
    w = unicodedata.normalize("NFD", w.lower()); w = "".join(c for c in w if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-zñ0-9]", "", w)

def main(audio, script_path, out, ctx=None):
    """ctx (edición): idioma y prompt de Whisper del idioma; además guarda transcript-raw.json
    (lo que reconoció Whisper antes de corregir con el guion) junto a `out`."""
    script = json.loads(pathlib.Path(script_path).read_text())
    ref_txt = " ".join(s["text"] for s in script["segments"])
    names = ", ".join(sorted(set(re.findall(r"\b[A-ZÁÉÍÓÚ][a-záéíóúñ]+(?:\s[A-Z][a-z]+)*", ref_txt))))[:400]
    language = ctx.whisper_language if ctx is not None else "es"
    chinese = language == "zh"
    provider, model_dir = _transcription_backend(language)
    print(f"Whisper: proveedor seleccionado: {provider}." + (" Modelo de mandarín montado." if model_dir else ""), flush=True)
    cached = None
    if script.get("design") == "rough" and language == "es" and ctx is None:
        import rough_alignment
        cached = rough_alignment.read(audio)
    if cached:
        whisper_segments = cached["segments"]
        duration = cached["duration"]
        provider, remote_language = "local", language
        print("Whisper: reutilizando tiempos del control de voz del mismo MP3.", flush=True)
    elif provider == "vps":
        remote = _transcribe_vps(audio, language)
        whisper_segments = remote["segments"]
        duration = float(remote["metadata"]["audio_duration_sec"])
        remote_language = remote["metadata"]["language"]
        print("Whisper: transcripción recibida desde el worker privado; alineando con el guion en Alfred.", flush=True)
    else:
        prompt = ctx.initial_prompt(names) if ctx is not None else f"Documental narrado en español. Nombres: {names}."
        m = _whisper_model(language, model_dir)
        # condition_on_previous_text=False + VAD: con True, Whisper entró en bucle e inventó frases
        # ("un millón de pulgadas", "el código de la vida"…) que la voz nunca dijo
        segs, info = m.transcribe(audio, language=language, word_timestamps=True, beam_size=5, vad_filter=True,
                                  initial_prompt=None if chinese else prompt, condition_on_previous_text=False)
        whisper_segments = list(segs)
        duration = float(info.duration)
        remote_language = language
    segments, dropped = [], 0
    for s in whisper_segments:
        if cached or provider == "vps":
            ws = s.get("words") or []
            segment_end = float(s.get("end") or 0)
            if chinese:
                segment_start, segment_text = float(s["start"]), s["text"]
        else:
            ws = [
                {"word": w.word, "start": w.start, "end": w.end, "probability": w.probability}
                for w in (s.words or [])
            ]
            segment_end = float(s.end)
            if chinese:
                segment_start, segment_text = float(s.start), s.text
        print(f"Whisper: procesados {segment_end:.1f} / {duration:.1f} segundos de audio", flush=True)
        if chinese:
            # Whisper pieces are not space-separated words in Mandarin. Keep
            # the original text and timings as evidence before cue alignment.
            segments.append({"start": segment_start, "end": segment_end, "text": segment_text, "words": ws})
            continue
        # huella de alucinación: palabras de duración ~0 (en racha); se descartan
        keep = [
            word for index, word in enumerate(ws)
            if not (
                float(word["end"]) - float(word["start"]) < 0.03
                and any(
                    float(neighbor["end"]) - float(neighbor["start"]) < 0.03
                    for neighbor in ws[max(0, index - 1):index + 2]
                    if neighbor is not word
                )
            )
        ]
        # palabra repetida pegada a sí misma y ultracorta ("llegó[1,0 s] Llegó[0,14 s]"): eco de Whisper
        keep = [
            word for index, word in enumerate(keep)
            if not (
                index
                and norm(word["word"]) == norm(keep[index - 1]["word"])
                and float(word["end"]) - float(word["start"]) < 0.25
            )
        ]
        dropped += len(ws) - len(keep)
        if not keep: continue
        segments.append({
            "start": round(float(keep[0]["start"]), 3),
            "end": round(float(keep[-1]["end"]), 3),
            "text": "".join(word["word"] for word in keep),
            "words": [
                {
                    "word": word["word"],
                    "start": round(float(word["start"]), 3),
                    "end": round(float(word["end"]), 3),
                    "probability": round(float(word.get("probability") or 0), 3),
                }
                for word in keep
            ],
        })
    if ctx is not None:
        raw = {
            "metadata": {
                "source": pathlib.Path(audio).name,
                "model": "faster-whisper large-v3",
                "provider": provider,
                "language": remote_language,
                "duration": round(duration, 3),
                "locale": ctx.locale,
            },
            "segments": copy.deepcopy(segments),
        }
        pathlib.Path(out).with_name("transcript-raw.json").write_text(json.dumps(raw, ensure_ascii=False, indent=1))
    if chinese:
        fixed, extra = 0, 0
        for segment in segments:
            if not segment["words"] and segment["text"].strip():
                segment["words"] = [{"word": segment["text"], "start": segment["start"], "end": segment["end"]}]
    else:
        merge_split_numbers(segments)
        fixed, extra = clean_with_script(segments, ref_txt)
    doc = {
        "metadata": {
            "source": pathlib.Path(audio).name,
            "model": "faster-whisper large-v3",
            "provider": provider,
            "language": remote_language,
            "duration": round(duration, 3),
            "script_fixes": fixed,
            "dropped_zero_len": dropped,
            "dropped_not_in_script": extra,
        },
        "segments": segments,
    }
    pathlib.Path(out).write_text(json.dumps(doc, ensure_ascii=False, indent=1))
    n = sum(len(s["words"]) for s in segments)
    print(f"✓ {out}: {len(segments)} segmentos, {n} palabras, {duration:.1f} s, {fixed} correcciones del guion, {dropped} palabras-fantasma, {extra} palabras fuera del guion descartadas")

def merge_split_numbers(segments):
    """Whisper parte las cifras con decimales o guion en dos palabras (" 2" ",2" · " STS" "-61"):
    se unen en una ("2,2", "STS-61") con el inicio de la primera y el fin de la segunda. Si no, las
    letras grandes muestran "2" y ",2" en renglones distintos y las anclas con la cifra no se encuentran."""
    merged = 0
    for s in segments:
        out = []
        for w in s["words"]:
            tok, prev = w["word"].strip(), out[-1]["word"].strip() if out else ""
            if out and ((re.match(r"^[.,]\d", tok) and re.search(r"\d$", prev)) or (re.match(r"^-\d", tok) and re.search(r"\w$", prev))):
                out[-1] = {**out[-1], "word": out[-1]["word"] + tok, "end": w["end"]}
                merged += 1
            else:
                out.append(w)
        s["words"] = out
        s["text"] = "".join(w["word"] for w in out)
    return merged


def clean_with_script(segments, ref_txt):
    """El guion es la verdad de lo que la voz debía decir. Alineando palabra por palabra:
    · donde Whisper escribió distinto una palabra del guion (tildes, nombres) → se usa la del guion;
    · palabras que Whisper agregó y NO están en el guion ("sus sus", "un un", "segundo.") → se descartan
      (salvo cifras: Whisper escribe "1989" donde el guion dice "mil novecientos ochenta y nueve")."""
    hyp = [w for s in segments for w in s["words"]]
    ref = re.findall(r"[\wÁÉÍÓÚáéíóúÑñü¿¡?!.,:;«»-]+", ref_txt)
    sm = difflib.SequenceMatcher(a=[norm(w) for w in ref], b=[norm(w["word"]) for w in hyp], autojunk=False)
    fixed, drop = 0, set()
    for op, a0, a1, b0, b1 in sm.get_opcodes():
        if op == "equal":                       # misma palabra: queda con la grafía exacta del guion
            for ra, hb in zip(range(a0, a1), range(b0, b1)):
                if hyp[hb]["word"].strip() != ref[ra]: hyp[hb]["word"] = " " + ref[ra]
        elif op == "replace" and (a1 - a0) == (b1 - b0):
            for ra, hb in zip(range(a0, a1), range(b0, b1)):
                if re.search(r"\d", hyp[hb]["word"]): continue          # cifras: se quedan
                hyp[hb]["word"] = " " + ref[ra]; fixed += 1
        elif op == "replace" and not any(re.search(r"\d", hyp[hb]["word"]) for hb in range(b0, b1)) and max(a1 - a0, b1 - b0) <= 4:
            # distinta cantidad de palabras ("Bonn -Hommer -Strasse" ↔ "Bornholmer Strasse"): las palabras del
            # guion se reparten sobre el tramo de Whisper conservando su inicio y su fin
            hs, rs = hyp[b0:b1], ref[a0:a1]
            for k, hb in enumerate(hs):
                if k < len(rs): hb["word"] = " " + (" ".join(rs[k:]) if k == len(hs) - 1 else rs[k]); fixed += 1
                else: drop.add(id(hb))
            if len(hs) > len(rs): hs[len(rs) - 1]["end"] = hs[-1]["end"]
        elif op == "insert":
            for hb in range(b0, b1):
                if not re.search(r"\d", hyp[hb]["word"]): drop.add(id(hyp[hb]))
    for s in segments:
        s["words"] = [w for w in s["words"] if id(w) not in drop]
        s["text"] = "".join(w["word"] for w in s["words"])
    segments[:] = [s for s in segments if s["words"]]
    return fixed, len(drop)

if __name__ == "__main__":
    ctx = edition_context.from_argv()
    if ctx is not None and len(sys.argv) == 1:
        # con edición basta `transcribe.py --edition X`: audio, guion y salida salen de la edición
        main(str(ctx.path_of("audio")), str(ctx.path_of("script")), str(ctx.path_of("lyrics")), ctx)
    elif sys.argv[1] == "--clean":          # solo limpiar un lyrics.json existente contra el guion
        sc = json.loads(pathlib.Path(sys.argv[3]).read_text()); doc = json.loads(pathlib.Path(sys.argv[2]).read_text())
        merge_split_numbers(doc["segments"])
        f, e = clean_with_script(doc["segments"], " ".join(x["text"] for x in sc["segments"]))
        doc.setdefault("metadata", {}).update(script_fixes=f, dropped_not_in_script=e)
        pathlib.Path(sys.argv[2]).write_text(json.dumps(doc, ensure_ascii=False, indent=1)); print(f"✓ limpiado: {f} correcciones, {e} palabras fuera del guion")
    else:
        main(*sys.argv[1:4], ctx=ctx)
