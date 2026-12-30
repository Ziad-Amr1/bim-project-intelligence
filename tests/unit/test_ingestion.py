from uuid import uuid4

import pytest

from reka_core.application.ingestion.dto import UploadIfcCommand
from reka_core.application.ingestion.upload_ifc import UploadIfcModelUseCase
from reka_core.domain.exceptions import DomainValidationError, EntityNotFoundError
from reka_core.domain.projects.entities import Project
from reka_core.infrastructure.persistence.in_memory import (
    InMemoryJobQueue,
    InMemoryStore,
    InMemoryUnitOfWork,
)
from reka_core.infrastructure.storage.local import LocalFileStorage


@pytest.fixture
def setup(tmp_path):
    store = InMemoryStore()
    uow_factory = lambda: InMemoryUnitOfWork(store)
    project = Project(name="Test Project", code="TP")
    with uow_factory() as uow:
        uow.projects.add(project)
        uow.commit()
    storage = LocalFileStorage(str(tmp_path / "storage"))
    queue = InMemoryJobQueue()
    use_case = UploadIfcModelUseCase(uow_factory, storage, queue, max_file_size_mb=1)
    return project, use_case, queue


def command_for(project_id, **overrides) -> UploadIfcCommand:
    defaults = dict(
        project_id=project_id,
        file_name="model.ifc",
        content=b"ISO-10303-21;\nHEADER;\nFILE_SCHEMA(('IFC4'));\nENDSEC;\n",
        source_application="Revit 2026",
        source_model_identifier="ARC.rvt",
        idempotency_key="idem-1",
    )
    defaults.update(overrides)
    return UploadIfcCommand(**defaults)


def test_upload_rejects_non_ifc_extension(setup):
    project, use_case, _ = setup
    with pytest.raises(DomainValidationError):
        use_case.execute(command_for(project.id, file_name="model.rvt"))


def test_upload_rejects_invalid_step_header(setup):
    project, use_case, _ = setup
    with pytest.raises(DomainValidationError):
        use_case.execute(command_for(project.id, content=b"not an ifc file"))


def test_upload_rejects_oversized_file(setup):
    project, use_case, _ = setup
    big = b"ISO-10303-21;" + b"0" * (1024 * 1024 + 10)
    with pytest.raises(DomainValidationError):
        use_case.execute(command_for(project.id, content=big))


def test_upload_rejects_missing_idempotency_key(setup):
    project, use_case, _ = setup
    with pytest.raises(DomainValidationError):
        use_case.execute(command_for(project.id, idempotency_key="  "))


def test_upload_unknown_project_raises_not_found(setup):
    _, use_case, _ = setup
    with pytest.raises(EntityNotFoundError):
        use_case.execute(command_for(uuid4()))


def test_upload_is_idempotent_and_enqueues_once(setup):
    project, use_case, queue = setup
    first = use_case.execute(command_for(project.id))
    second = use_case.execute(command_for(project.id))
    assert first.id == second.id
    assert len(queue.jobs) == 1
    assert first.ifc_schema == "IFC4"
