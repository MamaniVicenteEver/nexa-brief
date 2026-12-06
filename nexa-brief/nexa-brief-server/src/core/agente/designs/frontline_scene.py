"""Data-only inputs for the existing Frontline compiler."""
from __future__ import annotations

import json
import math
import re
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator, model_validator

from src.core.sound_design.models import SoundMixPlan

Locale = Literal['en-US', 'es-419']
ImageId = Annotated[str, StringConstraints(pattern=r'^arc-[a-z0-9][a-z0-9-]{0,35}$')]
Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=36)]
CaptionText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=110)]


class Data(BaseModel):
    model_config = ConfigDict(extra='forbid', allow_inf_nan=False)

    @field_validator('title', 'subtitle', 'text', check_fields=False)
    @classmethod
    def reject_control_characters(cls, value):
        if isinstance(value, str) and re.search(r'[\x00-\x1f\x7f<>]', value):
            raise ValueError('unsupported characters')
        return value


class Shot(Data):
    seconds: float = Field(ge=2, le=28)
    title: Title | None = None
    subtitle: Title | None = None


class Archive(Shot):
    type: Literal['archive']
    image: ImageId


class Poster(Shot):
    type: Literal['poster']
    title: Title
    image: ImageId


class Gallery(Shot):
    type: Literal['gallery']
    images: list[ImageId] = Field(min_length=2, max_length=3)


class Map(Shot):
    type: Literal['map']
    title: Title
    longitude: float = Field(ge=-180, le=180)
    latitude: float = Field(ge=-79, le=79)
    countries: list[Annotated[str, StringConstraints(pattern=r'^[A-Z]{2}$')]] = Field(max_length=14)
    # Historical polygons are explicit. Modern outlines are a separate, labelled option.
    historical_area: list[tuple[float, float]] = Field(default_factory=list, max_length=36)

    @model_validator(mode='after')
    def check_areas(self):
        if self.historical_area and (len(self.historical_area) < 3 or any(
            not -180 <= lon <= 180 or not -80 <= lat <= 80 for lon, lat in self.historical_area
        )):
            raise ValueError('historical_area must be a polygon of longitude/latitude pairs')
        if self.countries and self.historical_area:
            raise ValueError('choose reference countries or a historical area')
        return self


StreetResourceId = Annotated[str, StringConstraints(pattern=r'^frontline-map-[a-f0-9]{20}$')]


class CurrentStreetMap(Data):
    source: Literal['current']
    name: Title
    bbox: tuple[float, float, float, float] = Field(
        description='Sector urbano [oeste, sur, este, norte] en grados. Centra el punto al que debe llegar la cámara.')

    @model_validator(mode='after')
    def urban_extent(self):
        west, south, east, north = self.bbox
        if not (-180 < west < east < 180 and -85 < south < north < 85 and
                (east - west) * math.cos(math.radians((south + north) / 2)) <= .18 and north - south <= .18):
            raise ValueError('bbox must describe a small urban area in west, south, east, north order')
        return self


class PreparedStreetMap(Data):
    source: Literal['prepared']
    resource_id: StreetResourceId


class StreetPlan(Shot):
    type: Literal['city_plan']
    map: Annotated[CurrentStreetMap | PreparedStreetMap, Field(discriminator='source')]
    darkness: float = Field(default=.65, ge=.65, le=.75,
                            description='Opacidad de la capa oscura, de 0.65 a 0.75. Usa 0.65 para preservar detalle.')


class Finale(Shot):
    type: Literal['finale']
    title: Title
    image: ImageId


class SetPortrait(Data):
    width: float | None = Field(default=None, gt=0)
    fovScale: float | None = Field(default=None, gt=0)
    fov: float | None = Field(default=None, gt=0, lt=180)


