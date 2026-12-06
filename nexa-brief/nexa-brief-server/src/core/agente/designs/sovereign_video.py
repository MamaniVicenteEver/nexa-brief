"""Validate the exact video portions used by a Sovereign composition."""
from __future__ import annotations

import json
import math
import subprocess
from pathlib import Path


class VideoError(ValueError):
    def __init__(self, field, issue):
        self.field, self.issue = field, issue
        super().__init__(f'{field}: {issue}')


def validate(scene: dict, sources: dict[str, Path]) -> None:
    durations = {}
    for alias in scene.get('video_assets', []):
        path = sources.get(alias)
        if not isinstance(path, Path) or path.is_symlink() or not path.is_file():
            raise VideoError('clips.' + alias, 'El clip no está disponible en el proyecto')
        try:
            result = subprocess.run(['ffprobe', '-v', 'error', '-protocol_whitelist', 'file,pipe',
                                     '-select_streams', 'v:0', '-show_entries',
                                     'stream=codec_type:format=duration', '-of', 'json', str(path)],
                                    capture_output=True, text=True, timeout=30, check=False)
            info = json.loads(result.stdout)
            duration = float(info.get('format', {}).get('duration', 0))
            if result.returncode or not info.get('streams') or not math.isfinite(duration) or duration <= 0:
                raise ValueError('invalid video')
            durations[alias] = duration
        except (OSError, subprocess.TimeoutExpired, ValueError) as exc:
            raise VideoError('clips.' + alias, 'El clip no contiene video válido') from exc
    for i, shot in enumerate(scene['shots']):
        for j, layer in enumerate(shot['layers']):
            video = layer.get('video')
            if not video:
                continue
            alias = layer['asset']
            field = f'shots[{i}].layers[{j}].data'
            local_start = layer.get('t0', 0)
            local_end = layer.get('t1', shot['t1'] - shot['t0'])
            required_end = video['source_in'] + local_end - local_start
            if alias not in durations or required_end > durations[alias] + 1e-3:
                raise VideoError(field + '.source_in', 'El clip no tiene duración suficiente para la capa')
            if video.get('source_out', required_end) > durations[alias] + 1e-3:
                raise VideoError(field + '.source_out', 'La salida excede la duración del clip')
