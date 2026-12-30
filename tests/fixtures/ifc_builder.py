import uuid

import ifcopenshell
import ifcopenshell.guid


def _guid(seed: str) -> str:
    return ifcopenshell.guid.compress(str(uuid.uuid5(uuid.NAMESPACE_DNS, f"reka.test.{seed}")))


def _add_element_with_metadata(
    f,
    storey,
    ifc_type: str,
    name: str,
    seed: str,
    pset_name: str,
    props: dict,
    qtos: list[tuple[str, str, float]] | None = None,
    type_name: str | None = None,
    type_cache: dict | None = None,
):
    kwargs = {"GlobalId": _guid(seed), "Name": name}
    if type_name:
        kwargs["ObjectType"] = type_name
    element = f.create_entity(ifc_type, **kwargs)
    if type_name:
        cache = type_cache if type_cache is not None else {}
        type_cls = {
            "IfcWall": "IfcWallType",
            "IfcDoor": "IfcDoorType",
            "IfcSlab": "IfcSlabType",
        }.get(ifc_type, "IfcBuildingElementProxyType")
        key = (type_cls, type_name)
        if key not in cache:
            cache[key] = f.create_entity(
                type_cls,
                GlobalId=_guid(f"type-{type_cls}-{type_name}"),
                Name=type_name,
            )
        f.create_entity(
            "IfcRelDefinesByType",
            GlobalId=_guid(f"rel-type-{seed}"),
            RelatedObjects=[element],
            RelatingType=cache[key],
        )
    f.create_entity(
        "IfcRelContainedInSpatialStructure",
        GlobalId=_guid(f"rel-spatial-{seed}"),
        RelatingStructure=storey,
        RelatedElements=[element],
    )

    if props:
        prop_entities = []
        for key, value in props.items():
            if isinstance(value, bool):
                nominal = f.create_entity("IfcBoolean", wrappedValue=value)
            elif isinstance(value, float):
                nominal = f.create_entity("IfcReal", wrappedValue=value)
            else:
                nominal = f.create_entity("IfcLabel", wrappedValue=str(value))
            prop_entities.append(
                f.create_entity("IfcPropertySingleValue", Name=key, NominalValue=nominal)
            )
        pset = f.create_entity(
            "IfcPropertySet",
            GlobalId=_guid(f"pset-{seed}"),
            Name=pset_name,
            HasProperties=prop_entities,
        )
        f.create_entity(
            "IfcRelDefinesByProperties",
            GlobalId=_guid(f"pset-rel-{seed}"),
            RelatedObjects=[element],
            RelatingPropertyDefinition=pset,
        )

    if qtos:
        quantity_entities = []
        for qname, qtype, qvalue in qtos:
            attr = {
                "IfcQuantityArea": "AreaValue",
                "IfcQuantityLength": "LengthValue",
                "IfcQuantityVolume": "VolumeValue",
            }[qtype]
            quantity_entities.append(
                f.create_entity(qtype, Name=qname, **{attr: qvalue})
            )
        qset = f.create_entity(
            "IfcElementQuantity",
            GlobalId=_guid(f"qset-{seed}"),
            Name=f"Qto_{ifc_type[3:]}BaseQuantities",
            Quantities=quantity_entities,
        )
        f.create_entity(
            "IfcRelDefinesByProperties",
            GlobalId=_guid(f"qset-rel-{seed}"),
            RelatedObjects=[element],
            RelatingPropertyDefinition=qset,
        )
    return element


