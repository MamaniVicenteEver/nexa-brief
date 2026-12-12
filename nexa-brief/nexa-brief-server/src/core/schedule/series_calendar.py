"""Shared cut and calendar calculations for the web and MCP."""
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


def cuts(duration: int, *, count: int | None, target_ms: int, boundaries: list[int] | None) -> list[tuple[int, int]]:
    if boundaries is None:
        count = count if count is not None else max(2, (duration + target_ms - 1) // target_ms)
        if not 2 <= count <= 60:
            raise ValueError("Elige entre 2 y 60 partes.")
        boundaries = [duration * index // count for index in range(1, count)]
    if not 1 <= len(boundaries) < 60:
        raise ValueError("Elige entre 2 y 60 partes.")
    points = [0, *boundaries, duration]
    intervals = list(zip(points, points[1:]))
    if any(end - start < 1000 for start, end in intervals):
        raise ValueError("Los cortes deben estar en orden y dejar al menos un segundo por parte.")
    return intervals


def local_time(value: str, zone: ZoneInfo) -> datetime:
    try:
        stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        raise ValueError("Introduce una fecha y hora válidas.") from None
    if stamp.tzinfo is None:
        zoned = stamp.replace(tzinfo=zone)
        if zoned.astimezone(timezone.utc).astimezone(zone).replace(tzinfo=None) != stamp:
            raise ValueError("Esa hora no existe en la zona seleccionada.")
        if zoned.utcoffset() != zoned.replace(fold=1).utcoffset():
            raise ValueError("Esa hora es ambigua. Indica el desplazamiento UTC.")
        stamp = zoned
    return stamp.astimezone(timezone.utc)


def calendar(count: int, zone_name: str, first: str, interval_minutes: int,
             overrides: dict[int, str]) -> list[tuple[datetime, bool]]:
    try:
        zone = ZoneInfo(zone_name)
    except (ZoneInfoNotFoundError, ValueError):
        raise ValueError("Selecciona una zona horaria válida.") from None
    if any(index < 2 or index > count for index in overrides):
        raise ValueError("La fecha personalizada debe corresponder a una parte de la serie.")
    rows = [(local_time(first, zone), True)]
    for index in range(2, count + 1):
        previous = rows[-1][0]
        manual = index in overrides
        stamp = local_time(overrides[index], zone) if manual else previous + timedelta(minutes=interval_minutes)
        if stamp <= previous:
            raise ValueError(f"La parte {index} debe programarse después de la parte {index - 1}.")
        rows.append((stamp, manual))
    return rows
