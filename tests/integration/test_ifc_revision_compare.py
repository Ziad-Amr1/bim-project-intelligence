import uuid
from pathlib import Path

import ifcopenshell
import ifcopenshell.guid as guid
from fastapi.testclient import TestClient

from reka_core.application.analytics.compare_versions import CompareModelVersionsUseCase
from reka_core.application.extraction.process_model_version import ProcessModelVersionUseCase
from reka_core.core.settings import AppSettings
from reka_core.domain.models.entities import Model, ModelVersion, ModelVersionStatus
from reka_core.domain.projects.entities import Project
from reka_core.infrastructure.ifc.ifcopenshell_parser import IfcOpenShellParser
from reka_core.infrastructure.persistence.sqlalchemy_uow import (
    SqlAlchemyUnitOfWork,
    create_session_factory,
)
from reka_core.infrastructure.storage.local import LocalFileStorage
from app.main import create_app


def _gid(name: str) -> str:
    return guid.compress(str(uuid.uuid5(uuid.NAMESPACE_DNS, f"reka.cmp.{name}")))


def _build_revision_file(path: Path, rev: int) -> bytes:
    f = ifcopenshell.file(schema="IFC2X3")
    mm = f.create_entity("IfcSIUnit", Prefix="MILLI", Name="METRE", UnitType="LENGTHUNIT")
    m2 = f.create_entity("IfcSIUnit", Name="SQUARE_METRE", UnitType="AREAUNIT")
    m3 = f.create_entity("IfcSIUnit", Name="CUBIC_METRE", UnitType="VOLUMEUNIT")
    ua = f.create_entity("IfcUnitAssignment", Units=[mm, m2, m3])
    project = f.create_entity("IfcProject", GlobalId=_gid("project"), Name="P", UnitsInContext=ua)
    building = f.create_entity("IfcBuilding", GlobalId=_gid("building"), Name="B")
    l1 = f.create_entity("IfcBuildingStorey", GlobalId=_gid("l1"), Name="Level 1")
    l2 = f.create_entity("IfcBuildingStorey", GlobalId=_gid("l2"), Name="Level 2")
    f.create_entity("IfcRelAggregates", GlobalId=_gid("r-pb"), RelatingObject=project, RelatedObjects=[building])
    f.create_entity("IfcRelAggregates", GlobalId=_gid("r-bss"), RelatingObject=building, RelatedObjects=[l1, l2])

    m_c30 = f.create_entity("IfcMaterial", Name="Concrete C30")
    wt_old = f.create_entity("IfcWallType", GlobalId=_gid("wt-old"), Name="Basic Wall:200")
    wt_new = f.create_entity("IfcWallType", GlobalId=_gid("wt-new"), Name="Basic Wall:300")
    walls = {}

    def add_wall(name, storey, type_entity=None):
        w = f.create_entity("IfcWall", GlobalId=_gid(name), Name=name)
        walls[name] = w
        f.create_entity(
            "IfcRelContainedInSpatialStructure",
            GlobalId=guid.new(),
            RelatingStructure=storey,
            RelatedElements=[w],
        )
        f.create_entity(
            "IfcRelAssociatesMaterial",
            GlobalId=guid.new(),
            RelatedObjects=[w],
            RelatingMaterial=m_c30,
        )
        if type_entity is not None:
            f.create_entity(
                "IfcRelDefinesByType",
                GlobalId=guid.new(),
                RelatedObjects=[w],
                RelatingType=type_entity,
            )
        ps = f.create_entity(
            "IfcPropertySet",
            GlobalId=guid.new(),
            Name="Pset_WallCommon",
            HasProperties=[
                f.create_entity(
                    "IfcPropertySingleValue",
                    Name="Reference",
                    NominalValue=f.create_entity("IfcLabel", wrappedValue=f"Ref-{name}"),
                ),
                f.create_entity(
                    "IfcPropertySingleValue",
                    Name="IsExternal",
                    NominalValue=f.create_entity("IfcBoolean", wrappedValue=True),
                ),
            ],
        )
        f.create_entity(
            "IfcRelDefinesByProperties",
            GlobalId=guid.new(),
            RelatedObjects=[w],
            RelatingPropertyDefinition=ps,
        )
        return w

    def add_quantity(w, q_cls, q_name, value):
        q = f.create_entity(q_cls, Name=q_name, **{q_cls_value_attr(q_cls): value})
        qset = f.create_entity(
            "IfcElementQuantity",
            GlobalId=guid.new(),
            Name="Qto_WallBaseQuantities",
            Quantities=[q],
        )
        f.create_entity(
            "IfcRelDefinesByProperties",
            GlobalId=guid.new(),
            RelatedObjects=[w],
            RelatingPropertyDefinition=qset,
        )

    def q_cls_value_attr(q_cls):
        return {
            "IfcQuantityLength": "LengthValue",
            "IfcQuantityVolume": "VolumeValue",
        }[q_cls]

    w0 = add_wall("wall-0", l1)
    cust = f.create_entity(
        "IfcPropertySet",
        GlobalId=guid.new(),
        Name="Pset_Custom",
        HasProperties=[
            f.create_entity(
                "IfcPropertySingleValue",
                Name="Reference",
                NominalValue=f.create_entity(
                    "IfcLabel", wrappedValue="CustomRev1" if rev == 2 else "CustomRev0"
                ),
            )
        ],
    )
    f.create_entity(
        "IfcRelDefinesByProperties",
        GlobalId=guid.new(),
        RelatedObjects=[w0],
        RelatingPropertyDefinition=cust,
    )

    add_wall("wall-1", l2 if rev == 2 else l1)
    w2 = add_wall("wall-2", l1)
    add_wall("wall-3", l1)
    add_quantity(walls["wall-3"], "IfcQuantityLength", "Length", 4000.0 if rev == 2 else 3000.0)

    w4 = add_wall("wall-4", l1)
    if rev == 2:
        add_quantity(w4, "IfcQuantityVolume", "NetVolume", 2.5)

    add_wall("wall-5", l1)
    add_wall("wall-7", l1)
    w8 = add_wall("wall-8", l1)
    add_wall("wall-type", l1, type_entity=wt_new if rev == 2 else wt_old)

    w8_extra_props = (
        [
            ("PropRemovedNone", None),
            ("PropPresent", f.create_entity("IfcLabel", wrappedValue="x")),
        ]
        if rev == 1
        else [
            ("PropAddedNone", None),
            ("PropPresent", f.create_entity("IfcLabel", wrappedValue="x")),
        ]
    )
    ps8 = f.create_entity(
        "IfcPropertySet",
        GlobalId=guid.new(),
        Name="Pset_Nullable",
        HasProperties=[
            f.create_entity("IfcPropertySingleValue", Name=k, NominalValue=v)
            for k, v in w8_extra_props
        ],
    )
    f.create_entity(
        "IfcRelDefinesByProperties",
        GlobalId=guid.new(),
        RelatedObjects=[w8],
        RelatingPropertyDefinition=ps8,
    )

    if rev == 2:
        for rel in w2.HasAssociations:
            if rel.is_a("IfcRelAssociatesMaterial"):
                rel.RelatingMaterial = f.create_entity("IfcMaterial", Name="Concrete C50")
        walls["wall-5"].GlobalId = _gid("wall-5-rekeyed")
        add_wall("wall-new", l1)
    else:
        add_wall("wall-6", l1)

    f.write(str(path))
    return path.read_bytes()


