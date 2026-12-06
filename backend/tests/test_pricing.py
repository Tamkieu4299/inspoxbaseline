"""Retail VND rounding — regression tests for exact vs 10,000₫ snap."""

from app.pricing import apply_retail_price_on_save, round_retail_vnd


def test_round_retail_small_amounts_unchanged():
    assert round_retail_vnd(5_799) == 5_799
    assert round_retail_vnd(9_999) == 9_999


def test_round_retail_nearest_10k():
    assert round_retail_vnd(5_799_000) == 5_800_000
    assert round_retail_vnd(4_321_000) == 4_320_000
    assert round_retail_vnd(2_859_200) == 2_860_000


def test_apply_retail_respects_exact_flag():
    assert apply_retail_price_on_save(5_799_000, retail_price_exact=True) == 5_799_000
    assert apply_retail_price_on_save(5_799_000, retail_price_exact=False) == 5_800_000


def test_apply_retail_legacy_physical_stock_id():
    assert apply_retail_price_on_save(
        4_321_000,
        product_id=55,
        slug="fh-vot-tennis-head-squared",
        retail_price_exact=False,
    ) == float(4_321_000)