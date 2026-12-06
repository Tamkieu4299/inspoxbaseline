#!/usr/bin/env python3
"""Import sellable posts from Baseline Facebook fan pages into the storefront.

Uses Playwright (headless) to read public timeline + photos (no login).
Prices default to 0 → storefront shows「Liên hệ」.

Env:
  INSPO_API_URL   default https://baselineclub.vn
  INSPO_ADMIN_USER / INSPO_ADMIN_PASS
  FB_STORAGE_STATE  optional Playwright storage JSON (logged-in Facebook) for full post history

Run:
  python3 deploy/import_baseline_fb_fanpage.py
  python3 deploy/import_baseline_fb_fanpage.py --dry-run
"""

from __future__ import annotations

import argparse
import json
import mimetypes
import os
import re
import sys
import tempfile
import time
import unicodedata
import urllib.error
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

API = os.environ.get("INSPO_API_URL", "https://baselineclub.vn").rstrip("/")
TENANT = "baseline"
LOGIN_USER = os.environ.get("INSPO_ADMIN_USER", "superadmin")
LOGIN_PASS = os.environ.get("INSPO_ADMIN_PASS", "admin123")

PAGES = {
    "club": "61592847184311",
    "studio": "61564808380011",
}

PRICE_RE = re.compile(r"(\d{1,3}(?:\.\d{3})+)\s*(?:₫|đ|VND)", re.I)
CAPTION_NOISE = (
    "chỉ báo trạng thái",
    "đang hoạt động",
    "có thể là hình ảnh",
    "thích",
    "bình luận",
    "xem thêm",
)
GENERIC_TITLES = frozenset(
    {
        "pre-owned tennis racket",
        "fanpage (club)",
        "fanpage (studio)",
    }
)
PRODUCT_HINTS = (
    "vợt",
    "racket",
    "head",
    "babolat",
    "yonex",
    "wilson",
    "bag",
    "túi",
    "black friday",
    "₫",
    "giá",
    "custom",
    "used",
    "pure",
    "ezone",
    "blade",
    "tour bag",
)

SLUG_ALIASES = {
    "black-friday-head-squared": "fh-vot-tennis-head-squared",
    "head-squared": "fh-vot-tennis-head-squared",
    "head-tour-bag-l-pick-your-color": "head-tour-bag-l-pick-your-color",
}

BAGS_CATEGORY_SLUG = "tennis-bags"
ACCESSORIES_CATEGORY_SLUG = "accessories"
BAG_COLOR_HEX = {
    "blue": "#1d4ed8",
    "purple": "#7e22ce",
    "orange": "#ea580c",
}


def slugify(title: str) -> str:
    title = title.rstrip("!")
    t = unicodedata.normalize("NFKD", title)
    t = "".join(c for c in t if not unicodedata.combining(c))
    t = t.lower()
    t = re.sub(r"[^a-z0-9]+", "-", t)
    t = re.sub(r"-+", "-", t).strip("-")
    return (t or "fanpage-item")[:80]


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


def download_image_via_playwright(context, url: str, dest: Path) -> bool:
    """FB CDN often 403s bare urllib; reuse Playwright request context."""
    target = url if "?" in url else f"{url}?stp=dst-jpg_s960x960"
    resp = context.request.get(target, timeout=120_000)
    if not resp.ok:
        return False
    body = resp.body()
    if len(body) < 1024:
        return False
    dest.write_bytes(body)
    return True


def post_group_key(url: str) -> str | None:
    m = re.search(r"_(\d{14,20})_", url)
    return m.group(1) if m else None


def post_group_key_short(url: str) -> str | None:
    full = post_group_key(url)
    return full[:12] if full else None


def parse_price_vnd(text: str) -> int:
    m = PRICE_RE.search(text.replace(",", "."))
    if not m:
        return 0
    return int(m.group(1).replace(".", ""))


def trim_caption_headline(segment: str) -> str:
    """Keep the post headline, not the full expanded marketing body."""
    segment = segment.strip()
    if not segment:
        return ""
    body_starts = re.compile(
        r"\s+(?:Một|Chiếc|Nhanh|Website:|https?://|BLACK FRIDAY PRICE|Chỉ áp dụng)",
        re.I,
    )
    m = body_starts.search(segment)
    if m and m.start() > 8:
        segment = segment[: m.start()].strip()

    if "!" in segment:
        head, rest = segment.split("!", 1)
        head = head.strip()
        rest = rest.strip()
        if head and len(head) <= 100 and (not rest or body_starts.match(" " + rest[:20])):
            return f"{head}!"

    if "\n" in segment:
        first = segment.split("\n")[0].strip()
        if len(first) >= 4:
            segment = first

    return segment.strip(" –—-|.,")[:120]


