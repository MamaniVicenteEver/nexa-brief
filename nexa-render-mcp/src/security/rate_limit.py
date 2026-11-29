"""Per-user request limits using a one-minute sliding window."""
from __future__ import annotations

import time
from collections import defaultdict, deque


class RateLimiter:
    def __init__(self, requests_per_minute: int):
        self.requests_per_minute = requests_per_minute
        self._hits: dict[str, deque] = defaultdict(deque)

    def allow(self, user: str) -> bool:
        if self.requests_per_minute <= 0:  # 0 means unlimited.
            return True
        now = time.monotonic()
        hits = self._hits[user]
        while hits and now - hits[0] > 60:
            hits.popleft()
        if len(hits) >= self.requests_per_minute:
            return False
        hits.append(now)
        return True