def build_ifc_bytes(rev: int = 1) -> bytes:
    f = ifcopenshell.file(schema="IFC4")
    length_unit = f.create_entity("IfcSIUnit", UnitType="LENGTHUNIT", Name="METRE", Prefix="MILLI")
    area_unit = f.create_entity("IfcSIUnit", UnitType="AREAUNIT", Name="SQUARE_METRE")
    vol_unit = f.create_entity("IfcSIUnit", UnitType="VOLUMEUNIT", Name="CUBIC_METRE")
    uoa = f.create_entity("IfcUnitAssignment", Units=[length_unit, area_unit, vol_unit])

    proj = f.create_entity(
        "IfcProject",
        GlobalId=_guid("project"),
        Name="REKA Integration Test Project",
        UnitsInContext=uoa,
    )
    site = f.create_entity("IfcSite", GlobalId=_guid("site"), Name="Test Site")
    bldg = f.create_entity("IfcBuilding", GlobalId=_guid("building"), Name="Test Building")
    level1 = f.create_entity("IfcBuildingStorey", GlobalId=_guid("level1"), Name="Level 1", Elevation=0.0)
    level2 = f.create_entity("IfcBuildingStorey", GlobalId=_guid("level2"), Name="Level 2", Elevation=4000.0)
    for child, parent in [(site, proj), (bldg, site), (level1, bldg), (level2, bldg)]:
        f.create_entity(
            "IfcRelAggregates",
            GlobalId=_guid(f"agg-{child.GlobalId}"),
            RelatingObject=parent,
            RelatedObjects=[child],
        )

    type_cache: dict = {}
    material = f.create_entity("IfcMaterial", Name="Concrete C30/37")
    rel_mat = f.create_entity(
        "IfcRelAssociatesMaterial",
        GlobalId=_guid("rel-mat-concrete"),
        RelatedObjects=[],
        RelatingMaterial=material,
    )

    wall_count = 6 if rev == 1 else 7
    for i in range(1, wall_count + 1):
        if rev == 2 and i == 3:
            continue
        seed = f"wall-{i}"
        storey = level2 if (rev == 2 and i == 1) else level1
        is_external = (i % 2 == 0) if (rev == 2 and i == 2) else (i % 2 == 1)
        props = {} if i == 5 else {"IsExternal": is_external}
        qtos = [] if i == 5 else [
            ("GrossArea", "IfcQuantityArea", 20.0 + i),
            ("Length", "IfcQuantityLength", 4000.0 + i * 100),
            ("NetVolume", "IfcQuantityVolume", 2.0 + i * 0.1),
        ]
        w = _add_element_with_metadata(
            f,
            storey,
            "IfcWall",
            f"Basic Wall {i}",
            seed,
            "Pset_WallCommon",
            props,
            qtos,
            type_name=None if i == 5 else "Basic Wall:200mm",
            type_cache=type_cache,
        )
        if i != 5:
            rel_mat.RelatedObjects = list(rel_mat.RelatedObjects) + [w]

    for i in range(1, 5):
        _add_element_with_metadata(
            f,
            level1,
            "IfcDoor",
            f"Door {i}",
            f"door-{i}",
            "Pset_DoorCommon",
            {"IsExternal": False},
            [("GrossArea", "IfcQuantityArea", 2.1)],
            type_name="Single Door:900x2100",
            type_cache=type_cache,
        )

    for i in range(1, 3):
        _add_element_with_metadata(
            f,
            level1,
            "IfcSlab",
            f"Slab {i}",
            f"slab-{i}",
            "Pset_SlabCommon",
            {},
            None if i == 2 else [("GrossArea", "IfcQuantityArea", 120.0 * i)],
            type_name="Floor:250mm",
            type_cache=type_cache,
        )

    if rev == 2:
        _add_element_with_metadata(
            f,
            level2,
            "IfcWall",
            "New Curtain Wall 8",
            "wall-new-8",
            "Pset_WallCommon",
            {"IsExternal": True},
            [("GrossArea", "IfcQuantityArea", 30.0)],
            type_name="Curtain Wall:100mm",
            type_cache=type_cache,
        )

    import tempfile, os

    fd, path = tempfile.mkstemp(suffix=".ifc")
    os.close(fd)
    try:
        f.write(path)
        with open(path, "rb") as handle:
            return handle.read()
    finally:
        os.unlink(path)
