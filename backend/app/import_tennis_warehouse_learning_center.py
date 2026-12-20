"""Import Tennis Warehouse Learning Center articles into Baseline blog posts.

Discovers URLs from sitemap + review listing pages, parses article HTML, adapts to
Vietnamese (machine translation with cache), and upserts BlogPost rows.

    docker exec inspo-backend python -m app.import_tennis_warehouse_learning_center --dry-run --limit 5
    docker exec inspo-backend python -m app.import_tennis_warehouse_learning_center --apply
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from html import unescape
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import httpx
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from .database import SessionLocal, engine
from .import_tennis_warehouse_profiles import (
    USER_AGENT as TW_USER_AGENT,
    TW_BASE,
    TwCatalogItem,
    _load_overrides,
    _match_score,
    parse_tw_listing,
    parse_tw_review,
)
from .models import Base, BlogPost, Product, SiteSettings, Tenant
from .tw_lc_footer import finalize_lc_blocks, is_tw_site_junk, scrub_blocks
from .seed import _migrate_existing
from .seed_learning_center_vi import (
    CAT_GUIDES_RACQUETS,
    CAT_GUIDES_STRINGS,
    CAT_PRODUCT_REVIEW,
    CAT_TENNIS_101,
    RACKET_CATEGORY_SLUGS,
    upsert_post,
)
from .tw_lc_mirror import mirror_blocks_images
from .tw_lc_translate import _load_cache, _save_cache, polish_vi_heading, translate_en_to_vi, translate_list

SITEMAP = f"{TW_BASE}/sitemap.xml"
LISTING_PAGES = (
    "reviewedracquets.html",
    "reviewedshoes.html",
    "reviewedstrings.html",
    "reviewedproduct.html",
)
LC_INDEX = f"{TW_BASE}/learning_center/"
SKIP_PATH_SUFFIXES = (
    "/learning_center/index.html",
    "/learning_center/",
)

TAG_RE = re.compile(
    r"<h([23])[^>]*>(.*?)</h\1>"
    r"|<p[^>]*class=\"[^\"]*review_text[^\"]*\"[^>]*>(.*?)</p>"
    r"|class=\"[^\"]*block_text[^\"]*\"[^>]*>(.*?)</div>\s*</div>"
    r"|<ul[^>]*>(.*?)</ul>"
    r"|<ol[^>]*>(.*?)</ol>"
    r"|<img[^>]+src=\"(https://img\.tennis-warehouse\.com[^\"]+)\"[^>]*>",
    re.I | re.S,
)


def _strip_html(raw: str) -> str:
    s = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", raw, flags=re.I | re.S)
    s = re.sub(r"<br\s*/?>", "\n", s, flags=re.I)
    s = re.sub(r"</p>", "\n\n", s, flags=re.I)
    s = re.sub(r"<[^>]+>", " ", s)
    s = unescape(s)
    s = re.sub(r"[ \t]+", " ", s)
    s = re.sub(r"\n\s*\n+", "\n\n", s)
    return s.strip()


def _slug_from_url(url: str, used: set[str] | None = None) -> str:
    path = urlparse(url).path
    if not re.match(r"(?i)^/learning_center/", path):
        slug = path.strip("/").replace("/", "-")
    else:
        slug = re.sub(r"(?i)^/learning_center/", "", path).replace("/", "-")
    slug = re.sub(r"\.html$", "", slug, flags=re.I)
    slug = re.sub(r"[^a-z0-9-]+", "-", slug.lower())
    slug = re.sub(r"-+", "-", slug).strip("-")
    base = f"tw-{slug}"[:180]
    if used is not None:
        if base in used:
            digest = hashlib.sha1(url.encode("utf-8")).hexdigest()[:8]
            base = f"{base}-{digest}"[:200]
        used.add(base)
    return base[:200]


def _category_for_path(path: str) -> tuple[str, str]:
    p = path.lower()
    if "racquet_review" in p or "/racquet_reviews/" in p:
        return CAT_PRODUCT_REVIEW, "Đánh giá vợt (TW)"
    if "string_review" in p or "/string_reviews/" in p or "/reviews/strings/" in p:
        return CAT_GUIDES_STRINGS, "Đánh giá dây (TW)"
    if "shoe_review" in p or "/shoe_reviews/" in p:
        return CAT_PRODUCT_REVIEW, "Đánh giá giày (TW)"
    if "/tennis_string/" in p or "string" in p and "gear_guides" in p:
        return CAT_GUIDES_STRINGS, "Hướng dẫn — Dây"
    if "/tennis_racquets/" in p or "racquet" in p and "gear_guides" in p:
        return CAT_GUIDES_RACQUETS, "Hướng dẫn — Vợt"
    if "/how_to/" in p or "how-to" in p:
        return CAT_TENNIS_101, "How-to / Tennis 101"
    if "/culture/" in p or "/training/" in p:
        return CAT_TENNIS_101, "Tennis 101"
    if "/tennis_shoes/" in p or "/tennis_bags/" in p or "/tennis_apparel/" in p:
        return CAT_TENNIS_101, "Trang bị tennis"
    return CAT_TENNIS_101, "Trung tâm học tập"


def discover_urls(client: httpx.Client) -> list[str]:
    found: set[str] = set()

    def add_from_html(html: str) -> None:
        for m in re.finditer(r'href="(/[Ll]earning_[Cc]enter/[^"#]+\.html)"', html):
            p = m.group(1).replace(" ", "")
            found.add(f"{TW_BASE}{p}")

    r = client.get(SITEMAP, timeout=90.0)
    r.raise_for_status()
    for loc in re.findall(r"<loc>(https://www\.tennis-warehouse\.com/learning_center[^<]+)</loc>", r.text):
        found.add(loc.split("#")[0])

    add_from_html(client.get(LC_INDEX, timeout=60.0).text)
    for page in LISTING_PAGES:
        try:
            add_from_html(client.get(f"{TW_BASE}/{page}", timeout=90.0).text)
        except httpx.HTTPError:
            continue

    deduped: dict[str, str] = {}
    for u in found:
        if any(u.rstrip("/").lower().endswith(s.rstrip("/").lower()) for s in SKIP_PATH_SUFFIXES):
            continue
        deduped[u.lower()] = u
    return sorted(deduped.values())


@dataclass
class ParsedArticle:
    url: str
    title: str
    blocks: list[dict] = field(default_factory=list)
    excerpt: str = ""


def _trim_related_sections(html: str) -> str:
    m = re.search(r"<h2[^>]*>\s*Related Articles\s*</h2>", html, re.I)
    if m and m.start() > len(html) * 0.35:
        html = html[: m.start()]
    for marker in (
        r'<h2[^>]*>\s*Shop Tennis Racquets\s*</h2>',
        "class=\"article-card__wrap",
    ):
        m2 = re.search(marker, html, re.I)
        if m2 and m2.start() > len(html) * 0.35:
            html = html[: m2.start()]
    return html


def _is_content_image_url(src: str) -> bool:
    from .tw_lc_mirror import is_tw_content_image

    return is_tw_content_image(src)


def parse_tw_lc_html(html: str, url: str) -> ParsedArticle | None:
    title_m = re.search(r"<title>([^<|]+)", html, re.I)
    title = _strip_html(title_m.group(1)) if title_m else ""
    title = re.sub(r"\s*\|\s*Tennis Warehouse\s*$", "", title, flags=re.I).strip()
    h1_m = re.search(r"<h1[^>]*>(.*?)</h1>", html, re.S | re.I)
    if h1_m:
        title = _strip_html(h1_m.group(1)) or title
    if not title:
        return None

    main_m = re.search(r'<main[^>]*id="main_content"[^>]*>(.*?)</main>', html, re.S | re.I)
    main = main_m.group(1) if main_m else html
    body_m = re.search(
        r'class="content_body-container[^"]*"[^>]*>(.*)',
        main,
        re.S | re.I,
    )
    chunk = _trim_related_sections(body_m.group(1) if body_m else main)

    blocks: list[dict] = []
    first_image: str | None = None

    for m in TAG_RE.finditer(chunk):
        if m.group(1):
            level = m.group(1)
            text = _strip_html(m.group(2))
            if not text or len(text) < 2:
                continue
            blocks.append({"type": "heading", "data": {"text": text}})
            continue
        para = m.group(3) or m.group(4)
        if para:
            text = _strip_html(para)
            if len(text) < 40:
                continue
            blocks.append({"type": "text", "data": {"body": text}})
            continue
        ul = m.group(5) or m.group(6)
        if ul:
            items = [_strip_html(li) for li in re.findall(r"<li[^>]*>(.*?)</li>", ul, re.S | re.I)]
            items = [i for i in items if len(i) > 2]
            if items:
                blocks.append({"type": "list", "data": {"items": items[:40]}})
            continue
        img_src = m.group(7)
        if img_src and _is_content_image_url(img_src):
            if not first_image:
                first_image = img_src
            blocks.append(
                {
                    "type": "image",
                    "data": {
                        "url": img_src,
                        "caption": "",
                        "fit": "contain",
                        "layout": "banner" if not blocks else "default",
                    },
                }
            )

    if not blocks and "breakdown_summary" in html:
        review = parse_tw_review(html)
        intro_m = re.search(r'class="[^"]*review_text[^"]*"[^>]*>(.*?)</p>', chunk, re.S | re.I)
        if intro_m:
            intro = _strip_html(intro_m.group(1))
            if intro:
                blocks.append({"type": "text", "data": {"body": intro}})
        if review.verdict is not None:
            blocks.append(
                {
                    "type": "list",
                    "data": {
                        "items": [f"TW final verdict score: {review.verdict}/10"],
                    },
                }
            )

    if not blocks:
        return None

    excerpt = ""
    for b in blocks:
        if b["type"] == "text":
            excerpt = (b["data"].get("body") or "")[:500]
            break

    pa = ParsedArticle(url=url, title=title, blocks=scrub_blocks(blocks), excerpt=excerpt)
    return pa


def parse_webfetch_markdown(md: str, url: str) -> ParsedArticle | None:
    text = md.strip()
    if text.startswith("# Content from "):
        text = text.split("\n", 1)[1].strip()
    lines = text.splitlines()
    title = ""
    blocks: list[dict] = []
    para: list[str] = []
    list_items: list[str] = []
    in_list = False
    hero: str | None = None

    def flush_para() -> None:
        nonlocal para, in_list, list_items
        if in_list and list_items:
            items = [i for i in list_items if not is_tw_site_junk(i)]
            if items:
                blocks.append({"type": "list", "data": {"items": items}})
            list_items = []
            in_list = False
        body = "\n".join(para).strip()
        para = []
        if len(body) >= 30:
            blocks.append({"type": "text", "data": {"body": body}})

    for raw in lines:
        line = raw.rstrip()
        if line.startswith("Page image:"):
            flush_para()
            hero = line.split(":", 1)[1].strip()
            continue
        if line.startswith("# ") and not title:
            flush_para()
            title = line[2:].strip()
            continue
        if line.startswith("## "):
            flush_para()
            blocks.append({"type": "heading", "data": {"text": line[3:].strip()}})
            continue
        if line.startswith("### "):
            flush_para()
            blocks.append({"type": "heading", "data": {"text": line[4:].strip()}})
            continue
        if line.startswith("- ") or line.startswith("* "):
            flush_para()
            in_list = True
            item = line[2:].strip()
            if not is_tw_site_junk(item):
                list_items.append(item)
            continue
        if in_list and line.strip() and not line.startswith("|"):
            item = line.strip()
            if not is_tw_site_junk(item):
                list_items.append(item)
            continue
        if line.strip().startswith("http") and _is_content_image_url(line.strip()):
            flush_para()
            blocks.append(
                {
                    "type": "image",
                    "data": {"url": line.strip(), "fit": "contain", "caption": ""},
                }
            )
            continue
        if line.strip() == "":
            flush_para()
            continue
        if line.startswith("|") or line.startswith("© ") or is_tw_site_junk(line):
            continue
        para.append(line)

    flush_para()
    title = re.sub(r"\s*\|\s*Tennis Warehouse\s*$", "", title, flags=re.I).strip()
    if not title:
        for b in blocks:
            if b.get("type") == "heading":
                title = (b.get("data") or {}).get("text") or ""
                if title:
                    break
    if hero and _is_content_image_url(hero):
        blocks.insert(
            0,
            {
                "type": "image",
                "data": {"url": hero, "fit": "contain", "layout": "banner", "caption": ""},
            },
        )
    if not title or not blocks:
        return None
    excerpt = next((b["data"].get("body", "")[:500] for b in blocks if b["type"] == "text"), "")
    return ParsedArticle(url=url, title=title, blocks=scrub_blocks(blocks), excerpt=excerpt)


def _article_from_bundle_row(row: dict[str, Any]) -> ParsedArticle | None:
    url = row.get("url") or ""
    if row.get("html"):
        return parse_tw_lc_html(row["html"], url)
    if row.get("markdown"):
        return parse_webfetch_markdown(row["markdown"], url)
    blocks = row.get("blocks") or []
    title = row.get("title") or ""
    if title and blocks:
        return ParsedArticle(
            url=url,
            title=title,
            blocks=blocks,
            excerpt=(row.get("excerpt") or "")[:500],
        )
    return None


def export_bundle_from_html_dir(html_dir: str, out_path: str) -> dict[str, Any]:
    root = Path(html_dir)
    manifest_path = root / "manifest.json"
    articles: list[dict[str, Any]] = []
    stats = {"exported": 0, "skipped_empty": 0, "errors": []}
    entries: list[dict[str, Any]]
    if manifest_path.is_file():
        entries = json.loads(manifest_path.read_text(encoding="utf-8"))
    else:
        entries = [{"url": "", "html_path": str(p)} for p in sorted(root.glob("*.html"))]
    for ent in entries:
        url = ent.get("url") or ""
        hp = ent.get("html_path") or ""
        if not hp:
            continue
        try:
            html = Path(hp).read_text(encoding="utf-8", errors="replace")
            if not url:
                canon = re.search(r'rel="canonical" href="([^"]+)"', html, re.I)
                url = canon.group(1) if canon else ""
            parsed = parse_tw_lc_html(html, url) if url else None
            if not parsed:
                stats["skipped_empty"] += 1
                continue
            articles.append(
                {
                    "url": parsed.url,
                    "title": parsed.title,
                    "excerpt": parsed.excerpt,
                    "blocks": parsed.blocks,
                    "path": urlparse(parsed.url).path,
                }
            )
            stats["exported"] += 1
        except Exception as exc:  # noqa: BLE001
            stats["errors"].append({"path": hp, "error": str(exc)[:200]})
    payload = {"version": 1, "articles": articles}
    Path(out_path).write_text(json.dumps(payload, ensure_ascii=False, indent=0), encoding="utf-8")
    stats["bundle_path"] = out_path
    return stats


def _vi_blocks(blocks: list[dict], cache: dict[str, str], *, translate: bool) -> list[dict]:
    out: list[dict] = []
    for b in blocks:
        typ = b.get("type") or "text"
        data = dict(b.get("data") or {})
        if typ == "heading":
            en = data.get("text") or ""
            vi = polish_vi_heading(translate_en_to_vi(en, cache=cache, enabled=translate))
            data["text_vi"] = vi
        elif typ == "text":
            en = data.get("body") or ""
            if not data.get("body_vi"):
                data["body_vi"] = translate_en_to_vi(en, cache=cache, enabled=translate)
        elif typ == "list":
            items = list(data.get("items") or [])
            data["items_vi"] = translate_list(items, cache=cache, enabled=translate)
        elif typ == "image":
            cap = data.get("caption") or ""
            if cap:
                data["caption_vi"] = translate_en_to_vi(cap, cache=cache, enabled=translate)
        out.append({"type": typ, "data": data})
    return out


def _is_racket_product(product: Product) -> bool:
    slugs = {getattr(c, "slug", None) for c in (product.categories or [])}
    if product.category:
        slugs.add(product.category.slug)
    if slugs & RACKET_CATEGORY_SLUGS:
        return True
    name = (product.name_vi or product.name or "").lower()
    return name.startswith("vợt") or " tennis " in f" {name} "


def _match_product_for_title(
    title: str,
    products: list[Product],
    catalog: list[TwCatalogItem],
) -> str | None:
    fake_name = re.sub(r"\s+racquet review\s*$", "", title, flags=re.I).strip()
    fake_name = re.sub(r"\s+review\s*$", "", fake_name, flags=re.I).strip()
    tw_item = TwCatalogItem(code="", name=fake_name, brand="", review_path="")
    best: Product | None = None
    best_score = 0.0
    for p in products:
        if not _is_racket_product(p):
            continue
        s = _match_score(p, tw_item)
        if s > best_score:
            best_score = s
            best = p
    if best and best_score >= 0.34:
        return best.slug

    title_tokens = set(re.findall(r"[a-z0-9]+", fake_name.lower()))
    for p in products:
        pt = set(re.findall(r"[a-z0-9]+", (p.name or "").lower()))
        if len(title_tokens & pt) >= 3:
            return p.slug
    return None


def export_bundle(
    path: str,
    *,
    limit: int | None = None,
    sleep_s: float = 0.35,
) -> dict[str, Any]:
    out_path = Path(path)
    articles: list[dict[str, Any]] = []
    stats = {"discovered": 0, "exported": 0, "skipped_empty": 0, "errors": []}

    with httpx.Client(headers={"User-Agent": TW_USER_AGENT}, follow_redirects=True) as client:
        urls = discover_urls(client)
        stats["discovered"] = len(urls)
        if limit:
            urls = urls[:limit]
        for url in urls:
            try:
                r = client.get(url, timeout=90.0)
                if r.status_code >= 400:
                    stats["errors"].append({"url": url, "error": f"HTTP {r.status_code}"})
                    continue
                parsed = parse_tw_lc_html(r.text, url)
                if not parsed or not parsed.blocks:
                    stats["skipped_empty"] += 1
                    continue
                articles.append(
                    {
                        "url": parsed.url,
                        "title": parsed.title,
                        "excerpt": parsed.excerpt,
                        "blocks": parsed.blocks,
                        "path": urlparse(url).path,
                    }
                )
                stats["exported"] += 1
            except Exception as exc:  # noqa: BLE001
                stats["errors"].append({"url": url, "error": str(exc)[:200]})
            time.sleep(sleep_s)

    payload = {"version": 1, "articles": articles}
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=0), encoding="utf-8")
    stats["bundle_path"] = str(out_path)
    return stats


def import_bundle(
    path: str,
    *,
    dry_run: bool = True,
    translate: bool = True,
    mirror_images: bool = True,
    slug_prefix: str = "tw-",
) -> dict[str, Any]:
    bundle = json.loads(Path(path).read_text(encoding="utf-8"))
    articles = bundle.get("articles") or []
    stats: dict[str, Any] = {
        "dry_run": dry_run,
        "bundle_articles": len(articles),
        "parsed": 0,
        "created": 0,
        "updated": 0,
        "skipped_empty": 0,
        "errors": [],
    }
    cache = _load_cache()
    Base.metadata.create_all(bind=engine)

    db = SessionLocal()
    try:
        tenant = db.scalar(select(Tenant).where(Tenant.slug == "baseline"))
        if tenant is None:
            raise SystemExit("Tenant baseline not found")
        _migrate_existing(db, tenant.id)
        db.commit()

        products = list(
            db.scalars(
                select(Product)
                .where(Product.tenant_id == tenant.id, Product.is_active.is_(True))
                .options(
                    selectinload(Product.category),
                    selectinload(Product.categories),
                )
            )
        )
        catalog: list[TwCatalogItem] = []
        site = db.scalar(select(SiteSettings).where(SiteSettings.tenant_id == tenant.id))
        footer_contact = site.footer_contact if site else None
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        used_slugs: set[str] = set()
        image_cache: dict[str, tuple[str, int]] = {}

        with httpx.Client(headers={"User-Agent": TW_USER_AGENT}, follow_redirects=True) as img_client:
            for i, row in enumerate(articles, start=1):
                try:
                    parsed = _article_from_bundle_row(row)
                    if not parsed or not parsed.blocks:
                        stats["skipped_empty"] += 1
                        continue
                    url = parsed.url
                    title = parsed.title
                    path = row.get("path") or urlparse(url).path
                    blocks_en = finalize_lc_blocks(list(parsed.blocks), url, footer_contact)
                    stats["parsed"] += 1
                    slug = _slug_from_url(url or f"https://x/{path}", used_slugs)
                    if not slug.startswith(slug_prefix):
                        slug = f"{slug_prefix}{slug.lstrip('tw-')}"[:200]

                    cat, cat_vi = _category_for_path(path)
                    product_slugs: list[str] = []
                    if "racquet_reviews" in path.lower():
                        ps = _match_product_for_title(title, products, catalog)
                        if ps:
                            product_slugs = [ps]

                    excerpt = (parsed.excerpt or row.get("excerpt") or "")[:500]
                    blocks_en, cover_media_id = mirror_blocks_images(
                        db,
                        tenant.id,
                        blocks_en,
                        client=img_client,
                        cache=image_cache,
                        mirror=mirror_images and not dry_run,
                    )
                    blocks = _vi_blocks(blocks_en, cache, translate=translate)
                    title_vi = polish_vi_heading(
                        translate_en_to_vi(title, cache=cache, enabled=translate)
                    )
                    excerpt_vi = translate_en_to_vi(excerpt, cache=cache, enabled=translate)

                    payload = {
                        "slug": slug,
                        "title": title[:300],
                        "title_vi": title_vi[:300],
                        "excerpt": (excerpt or title)[:500],
                        "excerpt_vi": (excerpt_vi or title_vi)[:500],
                        "content": blocks,
                        "learning_category": cat,
                        "learning_category_vi": cat_vi,
                        "product_slugs": product_slugs,
                        "cover_image_id": cover_media_id,
                        "is_active": True,
                        "published_at": now,
                    }
                    result = upsert_post(db, tenant.id, payload, dry_run)
                    if result in ("created", "would-create"):
                        stats["created"] += 1
                    elif result in ("updated", "would-update"):
                        stats["updated"] += 1
                    if not dry_run and i % 25 == 0:
                        db.commit()
                        _save_cache(cache)
                        print(f"... bundle {i}/{len(articles)} committed", flush=True)
                except Exception as exc:  # noqa: BLE001
                    db.rollback()
                    stats["errors"].append({"url": row.get("url"), "error": str(exc)[:200]})

        if not dry_run:
            db.commit()
        _save_cache(cache)
    finally:
        db.close()
    return stats


def fix_tw_footer_posts(*, dry_run: bool = True) -> dict[str, Any]:
    stats: dict[str, Any] = {"dry_run": dry_run, "matched": 0, "updated": 0, "errors": []}
    db = SessionLocal()
    try:
        tenant = db.scalar(select(Tenant).where(Tenant.slug == "baseline"))
        if tenant is None:
            raise SystemExit("Tenant baseline not found")
        site = db.scalar(select(SiteSettings).where(SiteSettings.tenant_id == tenant.id))
        footer_contact = site.footer_contact if site else None
        posts = list(
            db.scalars(
                select(BlogPost).where(
                    BlogPost.tenant_id == tenant.id,
                    BlogPost.slug.startswith("tw-"),
                )
            )
        )
        for post in posts:
            try:
                stats["matched"] += 1
                src = ""
                content = list(post.content or [])
                for b in reversed(content):
                    if b.get("type") != "text":
                        continue
                    blob = f"{(b.get('data') or {}).get('body') or ''} {(b.get('data') or {}).get('body_vi') or ''}"
                    m = re.search(r"https://www\.tennis-warehouse\.com/learning_center[^\s)]+", blob)
                    if m:
                        src = m.group(0).rstrip(").,]")
                        break
                if not src and post.slug.startswith("tw-"):
                    src = f"https://www.tennis-warehouse.com/learning_center/{post.slug.removeprefix('tw-')}.html"
                new_content = finalize_lc_blocks(content, src, footer_contact)
                if new_content == content:
                    continue
                if dry_run:
                    stats["updated"] += 1
                    continue
                post.content = new_content
                stats["updated"] += 1
            except Exception as exc:  # noqa: BLE001
                stats["errors"].append({"slug": post.slug, "error": str(exc)[:200]})
        if not dry_run:
            db.commit()
    finally:
        db.close()
    return stats


def run(
    *,
    dry_run: bool = True,
    limit: int | None = None,
    sleep_s: float = 0.4,
    translate: bool = True,
    slug_prefix: str = "tw-",
) -> dict[str, Any]:
    Base.metadata.create_all(bind=engine)
    stats: dict[str, Any] = {
        "dry_run": dry_run,
        "discovered": 0,
        "parsed": 0,
        "skipped_empty": 0,
        "created": 0,
        "updated": 0,
        "errors": [],
    }
    cache = _load_cache()

    with httpx.Client(headers={"User-Agent": TW_USER_AGENT}, follow_redirects=True) as client:
        urls = discover_urls(client)
        stats["discovered"] = len(urls)
        if limit:
            urls = urls[:limit]
        print(f"Importing {len(urls)} TW Learning Center URLs…", flush=True)

        listing_html = client.get(f"{TW_BASE}/reviewedracquets.html", timeout=90.0).text
        catalog = parse_tw_listing(listing_html)
        overrides = _load_overrides()

        db = SessionLocal()
        try:
            tenant = db.scalar(select(Tenant).where(Tenant.slug == "baseline"))
            if tenant is None:
                raise SystemExit("Tenant baseline not found")
            _migrate_existing(db, tenant.id)
            db.commit()

            products = list(
                db.scalars(
                    select(Product)
                    .where(Product.tenant_id == tenant.id, Product.is_active.is_(True))
                    .options(
                        selectinload(Product.category),
                        selectinload(Product.categories),
                    )
                )
            )

            now = datetime.now(timezone.utc).replace(tzinfo=None)
            used_slugs: set[str] = set()

            for i, url in enumerate(urls, start=1):
                slug = _slug_from_url(url, used_slugs)
                if not slug.startswith(slug_prefix):
                    slug = f"{slug_prefix}{slug.lstrip('tw-')}"[:200]
                try:
                    html = client.get(url, timeout=90.0).text
                    parsed = parse_tw_lc_html(html, url)
                    if not parsed or not parsed.blocks:
                        stats["skipped_empty"] += 1
                        continue
                    stats["parsed"] += 1

                    path = urlparse(url).path
                    cat, cat_vi = _category_for_path(path)
                    product_slugs: list[str] = []
                    if "racquet_reviews" in path.lower():
                        ps = _match_product_for_title(parsed.title, products, catalog)
                        if ps:
                            product_slugs = [ps]

                    blocks_en = parsed.blocks
                    blocks = _vi_blocks(blocks_en, cache, translate=translate)
                    title_vi = polish_vi_heading(
                        translate_en_to_vi(parsed.title, cache=cache, enabled=translate)
                    )
                    excerpt_vi = translate_en_to_vi(parsed.excerpt, cache=cache, enabled=translate)

                    payload = {
                        "slug": slug,
                        "title": parsed.title[:300],
                        "title_vi": title_vi[:300],
                        "excerpt": (parsed.excerpt or parsed.title)[:500],
                        "excerpt_vi": (excerpt_vi or title_vi)[:500],
                        "content": blocks,
                        "learning_category": cat,
                        "learning_category_vi": cat_vi,
                        "product_slugs": product_slugs,
                        "is_active": True,
                        "published_at": now,
                    }
                    result = upsert_post(db, tenant.id, payload, dry_run)
                    if result == "created":
                        stats["created"] += 1
                    elif result == "updated":
                        stats["updated"] += 1
                    elif result == "would-create":
                        stats["created"] += 1
                    elif result == "would-update":
                        stats["updated"] += 1

                    if not dry_run and i % 25 == 0:
                        db.commit()
                        _save_cache(cache)
                        print(f"... {i}/{len(urls)} committed", flush=True)
                except Exception as exc:  # noqa: BLE001
                    db.rollback()
                    stats["errors"].append({"url": url, "error": str(exc)[:200]})
                time.sleep(sleep_s)

            if not dry_run:
                db.commit()
            _save_cache(cache)
        finally:
            db.close()

    return stats


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="Import TW Learning Center into Baseline blog posts")
    ap.add_argument("--dry-run", action="store_true", help="Do not write to database")
    ap.add_argument("--apply", action="store_true", help="Persist blog posts")
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--sleep", type=float, default=0.4, help="Delay between HTTP requests")
    ap.add_argument("--no-translate", action="store_true", help="Keep Vietnamese fields same as English")
    ap.add_argument(
        "--export-bundle",
        metavar="PATH",
        help="Crawl TW from this machine and write JSON bundle (for VPS import)",
    )
    ap.add_argument(
        "--import-bundle",
        metavar="PATH",
        help="Load bundle JSON and upsert posts (no TW HTTP)",
    )
    ap.add_argument(
        "--export-html-dir",
        nargs=2,
        metavar=("HTML_DIR", "OUT_PATH"),
        help="Build bundle JSON from cached Playwright HTML directory",
    )
    ap.add_argument(
        "--no-mirror-images",
        action="store_true",
        help="Keep hotlinked TW image URLs (default: mirror into MinIO)",
    )
    ap.add_argument(
        "--fix-footers",
        action="store_true",
        help="Strip TW references and footer junk from existing tw-* posts",
    )
    args = ap.parse_args(argv)
    dry_run = not args.apply
    if args.dry_run:
        dry_run = True

    if args.fix_footers:
        stats = fix_tw_footer_posts(dry_run=dry_run)
        print(
            f"TW LC fix-footers: matched={stats['matched']} updated={stats['updated']} "
            f"errors={len(stats['errors'])} dry_run={stats['dry_run']}"
        )
        return

    if args.export_bundle:
        stats = export_bundle(args.export_bundle, limit=args.limit, sleep_s=args.sleep)
        print(
            f"TW LC export: discovered={stats['discovered']} exported={stats['exported']} "
            f"skipped_empty={stats['skipped_empty']} errors={len(stats['errors'])} "
            f"path={stats.get('bundle_path')}"
        )
        return

    if args.export_html_dir:
        stats = export_bundle_from_html_dir(args.export_html_dir[0], args.export_html_dir[1])
        print(
            f"TW LC html export: exported={stats['exported']} skipped_empty={stats['skipped_empty']} "
            f"errors={len(stats['errors'])} path={stats.get('bundle_path')}"
        )
        return

    if args.import_bundle:
        stats = import_bundle(
            args.import_bundle,
            dry_run=dry_run,
            translate=not args.no_translate,
            mirror_images=not args.no_mirror_images,
        )
        print(
            f"TW LC bundle import: articles={stats['bundle_articles']} parsed={stats['parsed']} "
            f"created={stats['created']} updated={stats['updated']} "
            f"errors={len(stats['errors'])} dry_run={stats['dry_run']}"
        )
        return

    stats = run(
        dry_run=dry_run,
        limit=args.limit,
        sleep_s=args.sleep,
        translate=not args.no_translate,
    )
    print(
        f"TW LC import: discovered={stats['discovered']} parsed={stats['parsed']} "
        f"skipped_empty={stats['skipped_empty']} created={stats['created']} "
        f"updated={stats['updated']} errors={len(stats['errors'])} dry_run={stats['dry_run']}"
    )
    if stats["errors"][:5]:
        for e in stats["errors"][:5]:
            print(" error:", e, file=sys.stderr)
    if stats["errors"]:
        parsed_n = stats.get("parsed") or 0
        sys.exit(1 if parsed_n and len(stats["errors"]) > parsed_n // 2 else 0)


if __name__ == "__main__":
    main()