def parse_product_name_from_caption(text: str) -> str:
    """Derive storefront title from a Facebook post's visible caption (innerText)."""
    raw = re.sub(r"\s+", " ", (text or "")).strip()
    if len(raw) < 12:
        return ""
    low = raw.lower()
    if any(n in low for n in CAPTION_NOISE) and "·" not in raw and "|" not in raw:
        return ""

    segment = raw
    if "·" in raw:
        for part in reversed(raw.split("·")):
            part = part.strip()
            if len(part) < 6:
                continue
            plow = part.lower()
            if plow.startswith(("thích", "chỉ báo", "đang hoạt")):
                continue
            segment = part
            break

    for stop in (
        "… Xem thêm",
        "Xem thêm",
        " Thích",
        "Thích",
        " Bình luận",
        "Bình luận",
    ):
        if stop in segment:
            segment = segment.split(stop)[0]

    segment = re.sub(r"\s*\+\d+\s*$", "", segment).strip()
    if "|" in segment:
        segment = segment.split("|", 1)[0].strip()
    segment = PRICE_RE.sub("", segment).strip(" –—-|.,!")

    if len(segment) < 4:
        return ""
    seg_low = segment.lower()
    if any(n in seg_low for n in CAPTION_NOISE):
        return ""
    if re.fullmatch(r"\d+\s*(ngày|giờ|phút|tuần)", seg_low):
        return ""
    return trim_caption_headline(segment)


def _caption_flat(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "")).strip()


def parse_bag_colorways(text: str) -> list[dict]:
    found: list[dict] = []
    seen: set[str] = set()
    for name in re.findall(r"\b(Blue|Purple|Orange|Red|Black|White|Green)\b", text, re.I):
        key = name.lower()
        if key in seen:
            continue
        seen.add(key)
        found.append({"name": name.capitalize(), "hex": BAG_COLOR_HEX.get(key, "#333333")})
    return found


