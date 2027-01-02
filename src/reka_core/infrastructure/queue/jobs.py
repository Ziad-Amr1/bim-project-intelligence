from concurrent.futures import ThreadPoolExecutor
import logging
from uuid import UUID

from reka_core.application.ports import JobQueue

logger = logging.getLogger(__name__)


class LocalThreadJobQueue(JobQueue):
    def __init__(self, process_ifc_callable, max_workers: int = 2) -> None:
        self._process_ifc = process_ifc_callable
        self._executor = ThreadPoolExecutor(
            max_workers=max(1, max_workers),
            thread_name_prefix="reka-ifc",
        )

    def enqueue_ifc_processing(self, model_version_id: UUID) -> str:
        job_id = f"local-{model_version_id.hex[:12]}"

        def _runner() -> None:
            try:
                self._process_ifc(model_version_id)
            except Exception:
                logger.exception("Background IFC processing failed for %s", model_version_id)

        self._executor.submit(_runner)
        return job_id

    def shutdown(self, wait: bool = False) -> None:
        self._executor.shutdown(wait=wait)


class RedisJobQueue(JobQueue):
    QUEUE_KEY = "reka:queue:process_ifc"

    def __init__(self, redis_url: str) -> None:
        self._redis_url = redis_url
        self._client = None

    def _get_client(self):
        if self._client is None:
            import redis

            self._client = redis.Redis.from_url(self._redis_url)
        return self._client

    def enqueue_ifc_processing(self, model_version_id: UUID) -> str:
        client = self._get_client()
        client.rpush(self.QUEUE_KEY, str(model_version_id))
        return f"redis-{model_version_id.hex[:12]}"
