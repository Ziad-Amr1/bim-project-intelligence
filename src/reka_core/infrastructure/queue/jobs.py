import logging
from uuid import UUID

from reka_core.application.ports import JobQueue

logger = logging.getLogger(__name__)


class LocalThreadJobQueue(JobQueue):
    def __init__(self, process_ifc_callable) -> None:
        self._process_ifc = process_ifc_callable

    def enqueue_ifc_processing(self, model_version_id: UUID) -> str:
        import threading

        job_id = f"local-{model_version_id.hex[:12]}"

        def _runner() -> None:
            try:
                self._process_ifc(model_version_id)
            except Exception:
                logger.exception("Background IFC processing failed for %s", model_version_id)

        thread = threading.Thread(target=_runner, name=f"reka-ifc-{job_id}", daemon=True)
        thread.start()
        return job_id


class RedisJobQueue(JobQueue):
    QUEUE_KEY = "reka:queue:process_ifc"

    def __init__(self, redis_url: str) -> None:
        self._redis_url = redis_url

    def enqueue_ifc_processing(self, model_version_id: UUID) -> str:
        import redis

        client = redis.Redis.from_url(self._redis_url)
        client.rpush(self.QUEUE_KEY, str(model_version_id))
        return f"redis-{model_version_id.hex[:12]}"
