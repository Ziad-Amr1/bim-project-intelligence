from pathlib import Path
from uuid import uuid4

import ifcopenshell
import ifcopenshell.guid as guid
import pytest

from reka_core.application.validation.run_quality_checks import RunQualityChecksUseCase
from reka_core.domain.elements.entities import Element
from reka_core.domain.models.entities import ModelVersion, ModelVersionStatus
from reka_core.domain.quantities.entities import QuantityKind, QuantitySourceType
from reka_core.infrastructure.ifc.ifcopenshell_parser import IfcOpenShellParser


def _new_ifc_file(schema: str = "IFC2X3"):
    f = ifcopenshell.file(schema=schema)
    mm = f.create_entity("IfcSIUnit", Prefix="MILLI", Name="METRE", UnitType="LENGTHUNIT")
    m2 = f.create_entity("IfcSIUnit", Name="SQUARE_METRE", UnitType="AREAUNIT")
    m3 = f.create_entity("IfcSIUnit", Name="CUBIC_METRE", UnitType="VOLUMEUNIT")
    kg = f.create_entity("IfcSIUnit", Prefix="KILO", Name="GRAM", UnitType="MASSUNIT")
    ua = f.create_entity("IfcUnitAssignment", Units=[mm, m2, m3, kg])
    project = f.create_entity("IfcProject", GlobalId=guid.new(), Name="Audit", UnitsInContext=ua)
    building = f.create_entity("IfcBuilding", GlobalId=guid.new(), Name="B")
    storey = f.create_entity("IfcBuildingStorey", GlobalId=guid.new(), Name="L01")
    f.create_entity(
        "IfcRelAggregates", GlobalId=guid.new(), RelatingObject=project, RelatedObjects=[building]
    )
    f.create_entity(
        "IfcRelAggregates", GlobalId=guid.new(), RelatingObject=building, RelatedObjects=[storey]
    )
    return f, project, storey, {"mm": mm, "m2": m2, "m3": m3, "kg": kg}


def _add_product(f, cls, name, storey, object_type=None):
    p = f.create_entity(cls, GlobalId=guid.new(), Name=name, ObjectType=object_type)
    f.create_entity(
        "IfcRelContainedInSpatialStructure",
        GlobalId=guid.new(),
        RelatingStructure=storey,
        RelatedElements=[p],
    )
    return p


def _nominal(f, val):
    if isinstance(val, tuple):
        return f.create_entity(val[0], wrappedValue=val[1])
    if isinstance(val, bool):
        return f.create_entity("IfcBoolean", wrappedValue=val)
    if isinstance(val, int):
        return f.create_entity("IfcInteger", wrappedValue=val)
    if isinstance(val, float):
        return f.create_entity("IfcReal", wrappedValue=val)
    return f.create_entity("IfcLabel", wrappedValue=str(val))


def _add_pset(f, target, name, props):
    pset_props = []
    for pname, val in props:
        pset_props.append(
            f.create_entity("IfcPropertySingleValue", Name=pname, NominalValue=_nominal(f, val))
        )
    ps = f.create_entity("IfcPropertySet", GlobalId=guid.new(), Name=name, HasProperties=pset_props)
    f.create_entity(
        "IfcRelDefinesByProperties",
        GlobalId=guid.new(),
        RelatedObjects=[target],
        RelatingPropertyDefinition=ps,
    )
    return ps


def _associate_material(f, target, material):
    f.create_entity(
        "IfcRelAssociatesMaterial",
        GlobalId=guid.new(),
        RelatedObjects=[target],
        RelatingMaterial=material,
    )


def _parse(tmp_path: Path, f, name="scene.ifc"):
    path = tmp_path / name
    f.write(str(path))
    vid = uuid4()
    data = IfcOpenShellParser().parse(str(path), vid)
    by_name = {e.name: e for e in data.elements}
    return data, by_name, vid


