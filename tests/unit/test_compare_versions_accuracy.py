from uuid import uuid4

import pytest

from reka_core.application.analytics.compare_versions import CompareModelVersionsUseCase
from reka_core.domain.elements.entities import Element, PropertyValue
from reka_core.domain.exceptions import EntityNotFoundError
from reka_core.domain.models.entities import ModelVersion, ModelVersionStatus
from reka_core.domain.quantities.entities import Quantity, QuantityKind, QuantitySourceType


def _seed(uow_factory, label, elements, quantities=()):
    version = ModelVersion(
        model_id=uuid4(),
        version_label=label,
        source_application="Revit",
        file_name=f"{label}.ifc",
        file_hash=f"hash-{label}",
        idempotency_key=f"idem-{label}",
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


def _wall(gid="g1", props=None, mats=None, level="L1", type_name="T200", obj_type="WT", name="W"):
    return Element(
        model_version_id=uuid4(),
        global_id=gid,
        ifc_entity_type="IfcWall",
        category="Walls",
        name=name,
        object_type=obj_type,
        type_name=type_name,
        level_name=level,
        is_external=True,
        properties=props or [],
        material_names=list(mats or []),
    )


def _q(gid, name="GrossArea", value=10.0, qset="Qto_WallBaseQuantities", kind=QuantityKind.AREA, unit="m2"):
    return Quantity(
        model_version_id=uuid4(),
        element_id=uuid4(),
        element_global_id=gid,
        element_category="Walls",
        name=name,
        kind=kind,
        value=value,
        unit=unit,
        source_type=QuantitySourceType.IFC_QUANTITY,
        qset_name=qset,
    )


def test_same_property_name_in_different_psets_does_not_collide(in_memory_uow_factory):
    old_props = [
        PropertyValue("Pset_A", "Width", 100.0, unit="mm"),
        PropertyValue("Pset_B", "Width", 50.0, unit="mm"),
    ]
    new_props = [
        PropertyValue("Pset_A", "Width", 100.0, unit="mm"),
        PropertyValue("Pset_B", "Width", 75.0, unit="mm"),
    ]
    v1 = _seed(in_memory_uow_factory, "v1", [_wall(props=old_props)])
    v2 = _seed(in_memory_uow_factory, "v2", [_wall(props=new_props)])

    res = CompareModelVersionsUseCase(in_memory_uow_factory).execute(v1.id, v2.id)
    assert res.changed_count == 1
    assert res.changes[0].changed_fields == ["property:Pset_B.Width"]


def test_both_psets_changing_same_name_produce_distinct_unique_labels(in_memory_uow_factory):
    v1 = _seed(
        in_memory_uow_factory,
        "v1",
        [_wall(props=[PropertyValue("Pset_A", "Width", 1), PropertyValue("Pset_B", "Width", 1)])],
    )
    v2 = _seed(
        in_memory_uow_factory,
        "v2",
        [_wall(props=[PropertyValue("Pset_A", "Width", 2), PropertyValue("Pset_B", "Width", 2)])],
    )
    res = CompareModelVersionsUseCase(in_memory_uow_factory).execute(v1.id, v2.id)
    assert sorted(res.changes[0].changed_fields) == ["property:Pset_A.Width", "property:Pset_B.Width"]
    assert len(set(res.changes[0].changed_fields)) == len(res.changes[0].changed_fields)


def test_none_valued_property_added_or_removed_is_detected(in_memory_uow_factory):
    v1 = _seed(
        in_memory_uow_factory,
        "v1",
        [
            _wall("g-add", props=[]),
            _wall("g-remove", props=[PropertyValue("Pset_WallCommon", "Optional", None)]),
        ],
    )
    v2 = _seed(
        in_memory_uow_factory,
        "v2",
        [
            _wall("g-add", props=[PropertyValue("Pset_WallCommon", "Optional", None)]),
            _wall("g-remove", props=[]),
        ],
    )
    res = CompareModelVersionsUseCase(in_memory_uow_factory).execute(v1.id, v2.id)
    by_gid = {c.global_id: c.changed_fields for c in res.changes}
    assert by_gid == {
        "g-add": ["property:Pset_WallCommon.Optional"],
        "g-remove": ["property:Pset_WallCommon.Optional"],
    }


def test_property_unit_change_is_detected(in_memory_uow_factory):
    v1 = _seed(in_memory_uow_factory, "v1", [_wall(props=[PropertyValue("Pset_A", "Length", 1.0, unit="m")])])
    v2 = _seed(in_memory_uow_factory, "v2", [_wall(props=[PropertyValue("Pset_A", "Length", 1.0, unit="cm")])])
    res = CompareModelVersionsUseCase(in_memory_uow_factory).execute(v1.id, v2.id)
    assert res.changes[0].changed_fields == ["property:Pset_A.Length"]


def test_material_change_is_detected(in_memory_uow_factory):
    v1 = _seed(in_memory_uow_factory, "v1", [_wall("g1", mats=["Concrete", "Insulation"]), _wall("g2", mats=["A"])])
    v2 = _seed(in_memory_uow_factory, "v2", [_wall("g1", mats=["Concrete", "Rockwool"]), _wall("g2", mats=["A"])])
    res = CompareModelVersionsUseCase(in_memory_uow_factory).execute(v1.id, v2.id)
    assert res.changed_count == 1
    assert res.unchanged_count == 1
    assert res.changes[0].global_id == "g1"
    assert res.changes[0].changed_fields == ["material_names"]


def test_quantity_value_unit_addition_and_removal_trigger_changed(in_memory_uow_factory):
    v1 = _seed(
        in_memory_uow_factory,
        "v1",
        [_wall("g-val"), _wall("g-unit"), _wall("g-add"), _wall("g-rem"), _wall("g-same")],
        quantities=[
            _q("g-val", value=10.0),
            _q("g-unit", value=10.0, unit="m2"),
            _q("g-rem", value=4.0),
            _q("g-same", value=12.5),
        ],
    )
    v2 = _seed(
        in_memory_uow_factory,
        "v2",
        [_wall("g-val"), _wall("g-unit"), _wall("g-add"), _wall("g-rem"), _wall("g-same")],
        quantities=[
            _q("g-val", value=11.0),
            _q("g-unit", value=10.0, unit="ft2"),
            _q("g-add", name="NetVolume", value=3.2, kind=QuantityKind.VOLUME, unit="m3"),
            _q("g-same", value=12.5),
        ],
    )
    res = CompareModelVersionsUseCase(in_memory_uow_factory).execute(v1.id, v2.id)
    assert res.changed_count == 4
    assert res.unchanged_count == 1
    by_gid = {c.global_id: c.changed_fields for c in res.changes}
    assert by_gid["g-val"] == ["quantity:Qto_WallBaseQuantities.GrossArea"]
    assert by_gid["g-unit"] == ["quantity:Qto_WallBaseQuantities.GrossArea"]
    assert by_gid["g-add"] == ["quantity:Qto_WallBaseQuantities.NetVolume"]
    assert by_gid["g-rem"] == ["quantity:Qto_WallBaseQuantities.GrossArea"]


def test_spatial_move_storey_rename_and_global_id_rekey_semantics(in_memory_uow_factory):
    v1 = _seed(in_memory_uow_factory, "v1", [_wall("g-move", level="L1"), _wall("g-rekey", level="L1")])
    v2 = _seed(in_memory_uow_factory, "v2", [_wall("g-move", level="L2"), _wall("g-new-id", level="L1")])

    res = CompareModelVersionsUseCase(in_memory_uow_factory).execute(v1.id, v2.id)
    assert (res.added_count, res.removed_count, res.changed_count, res.unchanged_count) == (1, 1, 1, 0)
    types = {(c.change_type, c.global_id) for c in res.changes}
    assert ("removed", "g-rekey") in types and ("added", "g-new-id") in types

    # Storey rename marks all elements on that storey as changed via level_name
    v3 = _seed(in_memory_uow_factory, "v3", [_wall("g-a", level="Level 01"), _wall("g-b", level="Level 01")])
    v4 = _seed(in_memory_uow_factory, "v4", [_wall("g-a", level="L01 - Ground"), _wall("g-b", level="L01 - Ground")])
    rename_res = CompareModelVersionsUseCase(in_memory_uow_factory).execute(v3.id, v4.id)
    assert rename_res.changed_count == 2
    assert all(c.changed_fields == ["level_name"] for c in rename_res.changes)


def test_compare_missing_version_raises_not_found(in_memory_uow_factory):
    v1 = _seed(in_memory_uow_factory, "v1", [_wall()])
    with pytest.raises(EntityNotFoundError):
        CompareModelVersionsUseCase(in_memory_uow_factory).execute(v1.id, uuid4())
