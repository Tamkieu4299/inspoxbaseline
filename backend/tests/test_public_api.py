"""Smoke tests for storefront API."""

def test_health(api_client):
    r = api_client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_categories_with_tenant_header(api_client, db_session):
    r = api_client.get("/api/categories", headers={"X-Tenant": "baseline"})
    assert r.status_code == 200
    slugs = {c["slug"] for c in r.json()}
    assert "rackets" in slugs