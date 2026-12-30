import ast
import threading
from pathlib import Path
from unittest.mock import MagicMock, patch
from uuid import uuid4

from reka_core.application.ingestion.dto import UploadIfcCommand
from reka_core.application.ingestion.upload_ifc import UploadIfcModelUseCase
from reka_core.application.ports import JobQueue
from reka_core.bootstrap import AppContainer
from reka_core.core.settings import AppSettings
from reka_core.domain.projects.entities import Project
from reka_core.infrastructure.persistence.in_memory import (
    InMemoryJobQueue,
    InMemoryStore,
    InMemoryUnitOfWork,
)
from reka_core.infrastructure.queue.jobs import LocalThreadJobQueue, RedisJobQueue
from reka_core.infrastructure.storage.local import LocalFileStorage

IFC_BYTES = b"ISO-10303-21;\nHEADER;\nFILE_SCHEMA(('IFC2X3'));\nENDSEC;\n"


def test_job_queue_implementations_conform_to_port_at_runtime():
    local_q = LocalThreadJobQueue(lambda _vid: None)
    redis_q = RedisJobQueue("redis://localhost:6379/0")
    memory_q = InMemoryJobQueue()

    assert issubclass(LocalThreadJobQueue, JobQueue)
    assert issubclass(RedisJobQueue, JobQueue)
    for q in (local_q, redis_q, memory_q):
        assert isinstance(q, JobQueue)


def test_application_and_domain_layers_have_zero_framework_or_infra_imports():
    src_root = Path(__file__).resolve().parents[2] / "src" / "reka_core"
    forbidden_prefixes = ("reka_core.infrastructure", "fastapi", "sqlalchemy", "redis", "ifcopenshell")

    offenders = []
    for layer in ("application", "domain"):
        for py_file in (src_root / layer).rglob("*.py"):
            tree = ast.parse(py_file.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                modules = []
                if isinstance(node, ast.Import):
                    modules = [alias.name for alias in node.names]
                elif isinstance(node, ast.ImportFrom) and node.module:
                    modules = [node.module]
                for mod in modules:
                    if mod.startswith(forbidden_prefixes):
                        offenders.append(f"{py_file.relative_to(src_root)} -> {mod}")

    assert offenders == []


def test_use_case_works_with_pure_structural_queue_without_inheritance(tmp_path):
    class ExternalBrokerQueue:
        def __init__(self):
            self.received = []

        def enqueue_ifc_processing(self, model_version_id):
            self.received.append(model_version_id)
            return "external-1"

    store = InMemoryStore()
    uow_factory = lambda: InMemoryUnitOfWork(store)
    project = Project(name="Arch Test", code="ARCH")
    with uow_factory() as uow:
        uow.projects.add(project)
        uow.commit()

    external_queue = ExternalBrokerQueue()
    assert isinstance(external_queue, JobQueue)

    use_case = UploadIfcModelUseCase(
        uow_factory,
        LocalFileStorage(str(tmp_path / "storage")),
        external_queue,
    )
    version = use_case.execute(
        UploadIfcCommand(
            project_id=project.id,
            file_name="model.ifc",
            content=IFC_BYTES,
            source_application="Revit",
            source_model_identifier="ARC",
            idempotency_key="k1",
        )
    )
    assert external_queue.received == [version.id]
    assert version.status.value == "queued"


def test_app_container_selects_queue_by_config_and_honours_injection(tmp_path):
    base = dict(
        database_url=f"sqlite:///{tmp_path / 'c.db'}",
        storage_dir=str(tmp_path / "storage"),
        seed_demo_data=False,
        create_tables_on_startup=True,
    )
    local_container = AppContainer(AppSettings(**base, redis_url=None))
    assert isinstance(local_container.job_queue, LocalThreadJobQueue)

    redis_container = AppContainer(AppSettings(**base, redis_url="redis://localhost:6379/15"))
    assert isinstance(redis_container.job_queue, RedisJobQueue)

    custom_queue = MagicMock(spec=JobQueue)
    injected_container = AppContainer(
        AppSettings(**base, redis_url="redis://localhost:6379/15"),
        job_queue=custom_queue,
    )
    assert injected_container.job_queue is custom_queue
    assert injected_container.upload_ifc._job_queue is custom_queue


def test_redis_job_queue_enqueues_to_expected_key_via_mock_without_network():
    fake_client = MagicMock()
    with patch("redis.Redis.from_url", return_value=fake_client) as from_url:
        queue = RedisJobQueue("redis://example-host:6379/2")
        vid = uuid4()
        job_id = queue.enqueue_ifc_processing(vid)

    from_url.assert_called_once_with("redis://example-host:6379/2")
    fake_client.rpush.assert_called_once_with(RedisJobQueue.QUEUE_KEY, str(vid))
    assert job_id == f"redis-{vid.hex[:12]}"


def test_local_thread_queue_isolates_failures_and_reports_completion():
    done = threading.Event()

    def flaky_handler(vid):
        try:
            raise RuntimeError("simulated parse failure")
        finally:
            done.set()

    queue = LocalThreadJobQueue(flaky_handler)
    vid = uuid4()
    job_id = queue.enqueue_ifc_processing(vid)

    assert job_id.startswith("local-")
    assert done.wait(timeout=5.0)
