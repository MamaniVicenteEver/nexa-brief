"""Share identical concurrent reads without retaining stale results."""

from __future__ import annotations

import asyncio
from functools import partial


class ConcurrentReads:
    def __init__(self):
        self._pending = {}

    async def run(self, operation, **kwargs):
        key = (operation, *sorted(kwargs.items()))
        task = self._pending.get(key)
        if task is None:
            task = asyncio.create_task(asyncio.to_thread(partial(operation, **kwargs)))
            self._pending[key] = task

            def forget(finished):
                if self._pending.get(key) is finished:
                    del self._pending[key]
                if not finished.cancelled():
                    finished.exception()

            task.add_done_callback(forget)
        # One cancelled request must not cancel work shared with another client.
        return await asyncio.shield(task)
