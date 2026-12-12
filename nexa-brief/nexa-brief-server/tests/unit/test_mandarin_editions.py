from decimal import Decimal
import json
from pathlib import Path
import shutil
import struct
import sys
from types import SimpleNamespace
import wave

import pytest

from src.core.explainer.editions.alignment import align, phrase_matches, source_cues, target_time
from src.core.explainer.editions.application import storyboard
from src.core.localization.texts import TextEntry, TextTable, numbers, same_figures, validate_table

TOOLS = Path(__file__).resolve().parents[2] / "src/templates/_tools/explainer-kit/tools"
sys.path.insert(0, str(TOOLS))

import narrate  # noqa: E402
from narration_pauses import soften  # noqa: E402
import outro  # noqa: E402
import transcribe  # noqa: E402


def test_comparison_accepts_local_figures_and_rejects_wrong_units():
    assert numbers("CERN 在一九八九年发布第一稿，万维网。", "zh-CN") == {1, 1989}
    assert numbers("二〇二六年，三月十七日。", "zh-CN") == {2026, 3, 17}
    assert numbers("负一百二十三点四、1.2亿。", "zh-CN") == {Decimal("-123.4"), 120_000_000}
    assert same_figures("20 millones de usuarios", "es-419", "两千万用户", "zh-CN")
    assert not same_figures("20 millones de usuarios", "es-419", "两千万美元", "zh-CN")


def test_spanish_named_month_matches_the_chinese_date_in_titles_and_narration():
    assert same_figures("20 de diciembre de 1990", "es-419", "1990 年 12 月 20 日", "zh-CN")
    assert not same_figures("20 de diciembre de 1990", "es-419", "1990 年 11 月 20 日", "zh-CN")
    assert same_figures("20 de febrero de 1990", "es-419", "一九九零年二月二十日", "zh-CN")
    assert not same_figures("20 de febrero de 1990", "es-419", "一九九零年三月二十日", "zh-CN")
    table = TextTable(source_locale="es-419", source_revision="rev-001", entries={
        "seg.s07": TextEntry(text="veinte de diciembre de mil novecientos noventa", type="narration"),
    })
    assert validate_table(table, {"seg.s07": "1990 年 12 月 20 日"}, "zh-CN") == {}
    assert validate_table(table, {"seg.s07": "1990 年 11 月 20 日"}, "zh-CN") == {"seg.s07": ["figures changed"]}


def word(value, time):
    return {"word": value, "start": time, "end": time + .1}


def test_alignment_reads_han_and_equivalent_figures_across_whisper_pieces():
    script = {"language": "zh-CN", "segments": [
        {"id": "first", "text": "提升百分之二十五。"},
        {"id": "second", "text": "变成两千万用户。"},
    ]}
    words = [word(value, i) for i, value in enumerate(["提升", "25%", "变成", "2000", "万", "用户"])]
    alignment, differences = align(script, {"segments": [{"words": words}]})
    assert differences == []
    assert alignment["segments"]["second"]["start"] == 2
    assert phrase_matches("提升百分之二十五", words) == [0]
    assert target_time({"segment_id": "second", "fraction": .7}, "两千万用户", alignment, words) == (3.0, None)


def test_mandarin_visual_param_uses_local_time_or_bounded_original_fraction():
    board = {"beats": [
        {"t": 0, "use": "rough.note", "params": {"noteAt": "@escribió"}},
        {"at": "después", "use": "rough.choice", "params": {"pickAt": "@decidió"}},
    ]}
    source = {"segments": [{"id": "s1", "text": "escribió una nota"}, {"id": "s2", "text": "después decidió seguir"}]}
    source_lyrics = {"segments": [{"words": [word(value, start) for value, start in [
        ("escribió", 1), ("una", 2), ("nota", 3), ("después", 4), ("decidió", 6), ("seguir", 8),
    ]]}]}
    cues, _ = source_cues(source, board, source_lyrics, visual_params=True)
    assert cues["scene.0.params.noteAt"]["source_time"] == 1
    assert cues["scene.1.params.pickAt"]["segment_id"] == "s2"
    assert "scene.0.params.noteAt" not in source_cues(source, board, source_lyrics)[0]
    cn = {"language": "zh-CN", "segments": [{"id": "s1", "text": "他写了一行字。"}, {"id": "s2", "text": "后来决定继续。"}]}
    lyrics = {"segments": [{"words": [word(value, start) for value, start in [
        ("他", 1), ("写了", 2), ("一行字", 3), ("后来", 5), ("决定", 7), ("继续", 9),
    ]]}]}
    alignment, _ = align(cn, lyrics)
    extracted = SimpleNamespace(script=source, storyboard=board, pointers={}, cues=cues)
    output = SimpleNamespace(strings={}, cues={
        "scene.1": SimpleNamespace(segment_id="s2", target_phrase="后来"),
        "scene.0.params.noteAt": SimpleNamespace(segment_id="s1", target_phrase="写了"),
    })
    path = Path(__file__).resolve().parents[2] / "src/designs/nodetech/prototype-rough/localization/localizable.json"
    result, warnings = storyboard(extracted, output, SimpleNamespace(localizable=json.loads(path.read_text())), alignment, lyrics, 10, {})
    assert result["beats"][0]["params"]["noteAt"] == 2
    assert result["beats"][1]["params"]["pickAt"] == 2.439
    assert warnings[0]["kind"] == "visual_cue_proportional_fallback"
    assert board["beats"][0]["params"]["noteAt"] == "@escribió"


