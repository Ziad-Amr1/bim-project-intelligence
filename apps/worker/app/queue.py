from uuid import UUID

from reka_core.domain.models.entities import ModelVersionStatus
from reka_core.infrastructure.queue.jobs import RedisJobQueue


class WorkerQueue:
    def __init__(self, redis_url: str | None = None) -> None:
        self.redis_url = redis_url

    def run_once(self, container, redis_block_seconds: int = 0) -> int:
        processed = 0
        if self.redis_url:
            import redis

            client = redis.Redis.from_url(self.redis_url)
            deadline_attempts = 10000
            while deadline_attempts > 0:
                deadline_attempts -= 1
                timeout = redis_block_seconds if deadline_attempts == 9999 and redis_block_seconds else None
                if timeout:
                    item = client.blpop(RedisJobQueue.QUEUE_KEY, timeout=timeout)
                    raw = item[1] if item else None
                else:
                    raw = client.lpop(RedisJobQueue.QUEUE_KEY)
                if not raw:
                    break
                model_version_id = UUID(raw.decode() if isinstance(raw, bytes) else raw)
                if self._is_queued(container, model_version_id):
                    container.process_ifc_job.execute(model_version_id)
                    processed += 1

        with container.uow_factory() as uow:
            queued = uow.models.list_versions_by_status(ModelVersionStatus.QUEUED)
        for version in queued:
            container.process_ifc_job.execute(version.id)
            processed += 1
        return processed

    @staticmethod
    def _is_queued(container, model_version_id: UUID) -> bool:
        with container.uow_factory() as uow:
            version = uow.models.get_version(model_version_id)
        return version is not None and version.status == ModelVersionStatus.QUEUED

    def run_forever(self, container, poll_seconds: int = 5) -> None:
        import time

        while True:
            processed = self.run_once(container)
            if processed == 0:
                time.sleep(poll_seconds)