def formal_product_copy(
    title: str, text: str, *, price: int = 0, variant_color: str | None = None
) -> dict:
    """Tone: storefront-formal; source: expanded fanpage caption."""
    flat = _caption_flat(text)
    base: dict = {}

    if is_bag_post(title, flat):
        colors = parse_bag_colorways(text)
        color_names = [c["name"] for c in colors] or ["Blue", "Purple", "Orange"]
        color_en = ", ".join(color_names)
        display = title.rstrip("!").replace("–", "—").strip()
        if variant_color:
            vc = variant_color.strip().title()
            root = display.split("—")[0].split("–")[0].strip()
            base = {
                "description_vi": (
                    f"{root} — phối màu {vc}. Túi tennis cỡ L với không gian rộng cho vợt và phụ kiện. "
                    "Vui lòng liên hệ Baseline Club để xác nhận tồn kho và nhận báo giá."
                ),
                "description": (
                    f"{root}, {vc} colorway. Size-L tennis bag with room for rackets and court accessories. "
                    "Contact Baseline Club to confirm stock and pricing."
                ),
                "colors": [
                    {
                        "name": vc,
                        "hex": BAG_COLOR_HEX.get(vc.lower(), "#333333"),
                    }
                ],
            }
        else:
            base = {
            "description_vi": (
                f"{display} là túi tennis cỡ L với không gian rộng, phù hợp mang vợt và phụ kiện khi ra sân. "
                f"Các màu hiện có: {color_en}. "
                "Vui lòng liên hệ Baseline Club để xác nhận tồn kho theo màu và nhận báo giá chính thức."
            ),
            "description": (
                f"The {display} is a size-L tennis bag with generous space for rackets and court accessories. "
                f"Available colorways: {color_en}. "
                "Please contact Baseline Club to confirm color availability and official pricing."
            ),
            "features": [
                {
                    "title": "Size L tour bag",
                    "title_vi": "Túi tour cỡ L",
                    "description": "Room for multiple rackets and essentials.",
                    "description_vi": "Đủ chỗ cho nhiều vợt và đồ mang theo khi thi đấu.",
                },
                {
                    "title": f"Colorways: {color_en}",
                    "title_vi": f"Tùy chọn màu: {color_en}",
                    "description": "Select your preferred color when ordering.",
                    "description_vi": "Chọn màu khi đặt hàng; xác nhận tồn kho qua Baseline Club.",
                },
            ],
            "colors": colors
            or [{"name": "Blue", "hex": BAG_COLOR_HEX["blue"]}, {"name": "Purple", "hex": BAG_COLOR_HEX["purple"]}, {"name": "Orange", "hex": BAG_COLOR_HEX["orange"]}],
            "sizes": [{"name": "L", "available": True}],
            "subtitle": "TENNIS BAG",
            "subtitle_vi": "TÚI TENNIS",
            "badge": "NEW",
            "brand": "head",
            }
        if not variant_color:
            base.setdefault("sizes", [{"name": "L", "available": True}])
            base.setdefault("subtitle", "TENNIS BAG")
            base.setdefault("subtitle_vi", "TÚI TENNIS")
            base.setdefault("badge", "NEW")
            base.setdefault("brand", "head")
        else:
            base.setdefault("sizes", [{"name": "L", "available": True}])
            base.setdefault("subtitle", "TENNIS BAG")
            base.setdefault("subtitle_vi", "TÚI TENNIS")
            base.setdefault("badge", "NEW")
            base.setdefault("brand", "head")
        return base

    body = flat
    headline = parse_product_name_from_caption(flat) or title
    if headline and headline in body:
        idx = body.find(headline) + len(headline)
        body = body[idx:].strip(" –—-|.")
    body = re.split(
        r"\s+(?:BLACK FRIDAY PRICE|Website:|https?://|Nhanh tay|Chỉ áp dụng|Ẩn bớt)\b",
        body,
        maxsplit=1,
        flags=re.I,
    )[0].strip()
    body = PRICE_RE.sub("", body).strip(" .")

    if body and len(body) > 24:
        desc_vi = body
        if desc_vi.endswith("!"):
            desc_vi = desc_vi[:-1] + "."
        desc_vi = re.sub(
            r"\b(Nhanh tay book đi.*?hết hàng!?)",
            "",
            desc_vi,
            flags=re.I,
        ).strip()
        desc_en = (
            f"{headline.rstrip('!')}: {desc_vi}"
            if not re.search(r"[A-Za-z]{80,}", desc_vi)
            else desc_vi
        )
        if price:
            desc_vi += f" Giá niêm yết: {price:,}₫.".replace(",", ".")
            desc_en += f" Listed price: {price:,} VND.".replace(",", ".")
        base["description_vi"] = desc_vi[:1200]
        base["description"] = desc_en[:1200]

    return base


def _item_post_key(item: dict) -> str | None:
    pk = item.get("post_key")
    if pk:
        return pk
    for url in item.get("images") or []:
        gk = post_group_key(url)
        if gk:
            return gk
    return None


def _title_quality(title: str) -> int:
    t = (title or "").strip()
    if not t:
        return 0
    if t.lower() in GENERIC_TITLES or "fanpage" in t.lower():
        return 1
    return 10 + min(len(t), 80)


def merge_catalog_items(items: list[dict]) -> list[dict]:
    by_key: dict[str, dict] = {}
    order: list[str] = []

    def consider(it: dict) -> None:
        key = _item_post_key(it) or (it["images"][0].split("?")[0] if it.get("images") else slugify(it.get("title", "")))
        prev = by_key.get(key)
        if prev is None:
            by_key[key] = it
            order.append(key)
            return
        # Prefer real caption titles; merge images from carousel / photos tab.
        if _title_quality(it.get("title", "")) > _title_quality(prev.get("title", "")):
            keep, drop = it, prev
        else:
            keep, drop = prev, it
        imgs = list(keep.get("images") or [])
        seen = {u.split("?")[0] for u in imgs}
        for u in drop.get("images") or []:
            base = u.split("?")[0]
            if base not in seen:
                imgs.append(u)
                seen.add(base)
        keep["images"] = imgs[:12]
        if not keep.get("price") and drop.get("price"):
            keep["price"] = drop["price"]
        if len((keep.get("text") or "")) < len((drop.get("text") or "")):
            keep["text"] = drop.get("text")
        keep["from_timeline"] = keep.get("from_timeline") or drop.get("from_timeline")
        by_key[key] = keep

    for it in items:
        title = (it.get("title") or "").strip()
        if title.lower() in GENERIC_TITLES:
            it["title"] = ""
        consider(it)

    out: list[dict] = []
    for key in order:
        it = by_key[key]
        if not it.get("images"):
            continue
        if not (it.get("title") or "").strip():
            continue
        out.append(it)
    return out


