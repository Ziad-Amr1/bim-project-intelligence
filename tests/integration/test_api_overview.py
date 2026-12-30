def test_health_and_ready(seeded_client):
    assert seeded_client.get("/health").status_code == 200
    assert seeded_client.get("/ready").json() == {"status": "ready"}


def test_projects_and_overview(seeded_client):
    projects = seeded_client.get("/api/v1/projects")
    assert projects.status_code == 200
    project_id = projects.json()[0]["id"]

    resp = seeded_client.get(f"/api/v1/projects/{project_id}/overview")
    assert resp.status_code == 200
    data = resp.json()
    kpis = data["kpis"]
    assert kpis["total_elements"] > 100
    assert data["versions_count"] == 2
    assert len(data["elements_by_category"]) > 0
    assert len(data["elements_by_level"]) > 0
    assert len(data["recent_versions"]) == 2

    detail = seeded_client.get(f"/api/v1/projects/{project_id}")
    assert detail.status_code == 200
    assert len(detail.json()["versions"]) == 2


def test_elements_quantities_quality_and_compare_endpoints(seeded_client):
    project_id = seeded_client.get("/api/v1/projects").json()[0]["id"]
    versions = seeded_client.get(f"/api/v1/projects/{project_id}").json()["versions"]
    v_old = sorted(versions, key=lambda v: v["uploaded_at"])[0]["id"]
    v_new = sorted(versions, key=lambda v: v["uploaded_at"])[-1]["id"]

    elements = seeded_client.get(f"/api/v1/model-versions/{v_new}/elements?category=Walls")
    assert elements.status_code == 200
    body = elements.json()
    assert body["total"] > 0
    assert all(item["category"] == "Walls" for item in body["items"])
    assert isinstance(body["items"][0]["properties"], list)

    quantities = seeded_client.get(f"/api/v1/model-versions/{v_new}/quantities")
    assert quantities.status_code == 200

    quality = seeded_client.get(f"/api/v1/model-versions/{v_new}/quality-findings")
    assert quality.status_code == 200
    assert quality.json()["total"] > 0

    compare = seeded_client.get(f"/api/v1/model-versions/{v_old}/compare/{v_new}")
    assert compare.status_code == 200, compare.text
    cmp_data = compare.json()
    assert cmp_data["added_count"] > 0
    assert isinstance(cmp_data["changes"], list)


def test_project_not_found_returns_404(seeded_client):
    resp = seeded_client.get("/api/v1/projects/00000000-0000-0000-0000-000000000000/overview")
    assert resp.status_code == 404
