import logging
import time
from uuid import UUID

from reka_core.domain.models.entities import ModelVersionStatus
from reka_core.infrastructure.queue.jobs import RedisJobQueue

logger = logging.getLogger(__name__)


class WorkerQueue:
    def __init__(self, redis_url: str | None = None) -> None:
        self.redis_url = redis_url
        self._redis_client = None

    def _get_redis_client(self):
        if not self.redis_url:
            return None
        if self._redis_client is None:
            import redis

            self._redis_client = redis.Redis.from_url(
                self.redis_url,
                socket_connect_timeout=5,
                retry_on_timeout=True,
            )
        return self._redis_client

    def close(self) -> None:
        if self._redis_client is not None:
            try:
                self._redis_client.close()
            except Exception:
                logger.debug("Ignoring error while closing Redis client", exc_info=True)
            finally:
                self._redis_client = None

    def _execute_safely(self, container, model_version_id: UUID) -> bool:
        try:
            container.process_ifc_job.execute(model_version_id)
            return True
        except Exception:
            logger.exception("IFC job failed for model_version_id=%s", model_version_id)
            return False

    def run_once(self, container, redis_block_seconds: int = 0) -> int:
        processed = 0
        if self.redis_url:
            try:
                client = self._get_redis_client()
                deadline_attempts = 10000
                while deadline_attempts > 0:
                    deadline_attempts -= 1
                    timeout = (
                        redis_block_seconds
                        if deadline_attempts == 9999 and redis_block_seconds
                        else None
                    )
                    if timeout:
                        item = client.blpop(RedisJobQueue.QUEUE_KEY, timeout=timeout)
                        raw = item[1] if item else None
                    else:
                        raw = client.lpop(RedisJobQueue.QUEUE_KEY)
                    if not raw:
                        break
                    try:
                        model_version_id = UUID(raw.decode() if isinstance(raw, bytes) else raw)
                    except ValueError:
                        logger.warning("Skipping malformed queue payload: %r", raw)
                        continue
                    if self._is_queued(container, model_version_id):
                        if self._execute_safely(container, model_version_id):
                            processed += 1
            except Exception:
                logger.exception("Redis poll error; resetting connection and falling back to DB sweep")
                self.close()

        with container.uow_factory() as uow:
            queued = uow.models.list_versions_by_status(ModelVersionStatus.QUEUED)
        for version in queued:
            if self._execute_safely(container, version.id):
                processed += 1
        return processed

    @staticmethod
    def _is_queued(container, model_version_id: UUID) -> bool:
        with container.uow_factory() as uow:
            version = uow.models.get_version(model_version_id)
        return version is not None and version.status == ModelVersionStatus.QUEUED

    def run_forever(self, container, poll_seconds: int = 5) -> None:
        try:
            while True:
                processed = self.run_once(
                    container,
                    redis_block_seconds=poll_seconds if self.redis_url else 0,
                )
                if processed == 0 and not self.redis_url:
                    time.sleep(poll_seconds)
        except KeyboardInterrupt:
            logger.info("Worker received interrupt signal; shutting down cleanly.")
        finally:
            self.close()
