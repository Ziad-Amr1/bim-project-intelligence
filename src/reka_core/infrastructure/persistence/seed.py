import random
from uuid import UUID

from reka_core.application.ports import UoWFactory
from reka_core.domain.elements.entities import Element, PropertyValue, SpatialLocation
from reka_core.domain.exceptions import DomainConflictError
from reka_core.domain.models.entities import Model, ModelVersion, ModelVersionStatus
from reka_core.domain.projects.entities import Project
from reka_core.domain.quantities.entities import Quantity, QuantityKind, QuantitySourceType
from reka_core.domain.shared import utc_now
from reka_core.infrastructure.ifc.ifcopenshell_parser import category_for


SEED_GLOBAL_ID_PREFIX = "rekaSeed"
DEFAULT_SEED_PROJECT_CODE = "REKA-DEMO"


def seed_demo_project(uow_factory: UoWFactory, quality_checks) -> Project | None:
    with uow_factory() as uow:
        existing = uow.projects.get_by_code(DEFAULT_SEED_PROJECT_CODE)
        if existing is not None:
            return existing

    project = Project(
        name="Horizon Business Park - Tower B",
        code=DEFAULT_SEED_PROJECT_CODE,
        description="Demonstration BIM project exported from Revit (IFC4) for design validation.",
    )
    rng = random.Random(42)

    model = Model(
        project_id=project.id,
        name="Architectural & Structural Model",
        source_model_identifier="revit-bim-arch-tower-b",
        discipline="Architecture",
    )

    base_time = utc_now()
    versions_spec = [
        ("Rev 01 - 2026-11-15", 132, 0, 0.0),
        ("Rev 02 - 2026-12-22", 148, 1, 3.5),
    ]

    try:
        with uow_factory() as uow:
            uow.projects.add(project)
            uow.models.add_model(model)

            for label, target_count, rev_index, progress_variation in versions_spec:
                version = ModelVersion(
                    model_id=model.id,
                    version_label=label,
                    source_application="Revit 2026",
                    file_name=f"TowerB_Arch_{label.split(' ')[1]}.ifc",
                    file_hash=f"demo-{label[:7]}",
                    idempotency_key=f"seed-{label[:7]}",
                    ifc_schema="IFC4",
                    export_configuration="Coordination View 2.0",
                    file_size_bytes=18_400_000,
                    status=ModelVersionStatus.PROCESSED,
                    progress=100.0,
                )
                version.processed_at = utc_now()
                uow.models.add_version(version)

                elements, quantities = _build_elements_and_quantities(
                    version.id, target_count, rev_index, progress_variation
                )
                uow.elements.replace_for_version(version.id, elements)
                uow.quantities.replace_for_version(version.id, quantities)

            uow.commit()
    except DomainConflictError:
        with uow_factory() as uow:
            existing = uow.projects.get_by_code(DEFAULT_SEED_PROJECT_CODE)
            if existing is not None:
                return existing
        raise

    with uow_factory() as uow:
        versions = uow.models.list_versions(project_id=project.id)

    for v in versions:
        quality_checks.execute(v.id)

    return project


def _build_elements_and_quantities(
    model_version_id: UUID,
    count: int,
    rev_index: int,
    progress_variation: float,
):
    plan = [
        ("IfcWall", 42, "Basic Wall: Generic - 200mm", 14.4, 0.23, ["Concrete C30/37", "Gypsum Board"], ("IsExternal",)),
        ("IfcSlab", 22, "Floor: Generic - 200mm", 48.5, 2.35, ["Concrete C30/37"], ()),
        ("IfcDoor", 18, "Single-Flush: 0915 x 2134mm", 2.2, None, ["Timber"], ("IsExternal",)),
        ("IfcWindow", 20, "Fixed: 1200 x 1500mm", 1.8, None, ["Aluminium", "Glass"], ("IsExternal",)),
        ("IfcColumn", 18, "Concrete Column: 400 x 400mm", 0.16, 2.4, ["Concrete C30/37"], ("LoadBearing",)),
        ("IfcBeam", 28, "Concrete Beam: 300 x 600mm", 1.8, 1.2, ["Concrete C30/37"], ("LoadBearing",)),
    ]
    scale = count / sum(p[1] for p in plan)
    levels = ["Level 00 - Ground", "Level 01", "Level 02", "Level 03", "Roof Level"]

    elements: list[Element] = []
    quantities: list[Quantity] = []
    counter = 0

    for ifc_type, base_n, type_name, area, volume, materials, required in plan:
        n = max(1, round(base_n * scale))
        for i in range(n):
            counter += 1
            rng = random.Random(1000 + counter)
            level_name = levels[i % len(levels)]
            global_id = f"{SEED_GLOBAL_ID_PREFIX}{counter:014d}"
            if rev_index == 1 and counter % 11 == 0 and n > 10:
                level_name = levels[(i + 1) % len(levels)]
            has_required = rng.random() > 0.14
            has_type = rng.random() > 0.05
            props = [
                PropertyValue(
                    pset_name="Pset_Common",
                    name="Reference",
                    value=type_name.split(":")[0].strip(),
                    data_type="str",
                )
            ]
            for req in required:
                if has_required:
                    req_val: object = (i % 3 == 0) if req == "IsExternal" else True
                    props.append(
                        PropertyValue(
                            pset_name=f"Pset_{ifc_type[3:]}Common",
                            name=req,
                            value=req_val,
                            data_type="bool",
                        )
                    )

            mat = materials[counter % len(materials)]
            has_material = rng.random() > 0.08
            level_idx = levels.index(level_name) if level_name in levels else (i % len(levels))
            spatial = _seed_spatial_location(ifc_type, i, n, level_idx, counter)
            element = Element(
                model_version_id=model_version_id,
                global_id=global_id,
                ifc_entity_type=ifc_type,
                category=category_for(ifc_type),
                name=f"{type_name.split(':')[0].strip()} {counter:03d}",
                type_name=type_name if has_type else None,
                level_name=level_name,
                is_external=next((p.value for p in props if p.name == "IsExternal"), None),
                properties=props,
                material_names=[mat] if has_material else [],
                spatial=spatial,
            )
            elements.append(element)

            jitter = 1 + (rng.uniform(-0.08, 0.08) + progress_variation / 100.0)
            if area is not None:
                q_name = "NetSideArea" if ifc_type == "IfcWall" else "NetArea"
                quantities.append(
                    Quantity(
                        model_version_id=model_version_id,
                        element_id=element.id,
                        element_global_id=global_id,
                        element_category=element.category,
                        name=q_name,
                        kind=QuantityKind.AREA,
                        value=round(area * jitter, 3),
                        unit="m2",
                        source_type=QuantitySourceType.IFC_QUANTITY,
                        qset_name=f"Qto_{ifc_type[3:]}BaseQuantities",
                    )
                )
            if volume is not None:
                quantities.append(
                    Quantity(
                        model_version_id=model_version_id,
                        element_id=element.id,
                        element_global_id=global_id,
                        element_category=element.category,
                        name="NetVolume",
                        kind=QuantityKind.VOLUME,
                        value=round(volume * jitter, 3),
                        unit="m3",
                        source_type=QuantitySourceType.IFC_QUANTITY,
                        qset_name=f"Qto_{ifc_type[3:]}BaseQuantities",
                    )
                )

    return elements, quantities


