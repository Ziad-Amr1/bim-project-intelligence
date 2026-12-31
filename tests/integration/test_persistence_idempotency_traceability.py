import hashlib
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import ifcopenshell
import ifcopenshell.guid as guid
import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from app.main import create_app
from reka_core.core.settings import AppSettings
from reka_core.infrastructure.persistence.sqlalchemy_uow import (
    SqlAlchemyUnitOfWork,
    create_session_factory,
)
from reka_core.infrastructure.storage.local import LocalFileStorage

REPO_ROOT = Path(__file__).resolve().parents[2]


def _make_alembic_config(db_path: Path, monkeypatch) -> Config:
    monkeypatch.setenv("REKA_DATABASE_URL", f"sqlite:///{str(db_path).replace(chr(92), '/')}")
    cfg = Config()
    cfg.set_main_option("script_location", str(REPO_ROOT / "database" / "migrations"))
    return cfg


def test_alembic_upgrade_downgrade_cycle_for_scoped_idempotency(tmp_path, monkeypatch):
    db_path = tmp_path / "migrated.db"
    cfg = _make_alembic_config(db_path, monkeypatch)
    now = datetime.now(timezone.utc).isoformat()

    command.upgrade(cfg, "b82ecf339125")
    conn = sqlite3.connect(str(db_path))
    try:
        conn.execute(
            "INSERT INTO projects (id, name, created_at, updated_at) VALUES (?, ?, ?, ?)",
            ("p1", "Project 1", now, now),
        )
        for mid, ident in (("m1", "ARC"), ("m2", "STR")):
            conn.execute(
                "INSERT INTO models (id, project_id, name, source_model_identifier, created_at) "
                "VALUES (?, 'p1', ?, ?, ?)",
                (mid, ident, ident, now),
            )
        for vid, mid, key in (("v1", "m1", "k1"), ("v2", "m2", "k2")):
            conn.execute(
                "INSERT INTO model_versions "
                "(id, model_id, version_label, source_application, file_name, file_size_bytes, "
                "file_hash, idempotency_key, status, progress, uploaded_at) "
                "VALUES (?, ?, 'R1', 'Revit', 'a.ifc', 100, 'hash', ?, 'processed', 100.0, ?)",
                (vid, mid, key, now),
            )
        conn.commit()

        command.upgrade(cfg, "head")

        cols = {row[1] for row in conn.execute("PRAGMA table_info('model_versions')").fetchall()}
        assert "processing_warnings" in cols
        assert conn.execute("SELECT processing_warnings FROM model_versions WHERE id='v1'").fetchone()[0] == "[]"

        idx_list = conn.execute("PRAGMA index_list('model_versions')").fetchall()
        ix_rows = {r[1]: r[2] for r in idx_list}
        assert ix_rows["ix_model_versions_idempotency_key"] == 0
        found_composite_unique = False
        for r in idx_list:
            if r[2] == 1:
                cols_of_idx = [
                    c[2] for c in conn.execute(f"PRAGMA index_info('{r[1]}')").fetchall()
                ]
                if cols_of_idx == ["model_id", "idempotency_key"]:
                    found_composite_unique = True
        assert found_composite_unique

        conn.execute(
            "INSERT INTO model_versions "
            "(id, model_id, version_label, source_application, file_name, file_size_bytes, "
            "file_hash, idempotency_key, status, progress, uploaded_at) "
            "VALUES ('v3', 'm2', 'R1', 'Revit', 'b.ifc', 100, 'hash2', 'k1', 'queued', 0.0, ?)",
            (now,),
        )
        conn.commit()

        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                "INSERT INTO model_versions "
                "(id, model_id, version_label, source_application, file_name, file_size_bytes, "
                "file_hash, idempotency_key, status, progress, uploaded_at) "
                "VALUES ('v4', 'm1', 'R2', 'Revit', 'c.ifc', 100, 'hash3', 'k1', 'queued', 0.0, ?)",
                (now,),
            )
        conn.rollback()

        conn.execute("DELETE FROM model_versions WHERE id = 'v3'")
        conn.commit()
    finally:
        conn.close()

    command.downgrade(cfg, "b82ecf339125")
    conn = sqlite3.connect(str(db_path))
    try:
        cols = {row[1] for row in conn.execute("PRAGMA table_info('model_versions')").fetchall()}
        assert "processing_warnings" not in cols
        idx_rows = conn.execute("PRAGMA index_list('model_versions')").fetchall()
        ix = next(r for r in idx_rows if r[1] == "ix_model_versions_idempotency_key")
        assert ix[2] == 1
        assert conn.execute("SELECT COUNT(*) FROM model_versions").fetchone()[0] == 2
    finally:
        conn.close()

    command.upgrade(cfg, "head")


