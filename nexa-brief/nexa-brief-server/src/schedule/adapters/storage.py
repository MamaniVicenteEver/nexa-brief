"""Read both generations of episodes while keeping new writes away from old workers."""

from src.core.data import collection
from src.core.ports.data_port import Record, Where

EPISODES = "schedule_episodes"
LEGACY_WORKFLOWS = "schedule_workflows"


class EpisodeRepository:
    def list(self, where: Where | None = None) -> list[Record]:
        return collection(EPISODES).list(where) + collection(LEGACY_WORKFLOWS).list(where)

    def first(self, where: Where) -> Record | None:
        return collection(EPISODES).first(where) or collection(LEGACY_WORKFLOWS).first(where)

    def get(self, key: str) -> Record | None:
        return collection(EPISODES).get(key) or collection(LEGACY_WORKFLOWS).get(key)

    async def insert(self, record: Record) -> Record:
        return await collection(EPISODES).insert(record)

    async def update(self, key: str, fields: Record, *, only_if: Where | None = None) -> Record | None:
        store = collection(EPISODES)
        if store.get(key) is None:
            store = collection(LEGACY_WORKFLOWS)
        return await store.update(key, fields, only_if=only_if)


episodes = EpisodeRepository()