def test_material_layer_usage_list_and_profile_set_extraction(tmp_path):
    f, project, storey, _ = _new_ifc_file()
    m_concrete = f.create_entity("IfcMaterial", Name="Concrete C30")
    m_insul = f.create_entity("IfcMaterial", Name="Insulation")
    m_timber = f.create_entity("IfcMaterial", Name="Timber")
    m_steel = f.create_entity("IfcMaterial", Name="Steel")

    l1 = f.create_entity("IfcMaterialLayer", Material=m_concrete, LayerThickness=200.0)
    l2 = f.create_entity("IfcMaterialLayer", Material=m_insul, LayerThickness=50.0)
    l3 = f.create_entity("IfcMaterialLayer", Material=m_concrete, LayerThickness=50.0)
    ls = f.create_entity("IfcMaterialLayerSet", MaterialLayers=[l1, l2, l3])
    lsu = f.create_entity("IfcMaterialLayerSetUsage", ForLayerSet=ls)
    w_lsu = _add_product(f, "IfcWall", "WallUsage", storey)
    _associate_material(f, w_lsu, lsu)

    w_list = _add_product(f, "IfcWall", "WallList", storey)
    mlist = f.create_entity("IfcMaterialList", Materials=[m_timber, m_steel, m_timber])
    _associate_material(f, w_list, mlist)

    w_none = _add_product(f, "IfcWall", "WallNone", storey)
    assert w_none is not None

    _, by_name, _ = _parse(tmp_path, f)
    assert by_name["WallUsage"].material_names == ["Concrete C30", "Insulation"]
    assert by_name["WallList"].material_names == ["Timber", "Steel"]
    assert by_name["WallNone"].material_names == []


def test_material_constituent_and_profile_set_extraction_ifc4(tmp_path):
    f, project, storey, _ = _new_ifc_file("IFC4")
    m_a = f.create_entity("IfcMaterial", Name="Aggregates")
    m_b = f.create_entity("IfcMaterial", Name="Cement")
    m_steel = f.create_entity("IfcMaterial", Name="Steel")
    m_timber = f.create_entity("IfcMaterial", Name="Timber")

    c1 = f.create_entity("IfcMaterialConstituent", Name="Agg", Material=m_a)
    c2 = f.create_entity("IfcMaterialConstituent", Name="Bind", Material=m_b)
    cs = f.create_entity("IfcMaterialConstituentSet", Name="CS", MaterialConstituents=[c1, c2])
    w = _add_product(f, "IfcWall", "WallConstituents", storey)
    _associate_material(f, w, cs)

    mp1 = f.create_entity("IfcMaterialProfile", Name="P1", Material=m_steel)
    mp2 = f.create_entity("IfcMaterialProfile", Name="P2", Material=m_timber)
    mps = f.create_entity("IfcMaterialProfileSet", Name="PS", MaterialProfiles=[mp1, mp2])
    mpsu = f.create_entity("IfcMaterialProfileSetUsage", ForProfileSet=mps)
    w_prof = _add_product(f, "IfcBeam", "BeamProfile", storey)
    _associate_material(f, w_prof, mpsu)

    _, by_name, _ = _parse(tmp_path, f, "ifc4.ifc")
    assert by_name["WallConstituents"].material_names == ["Aggregates", "Cement"]
    assert by_name["BeamProfile"].material_names == ["Steel", "Timber"]


def test_space_contained_element_resolves_owning_storey_level(tmp_path):
    f, project, storey, _ = _new_ifc_file()
    space = f.create_entity("IfcSpace", GlobalId=guid.new(), Name="Office 101")
    f.create_entity(
        "IfcRelAggregates", GlobalId=guid.new(), RelatingObject=storey, RelatedObjects=[space]
    )
    w_space = _add_product(f, "IfcWall", "WallInSpace", storey)
    for rel in list(w_space.ContainedInStructure):
        f.remove(rel)
    f.create_entity(
        "IfcRelContainedInSpatialStructure",
        GlobalId=guid.new(),
        RelatingStructure=space,
        RelatedElements=[w_space],
    )
    w_direct = _add_product(f, "IfcWall", "WallDirect", storey)

    data, by_name, _ = _parse(tmp_path, f)
    assert by_name["WallInSpace"].level_name == "L01"
    assert by_name["WallInSpace"].level_name != space.Name
    assert by_name["WallDirect"].level_name == "L01"
    assert data.warnings == []


