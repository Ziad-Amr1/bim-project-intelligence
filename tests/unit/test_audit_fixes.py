from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest

from reka_core.application.analytics.compare_versions import CompareModelVersionsUseCase
from reka_core.application.validation.run_quality_checks import RunQualityChecksUseCase
from reka_core.domain.elements.entities import Element, PropertyValue
from reka_core.domain.models.entities import Model, ModelVersion, ModelVersionStatus
from reka_core.domain.projects.entities import Project
from reka_core.infrastructure.persistence.in_memory import InMemoryStore, InMemoryUnitOfWork
from reka_core.infrastructure.storage.local import LocalFileStorage, StorageSecurityError


def test_quality_checks_cover_ifc_wall_standard_case():
    store = InMemoryStore()
    uow_factory = lambda: InMemoryUnitOfWork(store)
    project = Project(name="P", code="P1")
    model = Model(project_id=project.id, name="M", source_model_identifier="m.rvt")
    version = ModelVersion(
        model_id=model.id,
        version_label="Rev 1",
        source_application="Revit",
        file_name="m.ifc",
        file_hash="abc",
        idempotency_key="k1",
        status=ModelVersionStatus.PROCESSED,
    )
    wall = Element(
        model_version_id=version.id,
        global_id="wall-std-1",
        ifc_entity_type="IfcWallStandardCase",
        category="Walls",
        name="Standard Wall",
        type_name="Basic Wall",
        level_name="L1",
    )
    with uow_factory() as uow:
        uow.projects.add(project)
        uow.models.add_model(model)
        uow.models.add_version(version)
        uow.elements.replace_for_version(version.id, [wall])
        uow.commit()

    findings = RunQualityChecksUseCase(uow_factory).execute(version.id)
    rule_ids = [f.rule_id for f in findings]
    assert "IDS-REQUIRED-PROPERTY" in rule_ids


def test_compare_versions_includes_field_diffs_with_before_after():
    store = InMemoryStore()
    uow_factory = lambda: InMemoryUnitOfWork(store)
    project = Project(name="P", code="P2")
    model = Model(project_id=project.id, name="M", source_model_identifier="m.rvt")
    v1 = ModelVersion(
        model_id=model.id,
        version_label="Rev 1",
        source_application="Revit",
        file_name="m1.ifc",
        file_hash="h1",
        idempotency_key="k1",
        status=ModelVersionStatus.PROCESSED,
    )
    v2 = ModelVersion(
        model_id=model.id,
        version_label="Rev 2",
        source_application="Revit",
        file_name="m2.ifc",
        file_hash="h2",
        idempotency_key="k2",
        status=ModelVersionStatus.PROCESSED,
    )
    e1 = Element(
        model_version_id=v1.id,
        global_id="gid-1",
        ifc_entity_type="IfcWall",
        category="Walls",
        name="Wall A",
        type_name="Type 1",
        level_name="L1",
        properties=[PropertyValue(pset_name="Pset_WallCommon", name="FireRating", value="60")],
    )
    e2 = Element(
        model_version_id=v2.id,
        global_id="gid-1",
        ifc_entity_type="IfcWall",
        category="Walls",
        name="Wall A",
        type_name="Type 2",
        level_name="L1",
        properties=[PropertyValue(pset_name="Pset_WallCommon", name="FireRating", value="90")],
    )
    with uow_factory() as uow:
        uow.projects.add(project)
        uow.models.add_model(model)
        uow.models.add_version(v1)
        uow.models.add_version(v2)
        uow.elements.replace_for_version(v1.id, [e1])
        uow.elements.replace_for_version(v2.id, [e2])
        uow.commit()

    cmp = CompareModelVersionsUseCase(uow_factory).execute(v1.id, v2.id)
    assert cmp.changed_count == 1
    change = cmp.changes[0]
    diffs_by_field = {d.field: (d.old_value, d.new_value) for d in change.field_diffs}
    assert diffs_by_field["type_name"] == ("Type 1", "Type 2")
    assert diffs_by_field["property:Pset_WallCommon.FireRating"] == ("60", "90")


def test_quality_endpoint_preserves_unfiltered_severity_counts(seeded_client):
    project_id = seeded_client.get("/api/v1/projects").json()[0]["id"]
    version_id = seeded_client.get(f"/api/v1/projects/{project_id}").json()["versions"][0]["id"]

    full = seeded_client.get(f"/api/v1/model-versions/{version_id}/quality-findings").json()
    filtered = seeded_client.get(
        f"/api/v1/model-versions/{version_id}/quality-findings?severity=error"
    ).json()

    assert filtered["by_severity"] == full["by_severity"]


def test_local_storage_resolve_local_path_safety(tmp_path: Path):
    storage = LocalFileStorage(str(tmp_path))
    key = storage.save("projects/p1/sample.ifc", b"ISO-10303-21;")
    resolved = Path(storage.resolve_local_path(key))
    assert resolved.exists()
    assert resolved.read_bytes() == b"ISO-10303-21;"

    with pytest.raises(StorageSecurityError):
        storage.resolve_local_path("../outside.ifc")


def test_worker_queue_continues_after_single_job_failure():
    import importlib.util

    queue_path = Path(__file__).resolve().parents[2] / "apps" / "worker" / "app" / "queue.py"
    spec = importlib.util.spec_from_file_location("reka_worker_queue", queue_path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    WorkerQueue = module.WorkerQueue

    bad_id = uuid4()
    good_id = uuid4()
    attempted: list = []

    class _FakeModelsRepo:
        def list_versions_by_status(self, _status):
            return [SimpleNamespace(id=bad_id), SimpleNamespace(id=good_id)]

    class _FakeUoW:
        models = _FakeModelsRepo()

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return None

    class _FakeJob:
        def execute(self, vid):
            attempted.append(vid)
            if vid == bad_id:
                raise RuntimeError("corrupt IFC")

    container = SimpleNamespace(
        uow_factory=lambda: _FakeUoW(),
        process_ifc_job=_FakeJob(),
    )

    processed = WorkerQueue(redis_url=None).run_once(container)
    assert attempted == [bad_id, good_id]
    assert processed == 1
