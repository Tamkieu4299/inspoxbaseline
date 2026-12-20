"""Mirror Tennis Warehouse CDN images into Baseline MinIO."""

from __future__ import annotations

import re
from urllib.parse import urlparse

import httpx
from sqlalchemy.orm import Session

from .minio_client import save_file

_IMG_HOST = "img.tennis-warehouse.com"
_SKIP_FRAGMENTS = (
    "fpcache/240/marketing",
    "drawer.jpg",
    ".svg",
    "icon-logo",
    "rspa.svg",
)


def is_tw_content_image(url: str) -> bool:
    if not url or _IMG_HOST not in url.lower():
        return False
    low = url.lower()
    if any(s in low for s in _SKIP_FRAGMENTS):
        return False
    return any(
        x in low
        for x in (
            "watermark/",
            "graphics-resizer/",
            "content_images/",
            "/marketing/",
            "rsg.php",
        )
    )


def mirror_tw_image(
    db: Session,
    tenant_id: int,
    url: str,
    *,
    client: httpx.Client,
    cache: dict[str, tuple[str, int]],
) -> tuple[str | None, int | None]:
    if not is_tw_content_image(url):
        return url, None
    if url in cache:
        u, mid = cache[url]
        return u, mid
    try:
        r = client.get(url, timeout=60.0, follow_redirects=True)
        r.raise_for_status()
        ctype = r.headers.get("content-type", "image/jpeg").split(";")[0].strip()
        if not ctype.startswith("image/"):
            return url, None
        ext = ".jpg"
        if "png" in ctype:
            ext = ".png"
        elif "webp" in ctype:
            ext = ".webp"
        path = urlparse(url).path
        base = re.sub(r"[^a-z0-9._-]+", "_", path.split("/")[-1].split("?")[0] or "tw")[:80]
        media = save_file(db, r.content, f"tw-lc-{base}{ext}", ctype, tenant_id=tenant_id)
        cache[url] = (media.url, media.id)
        return media.url, media.id
    except Exception:
        return url, None


def mirror_blocks_images(
    db: Session,
    tenant_id: int,
    blocks: list[dict],
    *,
    client: httpx.Client,
    cache: dict[str, tuple[str, int]],
    mirror: bool,
) -> tuple[list[dict], int | None]:
    cover_media_id: int | None = None
    if not mirror:
        return blocks, None
    out: list[dict] = []
    for b in blocks:
        if b.get("type") != "image":
            out.append(b)
            continue
        data = dict(b.get("data") or {})
        src = data.get("url") or ""
        new_url, mid = mirror_tw_image(db, tenant_id, src, client=client, cache=cache)
        if new_url:
            data["url"] = new_url
        if cover_media_id is None and mid:
            cover_media_id = mid
        out.append({"type": "image", "data": data})
    return out, cover_media_id