def test_type_name_from_type_entity_only_and_quality_rule_flags_untyped(tmp_path, in_memory_uow_factory):
    f, project, storey, _ = _new_ifc_file()
    w_type = f.create_entity("IfcWallType", GlobalId=guid.new(), Name="WT-300")
    w_typed = _add_product(f, "IfcWall", "TypedWall", storey, object_type="RevitWall")
    f.create_entity(
        "IfcRelDefinesByType",
        GlobalId=guid.new(),
        RelatedObjects=[w_typed],
        RelatingType=w_type,
    )
    w_obj_only = _add_product(f, "IfcWall", "ObjectTypeOnly", storey, object_type="CustomRevitWall")

    data, by_name, vid = _parse(tmp_path, f)
    assert by_name["TypedWall"].type_name == "WT-300"
    assert by_name["ObjectTypeOnly"].type_name is None
    assert by_name["ObjectTypeOnly"].object_type == "CustomRevitWall"

    version = ModelVersion(
        model_id=uuid4(),
        version_label="v1",
        source_application="Revit",
        file_name="scene.ifc",
        file_hash="h",
        idempotency_key="k",
        status=ModelVersionStatus.PROCESSED,
    )
    elements = []
    for e in data.elements:
        e.model_version_id = version.id
        elements.append(e)
    with in_memory_uow_factory() as uow:
        uow.models.add_version(version)
        uow.elements.replace_for_version(version.id, elements)
        uow.commit()

    findings = RunQualityChecksUseCase(in_memory_uow_factory).execute(version.id)
    missing_type_gids = {
        f.element_global_id for f in findings if f.rule_id == "MODEL-MISSING-TYPE"
    }
    assert by_name["ObjectTypeOnly"].global_id in missing_type_gids
    assert by_name["TypedWall"].global_id not in missing_type_gids


def test_quantities_classified_by_ifc_class_with_unit_overrides_and_negative_skip(tmp_path):
    f, project, storey, units = _new_ifc_file()
    w = _add_product(f, "IfcWall", "QtoWall", storey)

    gram = f.create_entity("IfcSIUnit", Name="GRAM", UnitType="MASSUNIT")
    mm2 = f.create_entity("IfcSIUnit", Prefix="MILLI", Name="SQUARE_METRE", UnitType="AREAUNIT")
    metre = f.create_entity("IfcSIUnit", Name="METRE", UnitType="LENGTHUNIT")

    qtos = [
        f.create_entity("IfcQuantityArea", Name="Surface", AreaValue=2_000_000.0, Unit=mm2),
        f.create_entity("IfcQuantityVolume", Name="Concrete", VolumeValue=3.5),
        f.create_entity("IfcQuantityLength", Name="Perim", LengthValue=4.0),
        f.create_entity("IfcQuantityLength", Name="TrueLength", LengthValue=2.5, Unit=metre),
        f.create_entity("IfcQuantityCount", Name="Pieces", CountValue=7),
        f.create_entity("IfcQuantityWeight", Name="MassValue", WeightValue=2500.0),
        f.create_entity("IfcQuantityWeight", Name="WeightGrams", WeightValue=1_500_000.0, Unit=gram),
        f.create_entity("IfcQuantityLength", Name="BadLength", LengthValue=-5.0),
        f.create_entity("IfcQuantityTime", Name="Duration", TimeValue=3600.0),
    ]
    qset = f.create_entity(
        "IfcElementQuantity", GlobalId=guid.new(), Name="BaseQuantities", Quantities=qtos
    )
    f.create_entity(
        "IfcRelDefinesByProperties",
        GlobalId=guid.new(),
        RelatedObjects=[w],
        RelatingPropertyDefinition=qset,
    )

    data, _, vid = _parse(tmp_path, f)
    assert len(data.quantities) == 7
    by_qname = {q.name: q for q in data.quantities}

    assert (by_qname["Surface"].kind, by_qname["Surface"].value, by_qname["Surface"].unit) == (
        QuantityKind.AREA,
        2.0,
        "m2",
    )
    assert by_qname["Concrete"].kind == QuantityKind.VOLUME
    assert by_qname["Concrete"].value == 3.5
    assert by_qname["Concrete"].unit == "m3"
    assert by_qname["Perim"].kind == QuantityKind.LENGTH
    assert by_qname["Perim"].value == pytest.approx(0.004)
    assert by_qname["TrueLength"].value == pytest.approx(2.5)
    assert by_qname["Pieces"].kind == QuantityKind.COUNT
    assert by_qname["Pieces"].value == 7
    assert by_qname["Pieces"].unit == "count"
    assert by_qname["MassValue"].kind == QuantityKind.WEIGHT
    assert by_qname["MassValue"].value == pytest.approx(2500.0)
    assert by_qname["MassValue"].unit == "kg"
    assert by_qname["WeightGrams"].value == pytest.approx(1500.0)
    assert "BadLength" not in by_qname
    assert "Duration" not in by_qname

    for q in data.quantities:
        assert q.source_type == QuantitySourceType.IFC_QUANTITY
        assert q.qset_name == "BaseQuantities"
        assert q.model_version_id == vid
        assert q.is_estimated is False

    assert len(data.warnings) == 1
    assert "1" in data.warnings[0] and "negative" in data.warnings[0].lower()