def test_full_ifc_revision_pipeline_compare_via_db_and_api(tmp_path):
    session_factory = create_session_factory(f"sqlite:///{tmp_path / 'compare.db'}", create_tables=True)
    uow_factory = lambda: SqlAlchemyUnitOfWork(session_factory)
    storage = LocalFileStorage(str(tmp_path / "storage"))
    parser = IfcOpenShellParser()

    project = Project(name="CMP Project", code=f"CMP-{uuid.uuid4().hex[:6]}")
    model = Model(project_id=project.id, name="ARC", source_model_identifier="CMP_ARC")
    with uow_factory() as uow:
        uow.projects.add(project)
        uow.models.add_model(model)
        uow.commit()

    versions = []
    for rev in (1, 2):
        content = _build_revision_file(tmp_path / f"rev{rev}.ifc", rev)
        uri = storage.save(f"models/{model.id}/rev{rev}.ifc", content)
        mv = ModelVersion(
            model_id=model.id,
            version_label=f"rev{rev}",
            source_application="Revit",
            file_name=f"rev{rev}.ifc",
            file_hash=f"hash-{rev}",
            idempotency_key=f"idem-cmp-{rev}-{uuid.uuid4().hex}",
            file_uri=uri,
            file_size_bytes=len(content),
        )
        with uow_factory() as uow:
            uow.models.add_version(mv)
            uow.commit()
        ProcessModelVersionUseCase(uow_factory, storage, parser).execute(mv.id)
        versions.append(mv)

    with uow_factory() as uow:
        for mv in versions:
            v = uow.models.get_version(mv.id)
            assert v.status == ModelVersionStatus.PROCESSED
            assert v.ifc_schema == "IFC2X3"

    res = CompareModelVersionsUseCase(uow_factory).execute(versions[0].id, versions[1].id)
    assert (res.added_count, res.removed_count, res.changed_count, res.unchanged_count) == (2, 2, 7, 1)
    assert len(res.changes) == 11

    by_gid = {}
    for c in res.changes:
        by_gid.setdefault(c.global_id, []).append(c)

    assert by_gid[_gid("wall-new")][0].change_type == "added"
    assert by_gid[_gid("wall-6")][0].change_type == "removed"
    assert by_gid[_gid("wall-5")][0].change_type == "removed"
    assert by_gid[_gid("wall-5-rekeyed")][0].change_type == "added"

    assert by_gid[_gid("wall-0")][0].changed_fields == ["property:Pset_Custom.Reference"]
    assert by_gid[_gid("wall-1")][0].changed_fields == ["level_name"]
    assert by_gid[_gid("wall-2")][0].changed_fields == ["material_names"]
    assert by_gid[_gid("wall-3")][0].changed_fields == ["quantity:Qto_WallBaseQuantities.Length"]
    assert by_gid[_gid("wall-4")][0].changed_fields == ["quantity:Qto_WallBaseQuantities.NetVolume"]
    assert sorted(by_gid[_gid("wall-8")][0].changed_fields) == [
        "property:Pset_Nullable.PropAddedNone",
        "property:Pset_Nullable.PropRemovedNone",
    ]
    assert by_gid[_gid("wall-type")][0].changed_fields == ["type_name"]

    settings = AppSettings(
        database_url=f"sqlite:///{tmp_path / 'compare.db'}",
        create_tables_on_startup=False,
        seed_demo_data=False,
        storage_dir=str(tmp_path / "storage"),
    )
    q = type("Q", (), {"enqueue_ifc_processing": lambda self, vid: "job"})()
    app = create_app(settings=settings, uow_factory=uow_factory, storage=storage, job_queue=q)
    client = TestClient(app)
    resp = client.get(f"/api/v1/model-versions/{versions[0].id}/compare/{versions[1].id}")
    assert resp.status_code == 200, resp.text
    payload = resp.json()
    assert (payload["added_count"], payload["removed_count"], payload["changed_count"], payload["unchanged_count"]) == (
        2,
        2,
        7,
        1,
    )
    assert len(payload["changes"]) == 11
