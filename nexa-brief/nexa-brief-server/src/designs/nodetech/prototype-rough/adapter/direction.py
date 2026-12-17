"""Dirección editorial de PROTOTIPO. Se decide antes de buscar fuentes."""
from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationError

from src.core.agente.flow import StageError, clean

Phrase = Annotated[str, StringConstraints(strip_whitespace=True, min_length=8, max_length=180)]
Score = Annotated[int, Field(strict=True, ge=1, le=5)]


class Angle(BaseModel):
    model_config = ConfigDict(extra="forbid")
    angle: Phrase
    audience: Phrase
    curiosity: Score
    usefulness: Score
    demonstration: Score

    @property
    def score(self):
        return self.curiosity + self.usefulness + self.demonstration


class Direction(BaseModel):
    model_config = ConfigDict(extra="forbid")
    angles: list[Angle] = Field(min_length=2, max_length=3)
    chosen: Annotated[int, Field(strict=True, ge=1, le=3)]
    why: Phrase
    promise: Phrase
    example: Phrase
    investigate: list[Phrase] = Field(min_length=1, max_length=5)
    omit: list[Phrase] = Field(min_length=1, max_length=4)
    cover: Phrase


def budget(record):
    minutes = float(record.get("target_minutes") or 10)
    return {"minutes": minutes, "max_topics": 1 if minutes <= 2 else 2 if minutes <= 5 else 3 if minutes <= 10 else 5,
            "words_per_minute": 130, "demonstration_seconds": min(24, round(6 * minutes))}


def validate_direction(record, raw):
    try:
        plan = Direction.model_validate(raw)
    except ValidationError as exc:
        raise StageError([{"campo": ".".join(map(str, e["loc"])), "problema": e["msg"]}
                          for e in exc.errors()[:12]]) from None
    limit = budget(record)["max_topics"]
    errors = []
    for name, texts in (("angles", [a.angle for a in plan.angles]), ("investigate", plan.investigate)):
        if len({" ".join(t.casefold().split()) for t in texts}) != len(texts):
            errors.append({"campo": name, "problema": "Elige propuestas distintas."})
    if plan.chosen > len(plan.angles) or plan.angles[plan.chosen-1].score != max(a.score for a in plan.angles):
        errors.append({"campo": "chosen", "problema": "Elige por posición desde 1 el enfoque con mayor suma."})
    if len(plan.investigate) > limit:
        errors.append({"campo": "investigate", "problema": f"Para esta duración desarrolla como máximo {limit} puntos."})
    if errors:
        raise StageError(errors)
    for text in [plan.why, plan.promise, plan.example, plan.cover, *plan.investigate, *plan.omit,
                 *(v for a in plan.angles for v in (a.angle, a.audience))]:
        clean(text, "direction", max_len=180)
    return plan.model_dump()


def selected(plan):
    winner = plan["angles"][plan["chosen"]-1]
    return {"angle": winner["angle"], "audience": winner["audience"],
            **{k: plan[k] for k in ("why", "promise", "example", "investigate", "omit", "cover")}}


ACTS = {
    "golpe": "Abre con lo que tú puedes probar. Una cifra verificada en su unidad y una consecuencia visible.",
    "miedo": "Haz que algo concreto esté en juego en esa tarea. Evita amenazas genéricas al empleo.",
    "estudio": "Muestra qué se probó y en qué condiciones. Nombra la fuente sin recitar bibliografía.",
    "giro": "Haz visible el límite o el fallo que cambia el resultado.",
    "verdad": "Explica el mecanismo paso a paso en el mismo ejemplo. Compara versiones equivalentes si hay evidencia.",
    "que_hacer": "Vuelve a la tarea del inicio y di qué probarías y qué revisarías tú.",
    "pregunta": "Retoma esa decisión en voz baja y natural. Da dos opciones y deja que el espectador elija.",
}


def check_dialogue(rows):
    import re
    close = rows[-1]
    question = close.get("on_screen_question", "").strip()
    text = close["text"].strip()
    errors = []
    if (not re.fullmatch(r"¿[^¿?]+\?", question) or not text.endswith(question)
            or len(text[:-len(question)].split()) < 5 or text.count("?") != 1
            or any(row.get("on_screen_question") for row in rows[:-1])):
        errors.append({"campo": "on_screen_question", "problema":
                       "Cierra con una frase puente sobre el caso y luego una sola pregunta oral idéntica a la de pantalla."})
    if not re.search(r"\b[oOuU]\b", text) or re.search(
            r"\b(ahora te pregunto|déja(?:me|nos) (?:tu|un) comentario|quiero leerte|comenta abajo|la pregunta es)\b", text, re.I):
        errors.append({"campo": "cierre", "problema": "Partiendo del ejemplo ofrece dos alternativas con «o», sin anunciar la pregunta ni pedir comentarios."})
    for row in rows:
        if any(len(sentence.split()) > 38 for sentence in re.split(r"[.!?…]+\s+", row["text"])):
            errors.append({"campo": row["id"], "problema": "Divide las frases de más de 38 palabras en ideas que se puedan decir de un aliento."})
    if errors:
        raise StageError(errors[:10])