def test_property_units_and_per_property_type_inheritance(tmp_path):
    f, project, storey, units = _new_ifc_file()
    w_type = f.create_entity("IfcWallType", GlobalId=guid.new(), Name="WT-200")
    w = _add_product(f, "IfcWall", "PropWall", storey)
    f.create_entity(
        "IfcRelDefinesByType",
        GlobalId=guid.new(),
        RelatedObjects=[w],
        RelatingType=w_type,
    )

    type_ps = f.create_entity(
        "IfcPropertySet",
        GlobalId=guid.new(),
        Name="Pset_WallCommon",
        HasProperties=[
            f.create_entity(
                "IfcPropertySingleValue",
                Name="IsExternal",
                NominalValue=_nominal(f, False),
            ),
            f.create_entity(
                "IfcPropertySingleValue",
                Name="LoadBearing",
                NominalValue=_nominal(f, True),
            ),
        ],
    )
    w_type.HasPropertySets = [type_ps]
    ps_occ = f.create_entity(
        "IfcPropertySet",
        GlobalId=guid.new(),
        Name="Pset_WallCommon",
        HasProperties=[
            f.create_entity(
                "IfcPropertySingleValue",
                Name="IsExternal",
                NominalValue=_nominal(f, True),
            ),
            f.create_entity(
                "IfcPropertySingleValue",
                Name="NominalLength",
                NominalValue=_nominal(f, ("IfcLengthMeasure", 450.0)),
            ),
            f.create_entity(
                "IfcPropertySingleValue",
                Name="ExplicitArea",
                NominalValue=_nominal(f, ("IfcAreaMeasure", 12.5)),
                Unit=units["m2"],
            ),
            f.create_entity(
                "IfcPropertySingleValue",
                Name="Reference",
                NominalValue=_nominal(f, "REF-42"),
            ),
        ],
    )
    f.create_entity(
        "IfcRelDefinesByProperties",
        GlobalId=guid.new(),
        RelatedObjects=[w],
        RelatingPropertyDefinition=ps_occ,
    )

    _, by_name, _ = _parse(tmp_path, f)
    props = by_name["PropWall"].properties
    ext = [p for p in props if p.name == "IsExternal"]
    assert len(ext) == 1
    assert ext[0].value is True
    assert ext[0].unit is None
    assert ext[0].pset_name == "Pset_WallCommon"

    by_pname = {p.name: p for p in props}
    assert by_pname["LoadBearing"].value is True
    assert by_pname["NominalLength"].unit == "mm"
    assert by_pname["ExplicitArea"].unit == "m2"
    assert by_pname["Reference"].unit is None
    assert by_pname["Reference"].value == "REF-42"