def expand_bag_variants(items: list[dict]) -> list[dict]:
    """One storefront SKU per bag colorway when the post lists multiple colors."""
    out: list[dict] = []
    for it in items:
        if not is_bag_post(it.get("title", ""), it.get("text", "")):
            out.append(it)
            continue
        colors = parse_bag_colorways(it.get("text", ""))
        imgs = list(it.get("images") or [])
        if len(colors) < 2 or len(imgs) < 2:
            out.append(it)
            continue
        base_title = trim_caption_headline(parse_product_name_from_caption(_caption_flat(it.get("text", "")))) or it[
            "title"
        ]
        base_title = base_title.rstrip("!").replace("–", "—").strip()
        poster_offset = 1 if len(imgs) >= len(colors) + 1 else 0
        for idx, col in enumerate(colors):
            name = col["name"]
            img_idx = min(poster_offset + idx, len(imgs) - 1)
            variant_imgs = [imgs[img_idx]]
            if poster_offset and idx == 0:
                variant_imgs = [imgs[0], imgs[img_idx]]
            variant = dict(it)
            variant["title"] = f"{base_title} — {name}"
            variant["split_slug_suffix"] = slugify(name)
            variant["variant_color"] = name
            variant["images"] = variant_imgs
            variant["post_key"] = f"{it.get('post_key') or 'bag'}-{name.lower()}"
            out.append(variant)
    return out


def filter_bags_only(items: list[dict]) -> list[dict]:
    return [it for it in items if is_bag_post(it.get("title", ""), it.get("text", ""))]


def _resolve_fb_storage_state() -> str | None:
    for candidate in (
        os.environ.get("FB_STORAGE_STATE"),
        str(Path(__file__).resolve().parent / "fb_storage_state.json"),
    ):
        if candidate and Path(candidate).is_file():
            return candidate
    return None


def _is_fb_login_wall(text: str) -> bool:
    low = (text or "").lower()
    return any(
        p in low
        for p in (
            "email hoặc số điện thoại",
            "log in to facebook",
            "đăng nhập",
            "tạo tài khoản mới",
            "this browser is not supported",
            "trình duyệt này không hỗ trợ",
        )
    )


def _scroll_until_stable(page, *, max_rounds: int = 100, sleep_s: float = 0.35) -> int:
    """Scroll timeline/photos until article count stops growing."""
    load_more = (
        "Xem thêm bài viết",
        "Tải thêm",
        "See more posts",
        "See more",
        "Xem thêm",
    )
    prev_articles = 0
    stable = 0
    for rnd in range(max_rounds):
        page.mouse.wheel(0, 4800)
        time.sleep(sleep_s)
        if rnd % 4 == 0:
            for label in load_more:
                try:
                    page.get_by_text(label, exact=False).first.click(timeout=700)
                    time.sleep(0.45)
                except Exception:
                    pass
        try:
            n = page.locator('div[role="article"]').count()
        except Exception:
            n = prev_articles
        if n <= prev_articles:
            stable += 1
            if stable >= 8 and rnd > 12:
                return n
        else:
            stable = 0
            prev_articles = n
    return prev_articles


