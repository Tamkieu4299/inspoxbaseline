"""ProductIn parsing — empty FK strings, required fields."""

from app.schemas import ProductIn


def _minimal(**overrides):
    data = {
        "slug": "x",
        "name": "X",
        "price": 0,
        "category_id": 1,
        "category_ids": [1],
        "images": [],
    }
    data.update(overrides)
    return ProductIn(**data)


def test_collection_id_empty_string_becomes_none():
    p = _minimal(collection_id="")
    assert p.collection_id is None


def test_category_id_empty_string_becomes_none():
    p = _minimal(category_id="")
    assert p.category_id is None


def test_retail_price_exact_persists():
    p = _minimal(retail_price_exact=True, price=5_799_000)
    assert p.retail_price_exact is True
    assert p.price == 5_799_000