import importlib.util
from pathlib import Path

import pytest

from reka_core.infrastructure.persistence.in_memory import InMemoryStore, InMemoryUnitOfWork
from reka_core.infrastructure.persistence.sqlalchemy_uow import (
    SqlAlchemyUnitOfWork,
    create_session_factory,
)


def _load_worker_queue_class():
    worker_queue_path = (
        Path(__file__).resolve().parents[2] / "apps" / "worker" / "app" / "queue.py"
    )
    spec = importlib.util.spec_from_file_location("reka_worker_queue", worker_queue_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.WorkerQueue


@pytest.mark.parametrize("backend", ["in_memory", "sqlite"])
def test_full_ifc_pipeline_upload_worker_parse_qto_quality_compare(
    tmp_path, ifc_rev1_bytes, ifc_rev2_bytes, backend
):
    from app.main import create_app
    from fastapi.testclient import TestClient
    from reka_core.core.settings import AppSettings
    from reka_core.infrastructure.storage.local import LocalFileStorage

    if backend == "in_memory":
        store = InMemoryStore()
        uow_factory = lambda: InMemoryUnitOfWork(store)
    else:
        sf = create_session_factory(f"sqlite:///{tmp_path / 'pipeline.db'}", create_tables=True)
        uow_factory = lambda: SqlAlchemyUnitOfWork(sf)

    enqueued = []
    queue = type(
        "Q",
        (),
        {"enqueue_ifc_processing": lambda self, vid: enqueued.append(vid) or "job"},
    )()
    settings = AppSettings(
        seed_demo_data=False,
        create_tables_on_startup=True,
        storage_dir=str(tmp_path / "storage"),
    )
    app = create_app(
        settings=settings,
        uow_factory=uow_factory,
        storage=LocalFileStorage(str(tmp_path / "storage")),
        job_queue=queue,
    )
    client = TestClient(app)
    container = app.state.container

    project_id = client.post("/api/v1/projects", json={"name": "Pipeline Test", "code": "PIPE"}).json()["id"]

    upload1 = client.post(
        f"/api/v1/projects/{project_id}/models",
        files={"file": ("rev1.ifc", ifc_rev1_bytes, "application/octet-stream")},
        data={
            "source_application": "Autodesk Revit 2026",
            "source_model_identifier": "TowerB_ARC.rvt",
            "idempotency_key": "pipe-rev1",
            "model_version_label": "Rev 1",
        },
    )
    assert upload1.status_code == 202, upload1.text
    v1_id = upload1.json()["model_version_id"]
    assert upload1.json()["status"] == "queued"
    assert len(enqueued) == 1

    # API returned immediately; worker processes asynchronously
    worker = _load_worker_queue_class()(redis_url=None)
    processed_count = worker.run_once(container)
    assert processed_count == 1

    v1_detail = client.get(f"/api/v1/model-versions/{v1_id}").json()
    assert v1_detail["status"] == "processed"
    assert v1_detail["ifc_schema"] == "IFC4"
    assert v1_detail["progress"] == 100.0

    elements = client.get(f"/api/v1/model-versions/{v1_id}/elements").json()
    assert elements["total"] == 12  # 6 walls + 4 doors + 2 slabs
    wall = next(e for e in elements["items"] if e["global_id"] and e["name"] == "Basic Wall 1")
    assert wall["level_name"] == "Level 1"
    assert wall["is_external"] is True
    assert "Concrete C30/37" in wall["material_names"]

    quantities = client.get(f"/api/v1/model-versions/{v1_id}/quantities").json()
    items = quantities if isinstance(quantities, list) else quantities.get("items", [])
    assert len(items) > 0
    lengths = [q for q in items if q["kind"] == "length"]
    assert lengths and all(q["unit"] == "m" for q in lengths)

    findings = client.get(f"/api/v1/model-versions/{v1_id}/quality-findings").json()
    assert findings["total"] == len(findings["items"])
    rules = {f["rule_id"] for f in findings["items"]}
    assert "IDS-REQUIRED-PROPERTY" in rules
    assert "MODEL-MISSING-TYPE" in rules
    assert "QTO-MISSING-QUANTITIES" in rules

    overview = client.get(f"/api/v1/projects/{project_id}/overview").json()
    assert overview["kpis"]["total_elements"] == 12
    assert overview["versions_count"] == 1
    assert any(v["status"] == "processed" for v in overview["recent_versions"])

    # Upload revision 2 of the same source model
    upload2 = client.post(
        f"/api/v1/projects/{project_id}/models",
        files={"file": ("rev2.ifc", ifc_rev2_bytes, "application/octet-stream")},
        data={
            "source_application": "Autodesk Revit 2026",
            "source_model_identifier": "TowerB_ARC.rvt",
            "idempotency_key": "pipe-rev2",
            "model_version_label": "Rev 2",
        },
    )
    assert upload2.status_code == 202
    v2_id = upload2.json()["model_version_id"]

    # Re-uploading same idempotency key returns the existing version
    dup = client.post(
        f"/api/v1/projects/{project_id}/models",
        files={"file": ("rev2.ifc", ifc_rev2_bytes, "application/octet-stream")},
        data={
            "source_application": "Autodesk Revit 2026",
            "source_model_identifier": "TowerB_ARC.rvt",
            "idempotency_key": "pipe-rev2",
        },
    )
    assert dup.json()["model_version_id"] == v2_id

    assert _load_worker_queue_class()(redis_url=None).run_once(container) == 1

    compare = client.get(f"/api/v1/model-versions/{v1_id}/compare/{v2_id}")
    assert compare.status_code == 200, compare.text
    cmp_data = compare.json()
    # Rev 2 removes wall-3, adds wall-7 and wall-new-8 -> net +1 wall (7 vs 6)
    assert cmp_data["removed_count"] == 1
    assert cmp_data["added_count"] == 2
    assert cmp_data["changed_count"] >= 2  # wall-1 moved to Level 2, wall-2 IsExternal changed
    assert cmp_data["unchanged_count"] > 0
