import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from reka_core.core.settings import AppSettings
from reka_core.infrastructure.persistence.in_memory import InMemoryStore, InMemoryUnitOfWork


@pytest.fixture()
def client_factory(tmp_path):
    def _make(max_mb: int = 1) -> TestClient:
        store = InMemoryStore()
        settings = AppSettings(
            seed_demo_data=False,
            create_tables_on_startup=True,
            max_upload_size_mb=max_mb,
            storage_dir=str(tmp_path / f"storage_{max_mb}"),
        )
        app = create_app(
            settings=settings,
            uow_factory=lambda: InMemoryUnitOfWork(store),
        )
        client = TestClient(app)
        project_id = client.post(
            "/api/v1/projects", json={"name": "Limit Test", "code": "LIM"}
        ).json()["id"]
        client.project_id = project_id
        client.store = store
        return client

    return _make


def test_upload_over_limit_returns_413_before_parsing(client_factory):
    client = client_factory(max_mb=1)
    oversized = b"not an ifc header" + b"x" * (1024 * 1024)
    response = client.post(
        f"/api/v1/projects/{client.project_id}/models",
        files={"file": ("big.ifc", oversized, "application/octet-stream")},
        data={"source_model_identifier": "Big.rvt", "idempotency_key": "big-1"},
    )
    assert response.status_code == 413
    assert "maximum size" in response.json()["detail"]
    listing = client.get(f"/api/v1/projects/{client.project_id}/models")
    assert listing.status_code == 200
    assert listing.json() == []


def test_upload_empty_file_returns_422(client_factory):
    client = client_factory(max_mb=1)
    response = client.post(
        f"/api/v1/projects/{client.project_id}/models",
        files={"file": ("empty.ifc", b"", "application/octet-stream")},
        data={"source_model_identifier": "Empty.rvt", "idempotency_key": "empty-1"},
    )
    assert response.status_code == 422
    assert "empty" in response.json()["detail"].lower()
