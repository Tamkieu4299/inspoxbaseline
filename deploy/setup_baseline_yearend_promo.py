#!/usr/bin/env python3
"""Baseline year-end interactive homepage promo (Pure Aero trio)."""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request

API = os.environ.get("INSPO_API_URL", "https://baselineclub.vn").rstrip("/")
TENANT = "baseline"
LOGIN_USER = os.environ.get("INSPO_ADMIN_USER", "superadmin")
LOGIN_PASS = os.environ.get("INSPO_ADMIN_PASS", "admin123")

POPUP_ITEMS = [
    {
        "slug": "ha-pure-aero-98-gen9-unstrung",
        "label": "PURE AERO 98 (305G)",
        "compare_at_price": 7_499_000,
    },
    {
        "slug": "ha-pure-aero-gen9-unstrung",
        "label": "PURE AERO (300G)",
        "compare_at_price": 7_199_000,
    },
    {
        "slug": "ha-pure-aero-team-gen9-unstrung",
        "label": "PURE AERO TEAM (285G)",
        "compare_at_price": 6_599_000,
    },
]

# Sale prices on the flyer (catalog must match for popup resolution).
PRICE_PATCHES: dict[str, tuple[float, bool]] = {
    "ha-pure-aero-98-gen9-unstrung": (6_299_000, True),
    "ha-pure-aero-gen9-unstrung": (6_099_000, True),
    "ha-pure-aero-team-gen9-unstrung": (5_799_000, True),
}

# Primary face images in media library (restore if a blind PUT cleared product.images).
HERO_MEDIA_ID: dict[str, int] = {
    "ha-pure-aero-98-gen9-unstrung": 1408,
    "ha-pure-aero-gen9-unstrung": 1407,
    "ha-pure-aero-team-gen9-unstrung": 1401,
}


def _request(method: str, path: str, token: str, data: dict | None = None) -> object:
    headers = {"Authorization": f"Bearer {token}", "X-Tenant": TENANT}
    body = None
    if data is not None:
        body = json.dumps(data).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(f"{API}{path}", data=body, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=120) as resp:
        return json.loads(resp.read().decode())


def _login() -> str:
    payload = json.dumps({"username": LOGIN_USER, "password": LOGIN_PASS}).encode()
    req = urllib.request.Request(
        f"{API}/api/admin/auth/login",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode())["access_token"]


def _product_write_body(product: dict, *, price: float, exact: bool, media_by_id: dict[int, dict]) -> dict:
    skip = {
        "id",
        "category",
        "collection",
        "categories",
        "complements",
        "created_at",
        "updated_at",
    }
    body = {k: v for k, v in product.items() if k not in skip}
    body["price"] = price
    body["retail_price_exact"] = exact
    images = product.get("images") or []
    if not images:
        mid = HERO_MEDIA_ID.get(product["slug"])
        if mid and mid in media_by_id:
            m = media_by_id[mid]
            images = [
                {
                    "media_id": mid,
                    "url": m["url"],
                    "alt": product.get("name") or "",
                    "position": 0,
                    "enabled": True,
                }
            ]
    body["images"] = images
    if "category_ids" not in body or body["category_ids"] is None:
        body["category_ids"] = []
    return body


def _patch_product_prices(token: str) -> None:
    products = _request("GET", "/api/admin/products", token)
    media = _request("GET", "/api/admin/media", token)
    assert isinstance(products, list)
    assert isinstance(media, list)
    media_by_id = {int(m["id"]): m for m in media if isinstance(m, dict)}
    by_slug = {p["slug"]: p for p in products if isinstance(p, dict)}
    for slug, (price, exact) in PRICE_PATCHES.items():
        product = by_slug.get(slug)
        if product is None:
            print(f"  skip price patch — missing product {slug}", file=sys.stderr)
            continue
        body = _product_write_body(product, price=price, exact=exact, media_by_id=media_by_id)
        _request("PUT", f"/api/admin/products/{product['id']}", token, body)
        n_img = len(body.get("images") or [])
        print(f"  price {slug} -> {price:,.0f} (exact={exact}, images={n_img})")


def main() -> int:
    token = _login()
    print("Patching product sale prices…")
    _patch_product_prices(token)

    site = _request("GET", "/api/admin/site", token)
    assert isinstance(site, dict)
    site["home_popup_enabled"] = True
    site["home_popup_media_id"] = None
    site["home_popup_link"] = None
    site["home_popup_items"] = POPUP_ITEMS
    site["home_popup_price"] = None

    for key in ("logo_media", "favicon_media", "home_popup_media"):
        site.pop(key, None)

    updated = _request("PUT", "/api/admin/site", token, site)
    assert isinstance(updated, dict)
    print(
        "Site popup:",
        json.dumps(
            {
                "enabled": updated.get("home_popup_enabled"),
                "media_id": updated.get("home_popup_media_id"),
                "items": updated.get("home_popup_items"),
                "flat_price": updated.get("home_popup_price"),
            },
            indent=2,
        ),
    )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except urllib.error.HTTPError as e:
        print(e.read().decode(), file=sys.stderr)
        raise SystemExit(1) from e