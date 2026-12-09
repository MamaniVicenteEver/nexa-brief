"""Dispatch scheduled workflows using the existing profile worker lease."""

from __future__ import annotations

import asyncio

import structlog

from src.adapters.data.publication_factory import get_publication_components
from src.core.task_ownership import TaskLease
from src.schedule.adapters.agents import stop_editorial_workflows
from src.schedule.application.recordings import reconcile_batches
from src.schedule.application.series import materialize_series
from src.schedule.application.workflows import process_workflows

logger = structlog.get_logger(__name__)


async def workflow_loop(producer, recorder, publisher_getter) -> None:
    lease = TaskLease("runtime", "schedule-episodes")
    legacy_lease = TaskLease("runtime", "explicit-schedule-workflows")
    recovered_image_renders = False
    try:
        while True:
            if lease.acquire():
                if not recovered_image_renders:
                    try:
                        await get_publication_components().service.recover_pending_renders()
                    except Exception as exc:
                        logger.warning("image_render_recovery_failed", error_type=type(exc).__name__)
                    else:
                        recovered_image_renders = True
                try:
                    await process_workflows(producer, recorder, publisher_getter=publisher_getter, legacy=False)
                    await reconcile_batches(producer)
                    await materialize_series(producer)
                except Exception as exc:
                    logger.warning("schedule_workflow_tick_failed", error_type=type(exc).__name__)
            if legacy_lease.acquire():
                try:
                    await process_workflows(producer, recorder, publisher_getter=publisher_getter, legacy=True)
                except Exception as exc:
                    logger.warning("legacy_schedule_tick_failed", error_type=type(exc).__name__)
            await asyncio.sleep(5)
    finally:
        await stop_editorial_workflows()
        lease.release()
        legacy_lease.release()
