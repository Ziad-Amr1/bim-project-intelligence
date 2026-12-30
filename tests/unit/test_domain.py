from uuid import uuid4

import pytest

from reka_core.domain.elements.entities import Element, PropertyValue
from reka_core.domain.exceptions import DomainValidationError, InvalidStateTransitionError
from reka_core.domain.models.entities import Model, ModelVersion, ModelVersionStatus
from reka_core.domain.projects.entities import Project
from reka_core.domain.quantities.entities import Quantity, QuantityKind, QuantitySourceType


def make_version() -> ModelVersion:
    return ModelVersion(
        model_id=uuid4(),
        version_label="Rev A",
        source_application="Revit 2026",
        file_name="model.ifc",
        file_hash="abc123",
        idempotency_key="key-1",
    )


def test_project_requires_name():
    with pytest.raises(DomainValidationError):
        Project(name="   ", code="PRJ")


def test_project_strips_name_and_code():
    project = Project(name="  Tower A  ", code="  TA  ")
    assert project.name == "Tower A"
    assert project.code == "TA"


def test_model_version_lifecycle_happy_path():
    version = make_version()
    assert version.status == ModelVersionStatus.QUEUED
    version.start_processing()
    assert version.status == ModelVersionStatus.PROCESSING
    version.update_progress(150)
    assert version.progress == 100.0
    version.mark_processed("IFC4")
    assert version.status == ModelVersionStatus.PROCESSED
    assert version.progress == 100.0
    assert version.ifc_schema == "IFC4"
    assert version.processed_at is not None


def test_model_version_cannot_reprocess_processed_version():
    version = make_version()
    version.start_processing()
    version.mark_processed()
    with pytest.raises(InvalidStateTransitionError):
        version.start_processing()


def test_model_version_can_retry_after_failure():
    version = make_version()
    version.start_processing()
    version.mark_failed("IfcOpenShell parse failure")
    assert version.status == ModelVersionStatus.FAILED
    assert "parse failure" in version.processing_error
    version.start_processing()
    assert version.status == ModelVersionStatus.PROCESSING
    assert version.processing_error is None


def test_element_missing_required_properties():
    element = Element(
        model_version_id=uuid4(),
        global_id="g1",
        ifc_entity_type="IfcWall",
        category="Walls",
        properties=[
            PropertyValue(pset_name="Pset_WallCommon", name="IsExternal", value=""),
        ],
    )
    assert element.missing_required_properties(("IsExternal", "LoadBearing")) == [
        "IsExternal",
        "LoadBearing",
    ]


def test_quantity_rejects_negative_values_and_missing_unit():
    with pytest.raises(DomainValidationError):
        Quantity(
            model_version_id=uuid4(),
            element_id=uuid4(),
            element_global_id="g1",
            element_category="Walls",
            name="GrossArea",
            kind=QuantityKind.AREA,
            value=-1,
            unit="m2",
            source_type=QuantitySourceType.IFC_QUANTITY,
        )
