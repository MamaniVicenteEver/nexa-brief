"""Limite de llamadas por usuario (ventana deslizante de un minuto)."""
from __future__ import annotations

import time
from collections import defaultdict, deque


class RateLimiter:
    def __init__(self, per_minute: int):
        self.per_minute = per_minute
        self._hits: dict[str, deque] = defaultdict(deque)

    def allow(self, user: str) -> bool:
        if self.per_minute <= 0:  # 0 = sin limite
            return True
        now = time.monotonic()
        hits = self._hits[user]
        while hits and now - hits[0] > 60:
            hits.popleft()
        if len(hits) >= self.per_minute:
            return False
        hits.append(now)
        return True
