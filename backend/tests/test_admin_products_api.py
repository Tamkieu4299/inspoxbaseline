"""Admin product create/update — price rounding + collection_id."""

from tests.conftest import minimal_product_payload


def test_create_product_with_empty_collection_string(api_client, admin_headers, category_id):
    payload = minimal_product_payload(
        category_id,
        slug="bag-empty-collection",
        collection_id="",
    )
    r = api_client.post("/api/admin/products", json=payload, headers=admin_headers)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["collection_id"] is None
    assert body["slug"] == "bag-empty-collection"


def test_price_rounds_on_save_by_default(api_client, admin_headers, category_id):
    payload = minimal_product_payload(
        category_id,
        slug="price-round",
        price=5_799_000,
        retail_price_exact=False,
    )
    r = api_client.post("/api/admin/products", json=payload, headers=admin_headers)
    assert r.status_code == 200, r.text
    assert r.json()["price"] == 5_800_000
    assert r.json()["retail_price_exact"] is False


def test_price_exact_flag_preserves_amount(api_client, admin_headers, category_id):
    payload = minimal_product_payload(
        category_id,
        slug="price-exact",
        price=5_799_000,
        retail_price_exact=True,
    )
    r = api_client.post("/api/admin/products", json=payload, headers=admin_headers)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["price"] == 5_799_000
    assert body["retail_price_exact"] is True


def test_update_product_keeps_exact_price(api_client, admin_headers, category_id):
    create = api_client.post(
        "/api/admin/products",
        json=minimal_product_payload(
            category_id,
            slug="price-exact-update",
            price=1_000_000,
            retail_price_exact=True,
        ),
        headers=admin_headers,
    )
    pid = create.json()["id"]
    put = api_client.put(
        f"/api/admin/products/{pid}",
        json=minimal_product_payload(
            category_id,
            slug="price-exact-update",
            price=5_799_000,
            retail_price_exact=True,
        ),
        headers=admin_headers,
    )
    assert put.status_code == 200, put.text
    assert put.json()["price"] == 5_799_000