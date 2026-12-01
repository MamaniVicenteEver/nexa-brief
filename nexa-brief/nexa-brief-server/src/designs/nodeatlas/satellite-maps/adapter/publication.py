"""Satellite maps publication responsibilities."""

from __future__ import annotations




async def deliver_publication(producer, rec, body: dict) -> dict:
    from src.core.agente.designs import atlas_publication
    return await atlas_publication.deliver(producer, rec, body)
