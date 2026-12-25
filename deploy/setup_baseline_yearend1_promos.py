#!/usr/bin/env python3
"""Baseline year-end promo set from SampleImages/baseline/promotion/yearend1 flyers.

Creates four homepage trending collections (flyer hero art + SKUs), patches retail
prices, and configures the interactive homepage popup per campaign.

Usage:
  python3 deploy/setup_baseline_yearend1_promos.py --apply
  python3 deploy/setup_baseline_yearend1_promos.py --apply --popup pure-aero
  INSPO_API_URL=https://baselineclub.vn INSPO_ADMIN_PASS=… python3 deploy/setup_baseline_yearend1_promos.py --apply
"""

from __future__ import annotations

import argparse
import json
import mimetypes
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

_REPO = Path(__file__).resolve().parents[1]
ASSET_DIR = _REPO / "SampleImages" / "baseline" / "promotion" / "yearend1"

API = os.environ.get("INSPO_API_URL", "https://baselineclub.vn").rstrip("/")
TENANT = "baseline"
LOGIN_USER = os.environ.get("INSPO_ADMIN_USER", "superadmin")
LOGIN_PASS = os.environ.get("INSPO_ADMIN_PASS", "admin123")

# Flyer filenames (instagram export order) → logical promo key
FLYER_FILES: dict[str, str] = {
    "blade-v10": "1798000821617_1837737120791554494_593881387900552451_dd590072ffe9c9b67c458e5e021c264b.jpg",
    "defyer": "1798000821632_1837737120791554494_593881387900552451_fe073dd819d6bba6077b91a1528444b0.jpg",
    "pure-aero": "1798000821645_1837737120791554494_593881387900552451_c4220531db72c1858b8e0b7527c73d94.jpg",
    "head-squared": "1798000821658_1837737120791554494_593881387900552451_0e0836ada86780afc6ab40742e54e41a.jpg",
}

COLLECTION_DEFS: dict[str, dict] = {
    "yearend-pure-aero": {
        "flyer": "pure-aero",
        "name": "Pure Aero Year-End",
        "name_vi": "Pure Aero cuối năm",
        "tagline": "Spin • speed • control — website pricing.",
        "tagline_vi": "Xoáy • tốc độ • kiểm soát — giá ưu đãi trên web.",
        "display_order": 0,
        "badge": "Year-end",
    },
    "yearend-blade-v10": {
        "flyer": "blade-v10",
        "name": "Blade V10 Year-End",
        "name_vi": "Blade V10 cuối năm",
        "tagline": "Wilson control line — three weights in stock.",
        "tagline_vi": "Dòng kiểm soát Wilson — ba mức trọng lượng.",
        "display_order": 1,
        "badge": "New",
    },
    "yearend-defyer": {
        "flyer": "defyer",
        "name": "Wilson Defyer",
        "name_vi": "Wilson Defyer",
        "tagline": "Power • spin • speed for modern baseliners.",
        "tagline_vi": "Lực • xoáy • tốc độ cho lối đánh cuối sân.",
        "display_order": 2,
        "badge": "New",
    },
    "yearend-head-squared": {
        "flyer": "head-squared",
        "name": "Head Squared",
        "name_vi": "Head Squared",
        "tagline": "Flexible power for beginner to intermediate.",
        "tagline_vi": "Trợ lực, linh hoạt — người mới đến trung cấp.",
        "display_order": 3,
        "badge": "Deal",
    },
}

PRODUCT_LINES: dict[str, list[dict]] = {
    "pure-aero": [
        {"slug": "ha-pure-aero-team-gen9-unstrung", "label": "PURE AERO TEAM (285G)", "price": 5_799_000},
        {"slug": "ha-pure-aero-gen9-unstrung", "label": "PURE AERO 100 (300G)", "price": 6_099_000},
        {"slug": "ha-pure-aero-98-gen9-unstrung", "label": "PURE AERO 98 (305G)", "price": 6_299_000},
    ],
    "blade-v10": [
        {"slug": "ts-vot-tennis-wilson-blade-100l-v10-frm-2-wr208311u2", "label": "BLADE V10 100L (285G)", "price": 5_555_000},
        {"slug": "ts-vot-tennis-wilson-blade-100-v10-frm-2-wr208211u2-5503", "label": "BLADE V10 100 (300G)", "price": 5_678_000},
        {"slug": "ts-vot-tennis-wilson-blade-98-16x19-v10-frm-2-wr207811u2-5502", "label": "BLADE V10 98 (305G)", "price": 5_678_000},
    ],
    "defyer": [
        {
            "slug": "ts-vot-tennis-wilson-defyer-100-v1-chua-cang-day-wr215411u2",
            "label": "DEFYER 100L (285G)",
            "price": 5_555_000,
        },
    ],
    "head-squared": [
        {"slug": "fh-vot-tennis-head-squared", "label": "HEAD SQUARED (295G)", "price": 4_200_000},
    ],
}

