#!/usr/bin/env python3
"""Upload Baseline used Aero Nadal images and open a live auction lot."""

from __future__ import annotations

import json
import mimetypes
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import urllib.error
import urllib.request

API = os.environ.get("INSPO_API_URL", "https://baselineclub.vn").rstrip("/")
TENANT = "baseline"
LOGIN_USER = os.environ.get("INSPO_ADMIN_USER", "superadmin")
LOGIN_PASS = os.environ.get("INSPO_ADMIN_PASS", "admin123")

_REPO = Path(__file__).resolve().parents[1]
IMAGE_DIR = _REPO / "SampleImages" / "baseline" / "usedrackets" / "aeronadal"

PRODUCT = {
    "slug": "babolat-pure-aero-nadal-used",
    "name": "BABOLAT PURE AERO RAFA (NADAL)",
    "name_vi": "BABOLAT PURE AERO RAFA (NADAL)",
    "subtitle": "PRE-OWNED · AUCTION",
    "subtitle_vi": "ĐÃ QUA SỬ DỤNG · ĐẤU GIÁ",
    "price": 4_200_000,
    "brand": "babolat",
    "badge": "USED",
}

AUCTION = {
    "starting_bid": 2_500_000,
    "min_increment": 100_000,
    "reserve_price": 4_000_000,
    "status": "live",
    "is_published": True,
    "headline": "Rare Aero Nadal — open ascending bids",
    "headline_vi": "Aero Nadal hiếm — đấu giá tăng dần",
}

IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp", ".gif"}


def _request(method: str, path: str, token: str, data: dict | None = None) -> object:
    headers = {"Authorization": f"Bearer {token}", "X-Tenant": TENANT}
    body = None
    if data is not None:
        body = json.dumps(data).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(f"{API}{path}", data=body, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=180) as resp:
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


def _multipart_upload(token: str, path: Path) -> dict:
    boundary = "----InspoBoundary7MA4YWxk"
    ctype = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    file_data = path.read_bytes()
    body = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="file"; filename="{path.name}"\r\n'
        f"Content-Type: {ctype}\r\n\r\n"
    ).encode() + file_data + f"\r\n--{boundary}--\r\n".encode()
    req = urllib.request.Request(
        f"{API}/api/admin/media/upload",
        data=body,
        headers={
            "Authorization": f"Bearer {token}",
            "X-Tenant": TENANT,
            "Content-Type": f"multipart/form-data; boundary={boundary}",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=300) as resp:
        return json.loads(resp.read().decode())


def _image_paths(folder: Path) -> list[Path]:
    files = [p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in IMAGE_SUFFIXES]
    return sorted(files, key=lambda x: x.name.lower())


def _ensure_category(token: str) -> int:
    cats = _request("GET", "/api/admin/categories", token)
    for c in cats:
        if c["slug"] == "used-rackets":
            return int(c["id"])
    created = _request(
        "POST",
        "/api/admin/categories",
        token,
        {
            "slug": "used-rackets",
            "name": "USED RACKETS",
            "name_vi": "Vợt đã qua sử dụng",
            "nav_order": 35,
            "content_blocks": [],
        },
    )
    return int(created["id"])


def _find_product(token: str, slug: str) -> dict | None:
    for p in _request("GET", "/api/admin/products", token):
        if p["slug"] == slug:
            return p
    return None


def _upsert_product(token: str, used_cat: int, images: list[dict]) -> dict:
    payload = {
        **PRODUCT,
        "category_id": used_cat,
        "category_ids": [used_cat],
        "collection_id": None,
        "images": images,
        "gallery_layout": "slideshow",
        "is_active": True,
        "colors": [{"name": "AS SHOWN", "hex": "#1a1a1a"}],
        "sizes": [{"name": "GRIP AS LISTED", "available": True}],
        "is_featured": True,
        "is_bestseller": False,
        "tech_specs": [],
        "features": [],
    }
    existing = _find_product(token, PRODUCT["slug"])
    if existing:
        return _request("PUT", f"/api/admin/products/{existing['id']}", token, {**existing, **payload})
    return _request("POST", "/api/admin/products", token, payload)


def _ensure_bidding_enabled(token: str) -> None:
    site = _request("GET", "/api/admin/site", token)
    if site.get("bidding_enabled"):
        return
    site["bidding_enabled"] = True
    _request("PUT", "/api/admin/site", token, site)
    print("Enabled bidding_enabled on Baseline site settings.")


def _upsert_auction(token: str, product_id: int) -> dict:
    lots = _request("GET", "/api/admin/auctions", token)
    for lot in lots:
        if lot.get("product_id") == product_id:
            ends = (datetime.now(timezone.utc) + timedelta(days=7)).replace(tzinfo=None)
            payload = {
                **AUCTION,
                "product_id": product_id,
                "ends_at": ends.isoformat(),
            }
            print(f"Updating auction lot id={lot['id']} …")
            return _request("PUT", f"/api/admin/auctions/{lot['id']}", token, payload)

    ends = (datetime.now(timezone.utc) + timedelta(days=7)).replace(tzinfo=None)
    payload = {
        **AUCTION,
        "product_id": product_id,
        "ends_at": ends.isoformat(),
    }
    print("Creating auction lot …")
    return _request("POST", "/api/admin/auctions", token, payload)


def main() -> int:
    if not IMAGE_DIR.is_dir():
        print(f"Missing images: {IMAGE_DIR}", file=sys.stderr)
        return 1
    paths = _image_paths(IMAGE_DIR)
    if not paths:
        print(f"No images in {IMAGE_DIR}", file=sys.stderr)
        return 1

    token = _login()
    print(f"Logged in ({API}).")

    _ensure_bidding_enabled(token)
    used_cat = _ensure_category(token)

    images: list[dict] = []
    for pos, path in enumerate(paths):
        media = _multipart_upload(token, path)
        images.append(
            {
                "media_id": media["id"],
                "url": media["url"],
                "alt": PRODUCT["slug"],
                "position": pos,
                "enabled": True,
            }
        )
        print(f"  uploaded {path.name}")

    product = _upsert_product(token, used_cat, images)
    print(f"Product id={product['id']} slug={product['slug']}")

    lot = _upsert_auction(token, int(product["id"]))
    print(
        f"Auction lot id={lot['id']} status={lot['status']} published={lot['is_published']} "
        f"starting={lot['starting_bid']:,.0f} VND ends_at={lot.get('ends_at')}"
    )
    print("Storefront:")
    print(f"  {API}/products/{PRODUCT['slug']}")
    print(f"  {API}/auctions/{PRODUCT['slug']}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except urllib.error.HTTPError as e:
        print(e.read().decode(), file=sys.stderr)
        raise SystemExit(1)