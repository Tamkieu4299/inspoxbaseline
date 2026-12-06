"""Serialize Product ORM rows for API responses."""

from __future__ import annotations

from .baseline_physical_stock import product_retail_price_is_exact
from .models import Product
from .schemas import ProductOut


def serialize_product_out(product: Product, data: dict | None = None) -> ProductOut:
    base = data if data is not None else ProductOut.model_validate(product).model_dump()
    base["retail_price_exact"] = product_retail_price_is_exact(product)
    return ProductOut.model_validate(base)