def scrape_fb_products(
    sources: tuple[str, ...] | None = None,
    *,
    full_scan: bool = False,
) -> tuple[list[dict], list[tuple[str, bytes]]]:
    items: list[dict] = []
    downloaded: list[tuple[str, bytes]] = []

    def cache_image(context, url: str) -> None:
        base = url.split("?")[0]
        candidates = [url, f"{base}?stp=dst-jpg_s960x960", f"{base}?_nc_cat=100"]
        for target in candidates:
            try:
                resp = context.request.get(target, timeout=120_000)
            except Exception:
                continue
            if resp.ok and len(resp.body()) > 2048:
                downloaded.append((base, resp.body()))
                return

    def _sellable_image(url: str, *, full: bool) -> bool:
        if not url or "scontent" not in url or "emoji" in url:
            return False
        if full:
            return "t51.82787" in url or "t39.30808-6" in url
        return "t51.82787-15" in url

    def timeline(context, page, page_id: str, source: str) -> None:
        url = f"https://www.facebook.com/profile.php?id={page_id}"
        page.goto(url, wait_until="domcontentloaded", timeout=90000)
        time.sleep(3)
        rounds = 100 if full_scan else 45
        if full_scan:
            n = _scroll_until_stable(page, max_rounds=rounds)
            print(f"  [{source}] timeline articles after full scroll: {n}")
        else:
            for _ in range(rounds):
                page.mouse.wheel(0, 3200)
                time.sleep(0.35)
            for label in ("Xem thêm bài viết", "Tải thêm", "See more", "Xem thêm"):
                for _ in range(6):
                    try:
                        page.get_by_text(label, exact=False).first.click(timeout=800)
                        time.sleep(0.5)
                    except Exception:
                        break
        page.evaluate(
            """() => {
              for (const a of document.querySelectorAll('div[role="article"]')) {
                for (const el of a.querySelectorAll('[role="button"], span, div')) {
                  const t = (el.innerText||'').trim();
                  if (t === 'Xem thêm' || t.endsWith('Xem thêm')) { try { el.click(); } catch(_){} }
                }
              }
            }"""
        )
        time.sleep(0.8)
        for _ in range(8):
            try:
                page.get_by_text("Xem thêm", exact=False).first.click(timeout=600)
                time.sleep(0.15)
            except Exception:
                break
        img_filter = full_scan
        articles = page.evaluate(
            """(full) => [...document.querySelectorAll('div[role="article"]')].map(a => ({
              text: (a.innerText||'').replace(/[^\\S\\n]+/g,' ').replace(/\\n+/g,'\\n').trim(),
              imgs: [...new Set([...a.querySelectorAll('img')].map(x=>x.currentSrc||x.src).filter(u => {
                if (!u || !u.includes('scontent') || u.includes('emoji')) return false;
                return full ? (u.includes('t51.82787') || u.includes('t39.30808-6')) : u.includes('t51.82787-15');
              }))]
            }))""",
            img_filter,
        )

        for art in articles:
            text = art.get("text") or ""
            imgs = list(art.get("imgs") or [])
            if not imgs or len(text) < 40:
                continue
            flat = _caption_flat(text)
            low = flat.lower()
            if not any(h in low for h in PRODUCT_HINTS):
                continue
            title = parse_product_name_from_caption(flat)
            if not title:
                continue
            price = parse_price_vnd(flat)
            pk = post_group_key(imgs[0])
            items.append(
                {
                    "source": source,
                    "title": title,
                    "price": price,
                    "images": imgs[:12],
                    "text": text[:4000],
                    "post_key": pk,
                    "from_timeline": True,
                }
            )
            for u in imgs[:12]:
                cache_image(context, u)

    def photo_permalinks(context, page, page_id: str, source: str) -> None:
        if not full_scan:
            return
        page.goto(f"https://www.facebook.com/profile.php?id={page_id}&sk=photos", wait_until="domcontentloaded", timeout=90000)
        time.sleep(2)
        _scroll_until_stable(page, max_rounds=60, sleep_s=0.3)
        hrefs = page.evaluate(
            """() => [...new Set([...document.querySelectorAll('a[href]')]
              .map(a => a.href).filter(h => h && (h.includes('fbid=') || h.includes('/photo/'))))]"""
        )
        print(f"  [{source}] photo permalinks to scan: {len(hrefs)}")
        seen_posts: set[str] = set()
        for href in hrefs[:120]:
            try:
                page.goto(href, wait_until="domcontentloaded", timeout=45_000)
                time.sleep(1.2)
            except Exception:
                continue
            page.evaluate(
                """() => { for (const el of document.querySelectorAll('[role="button"], span, div')) {
                  const t=(el.innerText||'').trim();
                  if (t==='Xem thêm') { try { el.click(); } catch(_){} }
                }}"""
            )
            time.sleep(0.4)
            payload = page.evaluate(
                """() => {
                  const root = document.querySelector('[role="dialog"]')
                    || document.querySelector('[role="main"]') || document.body;
                  const text = (root.innerText||'').replace(/[^\\S\\n]+/g,' ').replace(/\\n+/g,'\\n').trim();
                  const imgs = [...new Set([...document.querySelectorAll('img')].map(x=>x.currentSrc||x.src)
                    .filter(u=>u&&u.includes('scontent')&&(u.includes('t51.82787')||u.includes('t39.30808-6'))))];
                  return {text, imgs};
                }"""
            )
            text = payload.get("text") or ""
            if _is_fb_login_wall(text) or len(text) < 30:
                continue
            flat = _caption_flat(text)
            low = flat.lower()
            if not any(h in low for h in PRODUCT_HINTS):
                continue
            title = parse_product_name_from_caption(flat)
            if not title:
                continue
            imgs = list(payload.get("imgs") or [])
            if not imgs:
                continue
            pk = post_group_key(imgs[0])
            if pk and pk in seen_posts:
                continue
            if pk:
                seen_posts.add(pk)
            items.append(
                {
                    "source": source,
                    "title": title,
                    "price": parse_price_vnd(flat),
                    "images": imgs[:12],
                    "text": text[:4000],
                    "post_key": pk,
                    "from_timeline": True,
                }
            )
            for u in imgs[:12]:
                cache_image(context, u)

    def photos(context, page, page_id: str, source: str) -> None:
        url = f"https://www.facebook.com/profile.php?id={page_id}&sk=photos"
        page.goto(url, wait_until="domcontentloaded", timeout=90000)
        time.sleep(3)
        scrolls = 80 if full_scan else 22
        if full_scan:
            _scroll_until_stable(page, max_rounds=scrolls, sleep_s=0.3)
        else:
            for _ in range(scrolls):
                page.mouse.wheel(0, 3200)
                time.sleep(0.45)
        rows = page.evaluate(
            """(full) => [...document.querySelectorAll('img[src*="scontent"]')]
            .map(i => ({src: (i.currentSrc||i.src), alt: (i.alt||'').toLowerCase()}))
            .filter(x => {
              if (!x.src || x.src.includes('emoji')) return false;
              return full ? (x.src.includes('t51.82787') || x.src.includes('t39.30808-6')) : x.src.includes('t51.82787-15');
            })""",
            full_scan,
        )

        by_group: dict[str, dict] = {}
        for row in rows:
            key = post_group_key(row["src"]) or row["src"][-40:]
            g = by_group.setdefault(
                key,
                {"source": source, "images": [], "alts": []},
            )
            if row["src"] not in g["images"]:
                g["images"].append(row["src"])
            if row["alt"]:
                g["alts"].append(row["alt"])

        for gkey, g in by_group.items():
            # Photos grid has no reliable captions — only attach images for merge with timeline posts.
            items.append(
                {
                    "source": g["source"],
                    "title": "",
                    "price": 0,
                    "images": g["images"][:12],
                    "text": " ".join(g["alts"])[:200],
                    "post_key": gkey,
                    "from_timeline": False,
                }
            )
            for u in g["images"][:12]:
                cache_image(context, u)

    storage_state = _resolve_fb_storage_state()
    if full_scan and not storage_state:
        print(
            "FULL SCAN: no FB_STORAGE_STATE — Facebook will hide most old posts. "
            "Run deploy/fb_save_storage_state.py and set FB_STORAGE_STATE for complete history.",
            file=sys.stderr,
        )

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        ctx_kwargs: dict = {"viewport": {"width": 1400, "height": 2400}, "locale": "vi-VN"}
        if storage_state:
            ctx_kwargs["storage_state"] = storage_state
            print(f"Using Facebook session: {storage_state}")
        context = browser.new_context(**ctx_kwargs)
        page = context.new_page()
        page_map = (
            {k: v for k, v in PAGES.items() if k in sources}
            if sources
            else PAGES
        )
        for source, pid in page_map.items():
            timeline(context, page, pid, source)
            photos(context, page, pid, source)
            photo_permalinks(context, page, pid, source)
        browser.close()

    merged = merge_catalog_items(items)
    out = expand_bag_variants(merged)
    image_bytes = {k: v for k, v in downloaded}
    return out, image_bytes