def test_mandarin_narration_does_not_inject_pause_cues():
    script = {"segments": [{"id": "s1", "tone": "alarma", "text": "问题是什么？"},
                           {"id": "s2", "tone": "duelo", "text": "答案很简单。"}]}
    ctx = SimpleNamespace(whisper_language="zh", direction="像向朋友讲故事。", speakable=lambda text: text)
    blocks = narrate.chunks_edition(script, ctx)
    assert [c["text"] for c in blocks] == ["问题是什么？", "答案很简单。"]
    assert {c["style"] for c in blocks} == {"像向朋友讲故事。"}


def test_zh_transcription_preserves_repeated_han_and_original_asr(tmp_path, monkeypatch):
    original = {"start": 0, "end": 2, "text": "看看这段话。", "words": [word("看", .4), word("看", .5), word("这段话。", .6)]}
    remote = {"segments": [original], "metadata": {"audio_duration_sec": 2, "language": "zh"}}
    monkeypatch.setattr(transcribe, "_effective_transcription_provider", lambda: "vps")
    monkeypatch.setattr(transcribe, "_transcribe_vps", lambda *_: remote)
    script = tmp_path / "script.json"
    script.write_text(json.dumps({"segments": [{"text": "看看另一段话。"}]}), encoding="utf-8")
    lyrics = tmp_path / "lyrics.json"
    transcribe.main("audio.mp3", script, lyrics, SimpleNamespace(whisper_language="zh", locale="zh-CN"))
    assert json.loads(lyrics.read_text())["segments"] == [original]
    assert json.loads((tmp_path / "transcript-raw.json").read_text())["segments"] == [original]