class ReusableSet(Shot):
    model_config = ConfigDict(populate_by_name=True)

    type: Literal['set']
    seconds: float = Field(ge=0.25, le=28, description='Duración del escenario en segundos.')
    component: Literal[
        'sets.three-years', 'sets.barbarossa', 'sets.typhoon', 'sets.casualties',
        'sets.stalingrad', 'sets.years', 'sets.allied', 'sets.seelow',
        'sets.explosions', 'sets.seelow-top', 'sets.assault-cuts', 'sets.offensive', 'sets.train',
        'sets.archive-1', 'sets.defenses', 'sets.banner', 'sets.target', 'sets.push',
        'sets.stamp-1945', 'sets.old-young-weak', 'sets.street-war', 'sets.berlin-map', 'sets.street-assault',
        'sets.archive-2', 'sets.reichstag-model', 'sets.photo-cards', 'sets.fast-cuts', 'sets.statue-bridge',
        'sets.diary', 'sets.archive-3', 'sets.bars-seelow', 'sets.tank', 'sets.paper-reichstag',
        'sets.insignia', 'sets.bombers', 'sets.bomber-close', 'sets.street-plan', 'sets.archive-dark',
        'sets.enter-berlin', 'sets.archive-4', 'sets.bars-through', 'sets.archive-5', 'sets.interior',
        'sets.hitler-dead', 'sets.arrow-down', 'sets.run-to', 'sets.archive-6', 'sets.victory',
    ] = Field(description='ID del escenario Frontline. Consulta sus parámetros en el catálogo de Showcase.')
    data: dict[str, Any] = Field(default_factory=dict, description=(
        'Datos del componente. Según el escenario admite target, caption, title, texts, images, flags, '
        'camera, beats, backdrops, clips, layers y territory. Los tiempos dentro de data son relativos al plano; '
        'en clips, shake.at es relativo al clip. '
        'Los datos predeterminados corresponden al demo histórico; personaliza textos, imágenes y lugares.'
    ))
    portrait: SetPortrait | None = Field(default=None, description='Ajuste vertical opcional. Si se omite usa el del escenario.')
    transition: dict[str, Any] | None = Field(default=None, alias='in', description='Transición opcional de entrada.')

    @field_validator('data', 'transition')
    @classmethod
    def json_values_only(cls, value):
        if value is not None:
            try:
                json.dumps(value, allow_nan=False)
            except (TypeError, ValueError) as exc:
                raise ValueError('se necesitan datos JSON válidos y finitos') from exc
        return value


class Caption(Data):
    start: float = Field(ge=0)
    end: float = Field(gt=0)
    text: CaptionText


class ScenePlan(Data):
    locale: Locale | None = None
    shots: list[Annotated[Archive | Poster | Gallery | Map | StreetPlan | ReusableSet | Finale, Field(discriminator='type')]] = Field(min_length=8, max_length=72)
    captions: list[Caption] = Field(default_factory=list, max_length=150)
    sound: SoundMixPlan = Field(default_factory=SoundMixPlan)
    narration: bool = True

    @model_validator(mode='after')
    def check_timeline(self):
        length = self.duration
        if not 120 <= length <= 600:
            raise ValueError('total duration must be 120–600 seconds')
        last_shot = self.shots[-1]
        victory_end = isinstance(last_shot, ReusableSet) and last_shot.component == 'sets.victory'
        if (not isinstance(last_shot, Finale) and not victory_end) or any(
            isinstance(shot, Finale) for shot in self.shots[:-1]
        ):
            raise ValueError('finish with finale or sets.victory; finale cannot appear earlier')
        last = 0
        for row in self.captions:
            if not last <= row.start < row.end <= length:
                raise ValueError('captions must be ordered, non-overlapping and within the video')
            last = row.end
        if any(cue.start + cue.duration > length for cue in self.sound.cues):
            raise ValueError('sound cue runs past the end of the video')
        return self

    @property
    def duration(self):
        return round(sum(shot.seconds for shot in self.shots), 4)


def _label(text, sub, at, end=None, *, size=64, y=230):
    labels = []
    for index, line in enumerate((text, sub)):
        if line is None:
            continue
        start = at + index * 0.35
        font_size = size if index == 0 else 32
        labels.append({
            'type': 'label', 'space': 'screen', 'text': line, 'font': 'display',
            'size': font_size, 'color': '#f2ede3', 'at': [0, y - index * size, 9],
            't0': start, 't1': end, 'tracking': 0.04, 'depthTest': False, 'distress': 0.1,
            'shadow': {'color': '#171311', 'blur': 15, 'y': 4},
            'in': {'at': start, 'dur': 0.55, 'from': {'opacity': 0}},
        })
    return labels