def _build_traceability_ifc() -> bytes:
    f = ifcopenshell.file(schema="IFC2X3")
    mm = f.create_entity("IfcSIUnit", Prefix="MILLI", Name="METRE", UnitType="LENGTHUNIT")
    m2 = f.create_entity("IfcSIUnit", Name="SQUARE_METRE", UnitType="AREAUNIT")
    m3 = f.create_entity("IfcSIUnit", Name="CUBIC_METRE", UnitType="VOLUMEUNIT")
    ua = f.create_entity("IfcUnitAssignment", Units=[mm, m2, m3])
    project = f.create_entity("IfcProject", GlobalId=guid.new(), Name="TraceP", UnitsInContext=ua)
    building = f.create_entity("IfcBuilding", GlobalId=guid.new(), Name="B")
    storey = f.create_entity("IfcBuildingStorey", GlobalId=guid.new(), Name="Level 1", Elevation=0.0)
    f.create_entity("IfcRelAggregates", GlobalId=guid.new(), RelatingObject=project, RelatedObjects=[building])
    f.create_entity("IfcRelAggregates", GlobalId=guid.new(), RelatingObject=building, RelatedObjects=[storey])

    type_pset = f.create_entity(
        "IfcPropertySet",
        GlobalId=guid.new(),
        Name="Pset_WallCommon",
        HasProperties=[
            f.create_entity(
                "IfcPropertySingleValue",
                Name="Reference",
                NominalValue=f.create_entity("IfcLabel", wrappedValue="TYPE_REF"),
            ),
            f.create_entity(
                "IfcPropertySingleValue",
                Name="TypeOnlyProp",
                NominalValue=f.create_entity("IfcLabel", wrappedValue="OnlyOnType"),
            ),
            f.create_entity(
                "IfcPropertySingleValue",
                Name="TypeWidth",
                NominalValue=f.create_entity("IfcLengthMeasure", wrappedValue=300.0),
            ),
        ],
    )
    w_type = f.create_entity(
        "IfcWallType",
        GlobalId=guid.new(),
        Name="WT-Trace",
        ElementType="WallTypeObj",
        HasPropertySets=[type_pset],
    )
    wall = f.create_entity("IfcWall", GlobalId=guid.new(), Name="TraceWall", ObjectType="Raw Object Type")
    f.create_entity(
        "IfcRelDefinesByType", GlobalId=guid.new(), RelatedObjects=[wall], RelatingType=w_type
    )
    f.create_entity(
        "IfcRelContainedInSpatialStructure",
        GlobalId=guid.new(),
        RelatingStructure=storey,
        RelatedElements=[wall],
    )
    f.create_entity(
        "IfcRelAssociatesMaterial",
        GlobalId=guid.new(),
        RelatedObjects=[wall],
        RelatingMaterial=f.create_entity("IfcMaterial", Name="Concrete C40/50 - Low Carbon"),
    )

    occ_ps = f.create_entity(
        "IfcPropertySet",
        GlobalId=guid.new(),
        Name="Pset_WallCommon",
        HasProperties=[
            f.create_entity(
                "IfcPropertySingleValue",
                Name="Reference",
                NominalValue=f.create_entity("IfcLabel", wrappedValue="OCC_REF"),
            )
        ],
    )
    extra_ps = f.create_entity(
        "IfcPropertySet",
        GlobalId=guid.new(),
        Name="Pset_Extra",
        HasProperties=[
            f.create_entity(
                "IfcPropertySingleValue",
                Name="Reference",
                NominalValue=f.create_entity("IfcLabel", wrappedValue="EXTRA_REF"),
            )
        ],
    )
    qset = f.create_entity(
        "IfcElementQuantity",
        GlobalId=guid.new(),
        Name="Qto_WallBaseQuantities",
        Quantities=[
            f.create_entity("IfcQuantityLength", Name="Length", LengthValue=2500.0),
            f.create_entity("IfcQuantityLength", Name="NegativeLen", LengthValue=-50.0),
            f.create_entity("IfcQuantityTime", Name="Duration", TimeValue=7.0),
        ],
    )
    for rel_obj in (occ_ps, extra_ps, qset):
        f.create_entity(
            "IfcRelDefinesByProperties",
            GlobalId=guid.new(),
            RelatedObjects=[wall],
            RelatingPropertyDefinition=rel_obj,
        )

    import tempfile

    out = Path(tempfile.gettempdir()) / f"reka_test_{uuid4().hex}.ifc"
    try:
        f.write(str(out))
        return out.read_bytes()
    finally:
        out.unlink(missing_ok=True)