def test_mounted_mandarin_model_is_shared_by_narration_and_outro(tmp_path, monkeypatch):
    mounted = tmp_path / "whisper-large-v3-snapshot"
    mounted.mkdir()
    monkeypatch.setenv("NEXA_MANDARIN_WHISPER_MODEL_DIR", str(mounted))
    monkeypatch.setattr(transcribe, "_effective_transcription_provider", lambda: "vps")
    calls = []

    class OfflineModel:
        def __init__(self, path, **options):
            calls.append((path, options))

        def transcribe(self, audio, **_options):
            detected = SimpleNamespace(word="看看。", start=.3, end=.8, probability=.9)
            segment = SimpleNamespace(start=.3, end=.8, text="看看。", words=[detected])
            return [segment], SimpleNamespace(duration=1.0)

    monkeypatch.setitem(sys.modules, "faster_whisper", SimpleNamespace(WhisperModel=OfflineModel))
    ctx = SimpleNamespace(whisper_language="zh", locale="zh-CN", initial_prompt=lambda _: "")
    script = tmp_path / "script.json"
    script.write_text(json.dumps({"segments": [{"text": "看看。"}]}), encoding="utf-8")
    lyrics = tmp_path / "lyrics.json"
    transcribe.main("audio.mp3", script, lyrics, ctx)
    words, duration = outro._outro_words(ctx, tmp_path / "outro.mp3")
    assert json.loads(lyrics.read_text())["metadata"]["provider"] == "local"
    assert words == [{"word": "看看。", "start": .3, "end": .8}]
    assert duration == 1.0
    options = {"device": "cpu", "compute_type": "int8", "cpu_threads": 2, "local_files_only": True}
    assert calls == [(str(mounted), options), (str(mounted), options)]
    for existing_language in ("es", "en", "pt"):
        assert transcribe._transcription_backend(existing_language) == ("vps", None)
    monkeypatch.delenv("NEXA_MANDARIN_WHISPER_MODEL_DIR")
    assert transcribe._transcription_backend("zh") == ("vps", None)


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="audio pause detection uses FFmpeg")
def test_pause_adjustment_preserves_spoken_pcm_and_short_breaks(tmp_path):
    path = tmp_path / "song.wav"
    rate = 24000
    speech = struct.pack("<h", 5000) * (rate // 2)
    short_quiet = bytes(2 * rate // 4)
    with wave.open(str(path), "wb") as audio:
        audio.setparams((1, 2, rate, 0, "NONE", "not compressed"))
        audio.writeframes(speech + short_quiet + speech + bytes(2 * rate) + speech)
    report = soften(path)
    assert report == {"gaps_shortened": 1, "removed_seconds": .52}
    with wave.open(str(path), "rb") as audio:
        pcm = audio.readframes(audio.getnframes())
    assert pcm.startswith(speech + short_quiet + speech)
    assert pcm.endswith(speech)


async def test_mandarin_pair_reuses_identical_audio_and_keeps_localized_captions(tmp_path, monkeypatch):
    from src.core.explainer.editions import mandarin_audio
    from src.core.explainer.editions.io import read, write

    def edition(locale, cta):
        return SimpleNamespace(
            locale=locale, production_id="episode", source_revision="original", design_id="rough",
            format_id="test", voice=SimpleNamespace(model_dump=lambda: {"voice": "Sadaltager"}),
            lexicon={}, transcription={"language": "zh"}, outro_spoken=None,
            outro=SimpleNamespace(thanks="", cta=cta, support="", channel="", handle=""),
        )

    runtime = tmp_path / "runtime"
    monkeypatch.setattr(mandarin_audio, "profile_for", lambda _: SimpleNamespace(runtime_dir=runtime))
    simplified = edition("zh-CN", "关注")
    traditional = edition("zh-TW", "追蹤")
    cn = {"segments": [{"id": "s1", "text": "万维网是什么？"}]}
    tw = {"segments": [{"id": "s1", "text": "萬維網是什麼？"}]}
    assert mandarin_audio.fingerprint(simplified, cn) == mandarin_audio.fingerprint(traditional, tw)
    assert mandarin_audio.fingerprint(traditional, tw) != mandarin_audio.fingerprint(
        traditional, {"segments": [{"id": "s1", "text": "全球資訊網是什麼？"}]},
    )
    source, target = tmp_path / "cn", tmp_path / "tw"
    source.mkdir()
    target.mkdir()
    caption = {"segments": [{"text": "万维网和头发", "words": [word("万维网", 1), word("和头", 2), word("发", 3)]}]}
    async with mandarin_audio.shared_audio(tmp_path, source, simplified, cn) as reused:
        assert not reused
        (source / "song.mp3").write_bytes(b"narration")
        (source / "song-with-outro.mp3").write_bytes(b"same recording and outro")
        for name in ("lyrics.json", "lyrics.narration.json", "transcript-raw.json"):
            write(source / name, caption)
        write(source / "config.json", {"outro": {"start": 120, "cta": "关注"}})
    write(target / "config.json", {})
    async with mandarin_audio.shared_audio(tmp_path, target, traditional, tw) as reused:
        assert reused
    mandarin_audio.localize_captions(target, traditional.locale)
    assert (target / "song-with-outro.mp3").read_bytes() == (source / "song-with-outro.mp3").read_bytes()
    assert read(target / "config.json")["outro"] == {
        "start": 120, "cta": "追蹤", "thanks": "", "support": "", "channel": "", "handle": "",
    }
    assert read(target / "lyrics.json")["segments"][0]["words"] == [word("萬維網", 1), word("和頭", 2), word("髮", 3)]
    assert read(target / "transcript-raw.json") == caption
    assert phrase_matches("萬維網", [word("万维网", 1)], locale="zh-TW") == [0]


def test_background_pair_shares_narration_and_keeps_independent_visible_copy():
    from src.core.explainer.editions.external_editorial import normalize_shared_mandarin_speech

    def output(locale, text, phrase, title):
        return {"locale": locale, "segments": [{"id": "s1", "text": text, "delivery_note": "自然"}],
                "strings": {"scene.1.text": title, "scene.2.text": phrase}, "observations": [],
                "cues": {"scene.2": {"segment_id": "s1", "target_phrase": phrase}},
                "publish": {"youtube": {"title": title, "description": title, "pinned": "", "tags": [], "chapters": []},
                            "instagram": {"title": title, "description": ""},
                            "facebook": {"title": title, "description": ""},
                            "tiktok": {"caption": "", "hashtags": []}}}

    context = {"requested_locales": ["zh-CN", "zh-TW"], "editions": {
        "zh-TW": {"strings": {"entries": {"scene.2.text": {"substring_of": "seg.s1"}}}},
    }}
    proposal = {"editions": {
        "zh-CN": output("zh-CN", "万维网是什么？", "万维网", "万维网的故事"),
        "zh-TW": output("zh-TW", "全球資訊網是什麼？", "全球資訊網", "全球資訊網的故事"),
    }}
    shared = normalize_shared_mandarin_speech(context, proposal)["editions"]["zh-TW"]
    assert shared["segments"][0]["text"] == "萬維網是什麼？"
    assert shared["cues"]["scene.2"]["target_phrase"] == shared["strings"]["scene.2.text"] == "萬維網"
    assert shared["publish"]["youtube"]["title"] == shared["strings"]["scene.1.text"] == "全球資訊網的故事"
    assert proposal["editions"]["zh-TW"]["segments"][0]["text"] == "全球資訊網是什麼？"
