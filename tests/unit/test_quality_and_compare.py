from uuid import uuid4

import pytest

from reka_core.application.analytics.compare_versions import CompareModelVersionsUseCase
from reka_core.application.validation.run_quality_checks import RunQualityChecksUseCase
from reka_core.domain.elements.entities import Element, PropertyValue
from reka_core.domain.exceptions import DomainValidationError
from reka_core.domain.models.entities import ModelVersion, ModelVersionStatus
from reka_core.domain.quantities.entities import Quantity, QuantityKind, QuantitySourceType
from reka_core.infrastructure.persistence.in_memory import InMemoryStore, InMemoryUnitOfWork


def _seed_version(uow_factory, label: str, elements: list[Element], quantities: list[Quantity]) -> ModelVersion:
    version = ModelVersion(
        model_id=uuid4(),
        version_label=label,
        source_application="Revit",
        file_name="m.ifc",
        file_hash="hash",
        idempotency_key=label,
        status=ModelVersionStatus.PROCESSED,
    )
    for e in elements:
        e.model_version_id = version.id
    for q in quantities:
        q.model_version_id = version.id
    with uow_factory() as uow:
        uow.models.add_version(version)
        uow.elements.replace_for_version(version.id, elements)
        uow.quantities.replace_for_version(version.id, quantities)
        uow.commit()
    return version


def test_quality_rules_detect_missing_data(in_memory_uow_factory):
    elements = [
        Element(
            model_version_id=uuid4(),
            global_id="w1",
            ifc_entity_type="IfcWall",
            category="Walls",
            type_name=None,
            level_name=None,
            properties=[],
        ),
    ]
    version = _seed_version(in_memory_uow_factory, "v1", elements, [])
    findings = RunQualityChecksUseCase(in_memory_uow_factory).execute(version.id)
    rules = {f.rule_id for f in findings}
    assert rules == {
        "IDS-REQUIRED-PROPERTY",
        "MODEL-MISSING-TYPE",
        "MODEL-MISSING-LEVEL",
        "QTO-MISSING-QUANTITIES",
    }


def test_compare_versions_added_removed_changed_unchanged(in_memory_uow_factory):
    def el(gid, level="L1", is_ext=True):
        return Element(
            model_version_id=uuid4(),
            global_id=gid,
            ifc_entity_type="IfcWall",
            category="Walls",
            level_name=level,
            type_name="200mm",
            properties=[PropertyValue("Pset_WallCommon", "IsExternal", is_ext)],
        )

    q = Quantity(
        model_version_id=uuid4(),
        element_id=uuid4(),
        element_global_id="g0",
        element_category="Walls",
        name="GrossArea",
        kind=QuantityKind.AREA,
        value=10.0,
        unit="m2",
        source_type=QuantitySourceType.IFC_QUANTITY,
    )
    v1 = _seed_version(in_memory_uow_factory, "v1", [el("g0"), el("g1"), el("g2"), el("g3")], [q])
    v2 = _seed_version(
        in_memory_uow_factory,
        "v2",
        [el("g0"), el("g1", is_ext=False), el("g2", level="L2"), el("g4")],
        [q],
    )
    result = CompareModelVersionsUseCase(in_memory_uow_factory).execute(v1.id, v2.id)
    assert result.added_count == 1
    assert result.removed_count == 1
    assert result.changed_count == 2
    assert result.unchanged_count == 1


def test_compare_rejects_unprocessed_versions(in_memory_uow_factory):
    v1 = ModelVersion(
        model_id=uuid4(),
        version_label="queued",
        source_application="Revit",
        file_name="m.ifc",
        file_hash="h",
        idempotency_key="queued",
    )
    with in_memory_uow_factory() as uow:
        uow.models.add_version(v1)
        uow.commit()
    v2 = _seed_version(in_memory_uow_factory, "processed", [], [])
    with pytest.raises(DomainValidationError):
        CompareModelVersionsUseCase(in_memory_uow_factory).execute(v1.id, v2.id)
