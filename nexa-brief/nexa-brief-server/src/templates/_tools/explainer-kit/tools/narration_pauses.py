"""Shorten only the quiet interior of long gaps in a Mandarin narration."""

import math
import re
import struct
import subprocess
import wave


def soften(path):
    """Preserve short phrases, tails and breaths. Return measured edit counts."""
    scanned = subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostats", "-i", str(path),
         "-af", "silencedetect=noise=-46dB:d=0.62", "-f", "null", "-"],
        check=True, capture_output=True, text=True,
    ).stderr
    intervals = re.findall(r"silence_start: ([0-9.]+)[\s\S]*?silence_end: ([0-9.]+)", scanned)
    with wave.open(str(path), "rb") as audio:
        params = audio.getparams()
        pcm = audio.readframes(params.nframes)
    if (params.nchannels, params.sampwidth) != (1, 2):
        raise ValueError("El ajuste de locución requiere PCM mono de 16 bits")
    rate = params.framerate
    fade = round(rate * .010)
    max_peak = round(32768 * 10 ** (-46 / 20))
    cursor, removed, applied = 0, 0, 0
    output = bytearray()
    for a, b in intervals:
        start, end = round(float(a) * rate), round(float(b) * rate)
        if start < .10 * rate or end > params.nframes - .10 * rate:
            continue
        # Leave a longer rest for originally longer breaks; limit the change
        # in one edit and leave the trailing/leading speech waveform untouched.
        keep = min(.54, .40 + (end - start) / rate * .08)
        drop = min(round(rate * .55), end - start - round(keep * rate))
        left = (start + end - drop - fade) // 2
        right = left + drop
        peak = max(abs(sample) for (sample,) in struct.iter_unpack("<h", pcm[2 * left:2 * (right + fade)]))
        if peak > max_peak:
            continue
        output.extend(pcm[2 * cursor:2 * left])
        for i in range(fade):
            a_sample = struct.unpack_from("<h", pcm, 2 * (left + i))[0]
            b_sample = struct.unpack_from("<h", pcm, 2 * (right + i))[0]
            weight = (1 - math.cos(math.pi * i / (fade - 1))) / 2
            output.extend(struct.pack("<h", round((1 - weight) * a_sample + weight * b_sample)))
        cursor = right + fade
        removed += drop
        applied += 1
    if applied:
        output.extend(pcm[2 * cursor:])
        draft = path.with_suffix(".adjusting.wav")
        with wave.open(str(draft), "wb") as audio:
            audio.setparams(params)
            audio.writeframes(output)
        draft.replace(path)
    return {"gaps_shortened": applied, "removed_seconds": round(removed / rate, 3)}