def is_bag_post(title: str, text: str) -> bool:
    low = f"{title} {text}".lower()
    return any(k in low for k in ("tour bag", "túi", " tennis bag", "túi đựng", "túi vợt")) or (
        "bag" in low and "racket" not in low.replace("tour bag", "")
    )


def classify_category(title: str, text: str) -> str:
    low = f"{title} {text}".lower()
    if is_bag_post(title, text):
        return BAGS_CATEGORY_SLUG
    if "used" in low or "cũ" in low or "pre-owned" in low:
        return "used-rackets"
    if "custom" in low:
        return "custom-rackets"
    return "rackets"


def _find_product(token: str, slug: str) -> dict | None:
    for p in _request("GET", "/api/admin/products", token):
        if p["slug"] == slug:
            return p
    return None


def _find_product_by_fb_post_key(token: str, post_key: str | None, image_urls: list[str]) -> dict | None:
    needles: list[str] = []
    if post_key:
        needles.append(post_key)
    for url in image_urls[:3]:
        gk = post_group_key(url)
        if gk and gk not in needles:
            needles.append(gk)
    if not needles:
        return None
    for p in _request("GET", "/api/admin/products", token):
        blob = json.dumps(p, ensure_ascii=False)
        if any(n in blob for n in needles):
            return p
    return None