def _seed_spatial_location(
    ifc_type: str,
    idx: int,
    total_of_type: int,
    level_idx: int,
    counter: int,
) -> SpatialLocation | None:
    # Intentionally leave a couple of demo elements unplaced to exercise unlocated-issue UI.
    if counter % 47 == 0:
        return None
    z_base = round(level_idx * 3.6, 2)
    width = 24.0
    depth = 18.0

    if ifc_type == "IfcSlab":
        x = round(4.0 + (idx % 4) * 5.2, 2)
        y = round(3.0 + ((idx // 4) % 3) * 5.5, 2)
        return SpatialLocation(
            x=x, y=y, z=z_base,
            min_x=round(x - 2.5, 2), min_y=round(y - 2.5, 2), min_z=round(z_base - 0.2, 2),
            max_x=round(x + 2.5, 2), max_y=round(y + 2.5, 2), max_z=z_base,
            source="ifc_bounding_box",
        )
    if ifc_type == "IfcColumn":
        gx = (idx % 4) * (width / 3.0)
        gy = ((idx // 4) % 3) * (depth / 2.0)
        return SpatialLocation(
            x=round(gx, 2), y=round(gy, 2), z=round(z_base + 1.8, 2),
            min_x=round(gx - 0.2, 2), min_y=round(gy - 0.2, 2), min_z=z_base,
            max_x=round(gx + 0.2, 2), max_y=round(gy + 0.2, 2), max_z=round(z_base + 3.6, 2),
            source="ifc_bounding_box",
        )
    if ifc_type == "IfcBeam":
        gx = round(3.0 + (idx % 4) * 6.0, 2)
        gy = round(((idx // 4) % 4) * 5.5, 2)
        return SpatialLocation(
            x=gx, y=gy, z=round(z_base + 3.3, 2),
            min_x=round(gx - 2.8, 2), min_y=round(gy - 0.15, 2), min_z=round(z_base + 3.0, 2),
            max_x=round(gx + 2.8, 2), max_y=round(gy + 0.15, 2), max_z=round(z_base + 3.6, 2),
            source="ifc_bounding_box",
        )
    # Walls, doors, windows distributed along perimeter and interior partitions
    side = idx % 4
    t = ((idx // 4) + 0.5) / max(1, (total_of_type // 4) + 1)
    if side == 0:
        x, y, dx, dy = round(t * width, 2), 0.0, 1.5, 0.15
    elif side == 1:
        x, y, dx, dy = width, round(t * depth, 2), 0.15, 1.5
    elif side == 2:
        x, y, dx, dy = round((1.0 - t) * width, 2), depth, 1.5, 0.15
    else:
        x, y, dx, dy = 0.0, round((1.0 - t) * depth, 2), 0.15, 1.5

    h = 1.5 if ifc_type == "IfcWindow" else (2.1 if ifc_type == "IfcDoor" else 3.4)
    z_off = 1.0 if ifc_type == "IfcWindow" else 0.0
    return SpatialLocation(
        x=x, y=y, z=round(z_base + z_off + h / 2.0, 2),
        min_x=round(x - dx, 2), min_y=round(y - dy, 2), min_z=round(z_base + z_off, 2),
        max_x=round(x + dx, 2), max_y=round(y + dy, 2), max_z=round(z_base + z_off + h, 2),
        source="ifc_bounding_box",
    )
