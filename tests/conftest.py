import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from reka_core.core.settings import AppSettings
from reka_core.infrastructure.persistence.in_memory import InMemoryStore, InMemoryUnitOfWork
from reka_core.infrastructure.persistence.sqlalchemy_uow import (
    SqlAlchemyUnitOfWork,
    create_session_factory,
)
from reka_core.infrastructure.queue.jobs import RedisJobQueue
from reka_core.infrastructure.storage.local import LocalFileStorage
from tests.fixtures.ifc_builder import build_ifc_bytes


@pytest.fixture
def ifc_rev1_bytes() -> bytes:
    return build_ifc_bytes(1)


@pytest.fixture
def ifc_rev2_bytes() -> bytes:
    return build_ifc_bytes(2)


@pytest.fixture
def in_memory_uow_factory():
    store = InMemoryStore()
    return lambda: InMemoryUnitOfWork(store)


@pytest.fixture
def recording_queue(monkeypatch):
    queue = []

    class _RecordingQueue:
        def enqueue_ifc_processing(self, model_version_id):
            queue.append(model_version_id)
            return f"recording-{len(queue)}"

    queue.client = _RecordingQueue()
    return queue


def make_client(tmp_path, uow_factory, job_queue, seed_demo=False, database_url="sqlite:///:memory:"):
    settings = AppSettings(
        database_url=database_url,
        create_tables_on_startup=True,
        seed_demo_data=seed_demo,
        storage_dir=str(tmp_path / "storage"),
    )
    storage = LocalFileStorage(str(tmp_path / "storage"))
    app = create_app(
        settings=settings,
        uow_factory=uow_factory,
        storage=storage,
        job_queue=job_queue,
    )
    return TestClient(app), app.state.container


@pytest.fixture
def api_client(tmp_path, in_memory_uow_factory):
    recording = []
    queue = type(
        "Q",
        (),
        {"enqueue_ifc_processing": lambda self, vid: recording.append(vid) or "job-1"},
    )()
    client, container = make_client(tmp_path, in_memory_uow_factory, queue, seed_demo=False)
    client.enqueued_jobs = recording
    client.container = container
    return client


@pytest.fixture
def seeded_client(tmp_path):
    store = InMemoryStore()
    uow_factory = lambda: InMemoryUnitOfWork(store)
    queue = type("Q", (), {"enqueue_ifc_processing": lambda self, vid: "job"})()
    client, container = make_client(tmp_path, uow_factory, queue, seed_demo=True)
    client.container = container
    return client


@pytest.fixture
def sqlite_uow_factory(tmp_path):
    url = f"sqlite:///{tmp_path / 'reka_test.db'}"
    session_factory = create_session_factory(url, create_tables=True)
    return lambda: SqlAlchemyUnitOfWork(session_factory)