def _make_sql_client(tmp_path: Path):
    url = f"sqlite:///{tmp_path / 'api.db'}"
    sf = create_session_factory(url, create_tables=True)
    uow_factory = lambda: SqlAlchemyUnitOfWork(sf)
    settings = AppSettings(
        database_url=url,
        create_tables_on_startup=True,
        seed_demo_data=False,
        storage_dir=str(tmp_path / "storage"),
    )
    storage = LocalFileStorage(str(tmp_path / "storage"))
    jobs = []

    class _Q:
        def enqueue_ifc_processing(self, model_version_id):
            jobs.append(model_version_id)
            return f"job-{len(jobs)}"

    app = create_app(settings=settings, uow_factory=uow_factory, storage=storage, job_queue=_Q())
    return TestClient(app), jobs, uow_factory


def test_full_ifc_traceability_roundtrip_and_http_exposure(tmp_path):
    client, jobs, _ = _make_sql_client(tmp_path)
    p_resp = client.post("/api/v1/projects", json={"name": "Trace Project", "code": "TRC"})
    assert p_resp.status_code == 201
    pid = p_resp.json()["id"]

    content = _build_traceability_ifc()
    up = client.post(
        f"/api/v1/projects/{pid}/models",
        files={"file": ("..\\trace.ifc", content, "application/octet-stream")},
        data={
            "source_model_identifier": "  ARC_TRACE.rvt  ",
            "source_application": "Revit 2026",
            "idempotency_key": "  trace-idem-1  ",
            "model_version_label": "  Rev A  ",
        },
    )
    assert up.status_code == 202, up.text
    mv_data = up.json()["model_version"]
    vid = mv_data["id"]
    assert mv_data["version_label"] == "Rev A"
    assert mv_data["ifc_schema"] == "IFC2X3"
    assert mv_data["file_name"] == "trace.ifc"
    assert mv_data["file_hash"] == hashlib.sha256(content).hexdigest()
    assert mv_data["processing_warnings"] == []
    assert len(jobs) == 1

    proc = client.post(f"/api/v1/model-versions/{vid}/process")
    assert proc.status_code == 200, proc.text
    body = proc.json()
    assert body["status"] == "processed"
    assert any("Skipped 1 negative quantity" in w for w in body["processing_warnings"])
    assert body["file_hash"] == hashlib.sha256(content).hexdigest()

    get_mv = client.get(f"/api/v1/model-versions/{vid}").json()
    assert get_mv["processing_warnings"] == body["processing_warnings"]
    assert get_mv["file_hash"] == hashlib.sha256(content).hexdigest()

    els = client.get(f"/api/v1/model-versions/{vid}/elements").json()["items"]
    assert len(els) == 1
    wall = els[0]
    assert wall["type_name"] == "WT-Trace"
    assert wall["object_type"] == "Raw Object Type"
    assert wall["level_name"] == "Level 1"
    assert wall["material_names"] == ["Concrete C40/50 - Low Carbon"]

    by_key = {(p["pset_name"], p["name"]): p for p in wall["properties"]}
    assert by_key[("Pset_WallCommon", "Reference")]["value"] == "OCC_REF"
    assert by_key[("Pset_Extra", "Reference")]["value"] == "EXTRA_REF"
    assert by_key[("Pset_WallCommon", "TypeOnlyProp")]["value"] == "OnlyOnType"
    assert by_key[("Pset_WallCommon", "Reference")]["unit"] is None
    assert by_key[("Pset_WallCommon", "Reference")]["source_path"] == "Pset_WallCommon.Reference"
    width = by_key[("Pset_WallCommon", "TypeWidth")]
    assert width["value"] == pytest.approx(300.0)
    assert width["unit"] == "mm"
    assert width["source_path"] == "Pset_WallCommon.TypeWidth"

    q_resp = client.get(f"/api/v1/model-versions/{vid}/quantities").json()
    assert q_resp["total_items"] == 1
    q = q_resp["items"][0]
    assert q["name"] == "Length"
    assert q["value"] == pytest.approx(2.5)
    assert q["unit"] == "m"
    assert q["qset_name"] == "Qto_WallBaseQuantities"
    assert q["source_type"] == "ifc_quantity"
    assert q["is_estimated"] is False
    assert q["element_global_id"] == wall["global_id"]
    assert q["element_id"] == wall["id"]