POPUP_SERIES_KEYS: dict[str, str] = {
    "pure-aero": "home.promo.seriesLine.pureAero",
    "blade-v10": "home.promo.seriesLine.blade",
    "defyer": "home.promo.seriesLine.defyer",
    "head-squared": "home.promo.seriesLine.headSquared",
}

SLUG_TO_COLLECTION = {
    "pure-aero": "yearend-pure-aero",
    "blade-v10": "yearend-blade-v10",
    "defyer": "yearend-defyer",
    "head-squared": "yearend-head-squared",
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


def _multipart_upload(token: str, path: Path) -> dict:
    boundary = "----InspoYearend1Boundary"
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
    with urllib.request.urlopen(req, timeout=180) as resp:
        return json.loads(resp.read().decode())


def _product_write_body(product: dict, *, price: float, exact: bool = True) -> dict:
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
    if "category_ids" not in body or body["category_ids"] is None:
        body["category_ids"] = []
    return body


def _ensure_collection(token: str, slug: str, spec: dict, hero_media_id: int) -> int:
    cols = _request("GET", "/api/admin/collections", token)
    assert isinstance(cols, list)
    existing = next((c for c in cols if c.get("slug") == slug), None)
    payload = {
        "slug": slug,
        "name": spec["name"],
        "name_vi": spec["name_vi"],
        "tagline": spec["tagline"],
        "tagline_vi": spec["tagline_vi"],
        "display_order": spec["display_order"],
        "badge": spec.get("badge"),
        "is_featured": True,
        "is_active": True,
        "hero_image_id": hero_media_id,
        "description": None,
        "description_vi": None,
        "content_blocks": [],
        "content_blocks_vi": None,
    }
    if existing:
        payload["id"] = existing["id"]
        out = _request("PUT", f"/api/admin/collections/{existing['id']}", token, payload)
    else:
        out = _request("POST", "/api/admin/collections", token, payload)
    assert isinstance(out, dict)
    return int(out["id"])


def _apply_popup(token: str, campaign: str) -> None:
    key = campaign.replace("_", "-")
    if key not in PRODUCT_LINES:
        raise SystemExit(f"Unknown popup campaign: {campaign}")
    items = [{"slug": row["slug"], "label": row["label"]} for row in PRODUCT_LINES[key]]
    series = POPUP_SERIES_KEYS[key]
    site = _request("GET", "/api/admin/site", token)
    assert isinstance(site, dict)
    site["home_popup_enabled"] = True
    site["home_popup_media_id"] = None
    site["home_popup_link"] = f"series:{series}"
    site["home_popup_items"] = items
    site["home_popup_price"] = None
    for media_key in ("logo_media", "favicon_media", "home_popup_media"):
        site.pop(media_key, None)
    updated = _request("PUT", "/api/admin/site", token, site)
    print("Home popup:", json.dumps(updated.get("home_popup_items"), indent=2))
    print("Series line key:", site["home_popup_link"])


def _apply_home_trending(token: str) -> None:
    home = _request("GET", "/api/admin/home", token)
    assert isinstance(home, dict)
    home["trending_title"] = "YEAR-END OFFERS"
    home["trending_title_vi"] = "ƯU ĐÃI CUỐI NĂM"
    home["trending_view_all_label"] = "ALL COLLECTIONS"
    home["trending_view_all_label_vi"] = "TẤT CẢ BỘ SƯU TẬP"
    home["trending_view_all_url"] = "/collections"
    sections = home.get("sections") or []
    if not sections:
        sections = [
            {"id": "hero", "enabled": True},
            {"id": "trending", "enabled": True, "limit": 4},
            {"id": "latest_drops", "enabled": True, "limit": 8, "show_view_all": True},
            {"id": "master", "enabled": True},
        ]
    for item in sections:
        if isinstance(item, dict) and item.get("id") == "trending":
            item["enabled"] = True
            item["limit"] = 4
    home["sections"] = sections
    for media_key in ("hero_media", "master_media", "brand_hero_media"):
        home.pop(media_key, None)
    _request("PUT", "/api/admin/home", token, home)
    print("Home trending title set to YEAR-END OFFERS (4 collection tiles).")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="Push changes to admin API")
    parser.add_argument(
        "--popup",
        default="pure-aero",
        choices=["pure-aero", "blade-v10", "defyer", "head-squared"],
        help="Which flyer line powers the interactive homepage popup (default: pure-aero)",
    )
    parser.add_argument("--skip-prices", action="store_true")
    parser.add_argument("--skip-collections", action="store_true")
    parser.add_argument("--skip-home", action="store_true")
    parser.add_argument("--skip-popup", action="store_true")
    args = parser.parse_args()

    if not args.apply:
        print("Dry run — pass --apply to push to", API)
        for slug, spec in COLLECTION_DEFS.items():
            line = spec["flyer"]
            skus = [p["slug"] for p in PRODUCT_LINES[line]]
            print(f"  {slug}: {len(skus)} SKU(s)")
        print("Popup campaign:", args.popup)
        return 0

    if not ASSET_DIR.is_dir():
        print(f"Missing assets: {ASSET_DIR}", file=sys.stderr)
        return 1

    token = _login()
    media_by_flyer: dict[str, int] = {}
    for flyer_key, filename in FLYER_FILES.items():
        path = ASSET_DIR / filename
        if not path.is_file():
            print(f"Missing flyer: {path}", file=sys.stderr)
            return 1
        uploaded = _multipart_upload(token, path)
        media_by_flyer[flyer_key] = int(uploaded["id"])
        print(f"Uploaded {flyer_key} → media {uploaded['id']}")

    products = _request("GET", "/api/admin/products", token)
    assert isinstance(products, list)
    by_slug = {p["slug"]: p for p in products if isinstance(p, dict)}

    collection_ids: dict[str, int] = {}
    if not args.skip_collections:
        cols = _request("GET", "/api/admin/collections", token)
        assert isinstance(cols, list)
        for col in cols:
            if col.get("slug") not in COLLECTION_DEFS and col.get("is_featured"):
                body = {k: v for k, v in col.items() if k not in ("products", "hero_media")}
                body["is_featured"] = False
                for k in ("hero_media",):
                    body.pop(k, None)
                _request("PUT", f"/api/admin/collections/{col['id']}", token, body)

        for coll_slug, spec in COLLECTION_DEFS.items():
            flyer = spec["flyer"]
            hero_id = media_by_flyer[flyer]
            cid = _ensure_collection(token, coll_slug, spec, hero_id)
            collection_ids[coll_slug] = cid
            print(f"Collection {coll_slug} id={cid}")

    if not args.skip_prices:
        print("Patching retail prices…")
        for line_key, rows in PRODUCT_LINES.items():
            coll_slug = SLUG_TO_COLLECTION[line_key]
            cid = collection_ids.get(coll_slug)
            for row in rows:
                product = by_slug.get(row["slug"])
                if product is None:
                    print(f"  WARN missing product {row['slug']}", file=sys.stderr)
                    continue
                body = _product_write_body(product, price=row["price"], exact=True)
                if cid:
                    body["collection_id"] = cid
                if row["slug"] == "fh-vot-tennis-head-squared":
                    body["name"] = "HEAD SQUARED"
                    body["name_vi"] = "Vợt HEAD Squared"
                _request("PUT", f"/api/admin/products/{product['id']}", token, body)
                print(f"  {row['slug']} → {row['price']:,.0f}₫")

    if not args.skip_home:
        _apply_home_trending(token)

    if not args.skip_popup:
        _apply_popup(token, args.popup)

    print("Done. Redeploy frontend if HomePromoPopup series-line change is not live yet.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except urllib.error.HTTPError as e:
        print(e.read().decode(), file=sys.stderr)
        raise SystemExit(1) from e