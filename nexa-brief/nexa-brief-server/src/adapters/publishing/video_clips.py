"""Probe recordings and create independently playable clips."""
from __future__ import annotations

import asyncio
import json
from pathlib import Path
from uuid import uuid4


async def _run(*args: str, timeout: int) -> bytes:
    proc = await asyncio.create_subprocess_exec(
        *args, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
    )
    try:
        stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout)
    except (asyncio.CancelledError, TimeoutError):
        if proc.returncode is None:
            proc.kill()
        await proc.communicate()
        raise
    if proc.returncode:
        raise ValueError(f"Error de video: {stderr.decode(errors='replace')[-500:].strip()}")
    return stdout


async def inspect_video(path: Path) -> dict:
    payload = await _run(
        "ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json",
        str(path), timeout=20,
    )
    info = json.loads(payload)
    video = next((row for row in info.get("streams", [])
                  if row["codec_type"] == "video" and not row.get("disposition", {}).get("attached_pic")), None)
    try:
        duration = round(float(info["format"]["duration"]) * 1000)
        width, height = int(video["width"]), int(video["height"])
    except (KeyError, ValueError, TypeError, OverflowError):
        raise ValueError("No se pudo determinar la duración y el formato de la grabación.") from None
    if duration <= 0 or min(width, height) <= 0:
        raise ValueError("La grabación no contiene un video reproducible.")
    rotation = next((item.get("rotation", 0) for item in video.get("side_data_list", [])
                     if "rotation" in item), 0)
    if int(rotation) % 180 == 90:
        width, height = height, width
    return {"duration_ms": duration, "width": width, "height": height,
            "audio": any(row["codec_type"] == "audio" for row in info["streams"])}


async def make_clip(source: Path, destination: Path, start_ms: int, end_ms: int, *, audio: bool) -> None:
    temporary = destination.with_name(f".{destination.stem}-{uuid4().hex}.mp4")
    try:
        await _run(
            "ffmpeg", "-nostdin", "-v", "error", "-threads", "2",
            "-ss", f"{start_ms / 1000:.3f}", "-i", str(source),
            "-t", f"{(end_ms - start_ms) / 1000:.3f}", "-map", "0:V:0", "-map", "0:a:0?",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-threads", "2",
            "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart",
            str(temporary), timeout=1800,
        )
        result = await inspect_video(temporary)
        if result["audio"] != audio or abs(result["duration_ms"] - (end_ms - start_ms)) > 150:
            raise ValueError("El clip generado no conserva la duración o el audio esperado.")
        temporary.replace(destination)
    finally:
        temporary.unlink(missing_ok=True)