def test_http_idempotency_conflict_and_cross_project_isolation(tmp_path):
    client, jobs, _ = _make_sql_client(tmp_path)

    p1_resp = client.post("/api/v1/projects", json={"name": "P1", "code": "P1"})
    assert p1_resp.status_code == 201
    p1 = p1_resp.json()["id"]

    dup_code = client.post("/api/v1/projects", json={"name": "P1 copy", "code": "P1"})
    assert dup_code.status_code == 422

    p2 = client.post("/api/v1/projects", json={"name": "P2"}).json()["id"]

    c1 = _build_traceability_ifc()
    up1 = client.post(
        f"/api/v1/projects/{p1}/models",
        files={"file": ("arc.ifc", c1)},
        data={"source_model_identifier": " ARC.rvt ", "idempotency_key": " shared-key ", "source_application": "Revit"},
    )
    assert up1.status_code == 202
    vid1 = up1.json()["model_version_id"]
    assert len(jobs) == 1

    replay = client.post(
        f"/api/v1/projects/{p1}/models",
        files={"file": ("arc.ifc", c1)},
        data={"source_model_identifier": "ARC.rvt", "idempotency_key": "shared-key", "source_application": "Revit"},
    )
    assert replay.status_code == 202
    assert replay.json()["model_version_id"] == vid1
    assert len(jobs) == 1

    other_bytes = c1 + b"\n# comment revision\n"
    conflict = client.post(
        f"/api/v1/projects/{p1}/models",
        files={"file": ("arc.ifc", other_bytes)},
        data={"source_model_identifier": "ARC.rvt", "idempotency_key": "shared-key", "source_application": "Revit"},
    )
    assert conflict.status_code == 409
    assert "idempotency_key" in conflict.json()["detail"]
    assert len(jobs) == 1

    other_proj = client.post(
        f"/api/v1/projects/{p2}/models",
        files={"file": ("arc.ifc", other_bytes)},
        data={"source_model_identifier": "ARC.rvt", "idempotency_key": "shared-key", "source_application": "Revit"},
    )
    assert other_proj.status_code == 202, other_proj.text
    vid2 = other_proj.json()["model_version_id"]
    assert vid2 != vid1
    assert other_proj.json()["model_version"]["model_id"] != up1.json()["model_version"]["model_id"]
    assert len(jobs) == 2

    detail2 = client.get(f"/api/v1/projects/{p2}").json()
    assert len(detail2["versions"]) == 1
    assert detail2["versions"][0]["id"] == vid2

    missing_proj = client.post(
        f"/api/v1/projects/{uuid4()}/models",
        files={"file": ("arc.ifc", c1)},
        data={"source_model_identifier": "ARC.rvt"},
    )
    assert missing_proj.status_code == 404