def _category_id(token: str, slug: str) -> int:
    for c in _request("GET", "/api/admin/categories", token):
        if c["slug"] == slug:
            return int(c["id"])
    raise RuntimeError(f"Missing category {slug}")


def _ensure_bags_category(token: str) -> int:
    try:
        return _category_id(token, BAGS_CATEGORY_SLUG)
    except RuntimeError:
        pass
    parent_id = _category_id(token, ACCESSORIES_CATEGORY_SLUG)
    created = _request(
        "POST",
        "/api/admin/categories",
        token,
        {
            "slug": BAGS_CATEGORY_SLUG,
            "name": "TENNIS BAGS",
            "name_vi": "Túi vợt tennis",
            "tagline": "Racket bags & tour bags",
            "tagline_vi": "Túi đựng vợt và phụ kiện",
            "parent_id": parent_id,
            "nav_order": 30,
        },
    )
    print(f"Created category {BAGS_CATEGORY_SLUG} id={created['id']}")
    return int(created["id"])


def import_products(
    dry_run: bool,
    sources: tuple[str, ...] | None = None,
    *,
    bags_only: bool = False,
    full_scan: bool = False,
) -> int:
    catalog, image_bytes = scrape_fb_products(sources, full_scan=full_scan)
    if bags_only:
        catalog = filter_bags_only(catalog)
    print(f"Scraped {len(catalog)} fanpage product candidates ({len(image_bytes)} images cached).")
    if dry_run:
        print(json.dumps(catalog, ensure_ascii=False, indent=2))
        return 0

    token = _login()
    cat_cache: dict[str, int] = {}
    cat_cache[BAGS_CATEGORY_SLUG] = _ensure_bags_category(token)

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        used_slug: set[str] = set()
        split_merged_slugs: set[str] = set()
        for spec in catalog:
            title_slug = slugify(spec["title"])
            base_slug = SLUG_ALIASES.get(title_slug, title_slug)
            slug = base_slug
            suffix = spec.get("split_slug_suffix")
            if suffix:
                root = slugify(trim_caption_headline(spec["title"].split("—")[0].split("–")[0]))
                base_slug = SLUG_ALIASES.get(root, root)
                slug = f"{base_slug}-{suffix}"
                split_merged_slugs.add(SLUG_ALIASES.get(root, "head-tour-bag-l-pick-your-color"))
            if base_slug in SLUG_ALIASES.values() and not suffix:
                slug = base_slug
            pk = spec.get("post_key")
            if pk and slug == base_slug and base_slug not in SLUG_ALIASES.values():
                slug = f"{base_slug}-{pk[-6:]}"
            n = 2
            while slug in used_slug:
                slug = f"{base_slug}-{n}"
                n += 1
            used_slug.add(slug)
            text_ctx = spec.get("text", "")
            cat_slug = classify_category(spec["title"], text_ctx)
            if cat_slug not in cat_cache:
                cat_cache[cat_slug] = _category_id(token, cat_slug)

            copy = formal_product_copy(
                spec["title"],
                text_ctx,
                price=int(spec.get("price") or 0),
                variant_color=spec.get("variant_color"),
            )
            display_name = spec["title"].rstrip("!").strip()
            if is_bag_post(spec["title"], text_ctx):
                display_name = display_name.replace("–", "—")

            print(f"\n→ {display_name[:70]}  slug={slug}  cat={cat_slug}  price={spec['price'] or 'Liên hệ'}")
            gallery: list[dict] = []
            for i, url in enumerate(spec["images"]):
                local = tmp_path / f"{slug}-{i}.jpg"
                key = url.split("?")[0]
                blob = image_bytes.get(key)
                if not blob:
                    print(f"  skip image {i}: not in cache")
                    continue
                local.write_bytes(blob)
                media = _multipart_upload(token, local)
                gallery.append(
                    {
                        "media_id": media["id"],
                        "url": media["url"],
                        "alt": slug,
                        "position": i,
                        "enabled": True,
                    }
                )
                print(f"  uploaded image {i+1}/{len(spec['images'])}")

            if not gallery:
                print("  no images — skip")
                continue

            existing = _find_product(token, slug) or _find_product_by_fb_post_key(
                token, spec.get("post_key"), spec.get("images") or []
            )
            if existing and existing["slug"] != slug:
                print(f"  match existing slug={existing['slug']} (update name from caption)")
                slug = existing["slug"]
                payload_slug = existing["slug"]
            else:
                payload_slug = slug
            is_bag = cat_slug == BAGS_CATEGORY_SLUG
            payload = {
                "slug": payload_slug,
                "name": display_name.upper() if len(display_name) < 80 else display_name,
                "name_vi": display_name,
                "subtitle": copy.get("subtitle") or ("TENNIS BAG" if is_bag else "PRE-OWNED"),
                "subtitle_vi": copy.get("subtitle_vi") or ("TÚI TENNIS" if is_bag else "ĐÃ QUA SỬ DỤNG"),
                "description": copy.get("description"),
                "description_vi": copy.get("description_vi"),
                "price": float(spec["price"] or 0),
                "brand": copy.get("brand") or ("head" if "head" in spec["title"].lower() else "other"),
                "badge": copy.get("badge") or ("NEW" if cat_slug == "rackets" else None),
                "category_id": cat_cache[cat_slug],
                "category_ids": [cat_cache[cat_slug]],
                "collection_id": None,
                "images": gallery,
                "gallery_layout": "slideshow",
                "is_active": True,
                "colors": copy.get("colors") or [{"name": "AS SHOWN", "hex": "#333333"}],
                "sizes": copy.get("sizes") or [{"name": "AS LISTED", "available": True}],
                "is_featured": False,
                "tech_specs": [],
                "features": copy.get("features") or [],
            }
            if spec.get("price"):
                payload["retail_price_exact"] = True

            if existing:
                merged = {**existing, **payload}
                product = _request("PUT", f"/api/admin/products/{existing['id']}", token, merged)
                print(f"  updated product id={product['id']}")
            else:
                product = _request("POST", "/api/admin/products", token, payload)
                print(f"  created product id={product['id']}")
            print(f"  https://baselineclub.vn/products/{slug}")

        for old_slug in split_merged_slugs:
            old = _find_product(token, old_slug)
            if old and old.get("is_active"):
                off = {**old, "is_active": False}
                _request("PUT", f"/api/admin/products/{old['id']}", token, off)
                print(f"\nDeactivated merged listing slug={old_slug} id={old['id']} (replaced by colorway SKUs)")

    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument(
        "--pages",
        default="club,studio",
        help="Fanpage keys to scrape (comma-separated): club, studio",
    )
    ap.add_argument(
        "--bags-only",
        action="store_true",
        help="Import only tennis bag posts (category tennis-bags)",
    )
    ap.add_argument(
        "--full-scan",
        action="store_true",
        help="Deep scroll timeline/photos and crawl photo permalinks (best with FB_STORAGE_STATE)",
    )
    args = ap.parse_args()
    sources = tuple(s.strip() for s in args.pages.split(",") if s.strip())
    bad = [s for s in sources if s not in PAGES]
    if bad:
        print(f"Unknown --pages keys: {bad}; valid: {', '.join(PAGES)}", file=sys.stderr)
        return 2
    try:
        return import_products(
            args.dry_run,
            sources=sources or None,
            bags_only=args.bags_only,
            full_scan=args.full_scan,
        )
    except urllib.error.HTTPError as e:
        print(e.read().decode(), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())