def story(plan, *, video_id, title, locale, audio, film, country_ids, street_maps=None):
    scenes = []
    start = 0.0
    for index, shot in enumerate(plan.shots, 1):
        end = round(start + shot.seconds, 4)
        portrait = {'width': 1270}
        if isinstance(shot, Archive):
            recipe, data = 'footage', {'clips': [{'t0': start, 'image': shot.image,
                'label': shot.title or shot.image, 'zoom': [1.03, 1.15],
                'layers': _label(shot.title, shot.subtitle, start + 0.6)}]}
        elif isinstance(shot, Poster):
            recipe, data = 'bars_title', {
                'image': shot.image, 'word': shot.title, 'kicker': shot.subtitle, 'x': 0,
                'size': min(125, 1370 / len(shot.title)), 'count': 4, 'thickness': 112,
            }
            portrait = {'width': 1430}
        elif isinstance(shot, Gallery):
            recipe, data = 'photo_cards', {
                'cards': [{'image': image, 't': i * 0.6, 'roll': -6 + 6 * i, 'w': 650, 'dx': 580}
                          for i, image in enumerate(shot.images)],
                'x0': -460, 'fromX': -360, 'toX': -360 + 520 * (len(shot.images) - 1),
            }
        elif isinstance(shot, Map):
            recipe = 'globe_sequence'
            portrait = {'fovScale': 1.12}
            beats = [{'beat': 'hud', 't': start + 0.4, 'text': shot.title,
                      'sub': shot.subtitle, 'y': 250, 'size': 66, 'subSize': 34}]
            if shot.countries or shot.historical_area:
                beats.insert(0, {'beat': 'territory', 't': start + 1, 'dur': 1.6,
                                 'countries': [country_ids[code] for code in shot.countries],
                                 'polygons': [shot.historical_area] if shot.historical_area else [],
                                 'alpha': 0.76})
            data = {'camera': [
                {'t': start, 'lon': shot.longitude, 'lat': shot.latitude, 'dist': 52, 'tilt': 7},
                {'t': end, 'lon': shot.longitude + 4, 'lat': shot.latitude, 'dist': 43, 'tilt': 12, 'ease': 'inOut'},
            ], 'beats': beats}
        elif isinstance(shot, StreetPlan):
            recipe = 'city_plan'
            data = {'streetMap': (street_maps or {})[index - 1], 'darkness': shot.darkness,
                    'label': shot.title or ''}
            portrait = None
        elif isinstance(shot, ReusableSet):
            recipe, data = shot.component, shot.data
            portrait = shot.portrait.model_dump(exclude_none=True) if shot.portrait else None
        else:
            thanks = {'en-US': 'THANK YOU FOR WATCHING', 'es-419': 'GRACIAS POR VER'}[locale]
            recipe, data = 'finale', {
                'image': shot.image, 'holdImage': True,
                'closingLayers': _label(shot.title, shot.subtitle, start + 0.8, end - 3.5, size=60, y=-120)
                + _label(thanks, 'NOTEVISUAL', end - 3.4, size=40, y=-190),
            }
            if shot.seconds < 6:
                raise ValueError('finale needs at least 6 seconds')
        scene = {'id': f's{index:02d}', 'label': shot.title or shot.type, 'recipe': recipe,
                 't0': start, 't1': end, 'data': data}
        if portrait:
            scene['portrait'] = portrait
        if isinstance(shot, ReusableSet) and shot.transition is not None:
            scene['in'] = shot.transition
        scenes.append(scene)
        start = end
    return {'id': video_id, 'title': title, 'locale': locale, 'duration': plan.duration,
            'audio': audio, 'art': 'media', 'film': film, 'finish': {'look': 'archive'},
            'aliases': {}, 'scenes': scenes,
            'captions': {'style': {'size': 30, 'y': -470},
                         'items': [{'t0': item.start, 't1': item.end, 'text': item.text} for item in plan.captions]}}


def schema():
    return json.loads(json.dumps(ScenePlan.model_json_schema(), allow_nan=False))
