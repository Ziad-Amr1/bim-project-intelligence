from pathlib import Path
from uuid import uuid4

from reka_core.infrastructure.ifc.ifcopenshell_parser import IfcOpenShellParser


def test_delete_project_cascades_and_returns_404_afterward(seeded_client):
    # Create a fresh project
    created = seeded_client.post(
        "/api/v1/projects",
        json={"name": "Temp Tower", "code": "TMP-DEL", "description": "To be deleted"},
    )
    assert created.status_code == 201
    pid = created.json()["id"]

    # Delete it
    del_resp = seeded_client.delete(f"/api/v1/projects/{pid}")
    assert del_resp.status_code == 204

    # Verify gone
    assert seeded_client.get(f"/api/v1/projects/{pid}").status_code == 404
    assert seeded_client.delete(f"/api/v1/projects/{pid}").status_code == 404

    # Also verify deleting the seeded project with models/versions/elements/quantities/findings succeeds cleanly
    projects = seeded_client.get("/api/v1/projects").json()
    assert len(projects) >= 1
    seeded_id = projects[0]["id"]
    del_seeded = seeded_client.delete(f"/api/v1/projects/{seeded_id}")
    assert del_seeded.status_code == 204
    assert seeded_client.get(f"/api/v1/projects/{seeded_id}").status_code == 404
    assert seeded_client.get("/api/v1/projects").json() == []


def test_spatial_issues_endpoint_separates_located_and_unlocated(seeded_client):
    project_id = seeded_client.get("/api/v1/projects").json()[0]["id"]
    versions = seeded_client.get(f"/api/v1/projects/{project_id}").json()["versions"]
    version_id = versions[0]["id"]

    resp = seeded_client.get(f"/api/v1/model-versions/{version_id}/spatial-issues")
    assert resp.status_code == 200
    body = resp.json()
    assert body["elements_with_spatial_count"] > 0
    assert body["located_count"] == len(body["located_issues"])
    assert body["unlocated_count"] == len(body["unlocated_issues"])
    assert body["located_count"] > 0

    for item in body["located_issues"]:
        assert item["spatial"] is not None
        assert isinstance(item["spatial"]["x"], float)
        assert isinstance(item["spatial"]["y"], float)
        assert isinstance(item["spatial"]["z"], float)

    for item in body["unlocated_issues"]:
        assert item["spatial"] is None


def test_ifc_parser_extracts_real_placement_coordinates(tmp_path: Path):
    import ifcopenshell

    # Build a minimal valid IFC4 file with one placed wall (in mm) and one unplaced beam
    ifc = ifcopenshell.file(schema="IFC4")
    project = ifc.create_entity("IfcProject", GlobalId=ifcopenshell.guid.new(), Name="Spatial Test")
    mm_unit = ifc.create_entity("IfcSIUnit", UnitType="LENGTHUNIT", Prefix="MILLI", Name="METRE")
    project.UnitsInContext = ifc.create_entity("IfcUnitAssignment", Units=[mm_unit])

    origin = ifc.create_entity("IfcCartesianPoint", Coordinates=(5000.0, 2500.0, 3600.0))
    axis = ifc.create_entity("IfcAxis2Placement3D", Location=origin)
    placement = ifc.create_entity("IfcLocalPlacement", RelativePlacement=axis)

    ifc.create_entity(
        "IfcWall",
        GlobalId="placed-wall-gid-0001",
        Name="Placed Wall",
        ObjectPlacement=placement,
    )
    ifc.create_entity(
        "IfcBeam",
        GlobalId="unplaced-beam-gid-0001",
        Name="Unplaced Beam",
        ObjectPlacement=None,
    )

    ifc_path = tmp_path / "spatial_test.ifc"
    ifc.write(str(ifc_path))

    extracted = IfcOpenShellParser().parse(str(ifc_path), uuid4())
    by_gid = {e.global_id: e for e in extracted.elements}

    placed = by_gid["placed-wall-gid-0001"]
    assert placed.spatial is not None
    assert placed.spatial.source == "ifc_placement"
    assert (placed.spatial.x, placed.spatial.y, placed.spatial.z) == (5.0, 2.5, 3.6)

    unplaced = by_gid["unplaced-beam-gid-0001"]
    assert unplaced.spatial is None
