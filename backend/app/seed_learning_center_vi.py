"""Populate Baseline learning center (Vietnamese guides + product-linked reviews).

Inspired by Tennis Warehouse learning center *topics* only — all prose is original for Baseline Club.

    docker exec inspo-backend python -m app.seed_learning_center_vi
    docker exec inspo-backend python -m app.seed_learning_center_vi --dry-run
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone

from sqlalchemy import select

from .database import SessionLocal
from .models import BlogPost, Page, Product, Tenant
from .database import engine
from .models import Base
from .seed import _migrate_existing

CAT_GUIDES_RACQUETS = "guides-racquets"
CAT_GUIDES_STRINGS = "guides-strings"
CAT_TENNIS_101 = "tennis-101"
CAT_PRODUCT_REVIEW = "product-review"

GUIDES: list[dict] = [
    {
        "slug": "chon-vot-tennis-phu-hop",
        "learning_category": CAT_GUIDES_RACQUETS,
        "learning_category_vi": "Hướng dẫn — Vợt",
        "title": "How to Choose a Tennis Racquet",
        "title_vi": "Cách chọn vợt tennis phù hợp",
        "excerpt_vi": "Hiểu mặt vợt, độ cứng, swingweight và lối chơi trước khi mua — góc nhìn từ đội Baseline.",
        "blocks": [
            {"type": "heading", "data": {"text": "Bắt đầu từ lối chơi của bạn", "text_vi": "Bắt đầu từ lối chơi của bạn"}},
            {
                "type": "text",
                "data": {
                    "body_vi": (
                        "Người thích kiểm soát thường chọn khung 98–100 in², pattern 16×19 hoặc 18×20, "
                        "swingweight vừa phải. Người cần công suất và xoáy có thể chấp nhận khung nhẹ hơn, "
                        "đầu lớn hơn và pattern 16×19 mở. Baseline khuyên bạn thử vài khung trong danh mục "
                        "có sẵn thay vì mua theo thương hiệu."
                    ),
                },
            },
            {
                "type": "list",
                "data": {
                    "items_vi": [
                        "Mặt vợt lớn (100 in²+): dễ đánh, thân thiện khi mới chơi.",
                        "Mặt vợt nhỏ (95–98 in²): kiểm soát tốt hơn, đòi hỏi trình độ.",
                        "Độ cứng RA cao: năng lượng trả về tốt nhưng có thể gắt cổ tay.",
                        "Swingweight cao: ổn định nhưng mỏi tay nếu chưa quen.",
                    ],
                },
            },
        ],
    },
    {
        "slug": "do-cum-vot-tennis",
        "learning_category": CAT_GUIDES_RACQUETS,
        "learning_category_vi": "Hướng dẫn — Vợt",
        "title": "Grip Size Guide",
        "title_vi": "Cách đo cỡ cán vợt (grip)",
        "excerpt_vi": "Grip quá lớn hoặc quá nhỏ gây mỏi cổ tay — đo nhanh bằng ngón tay trỏ.",
        "blocks": [
            {
                "type": "text",
                "data": {
                    "body_vi": (
                        "Cầm vợt eastern forehand: khoảng trống giữa đầu ngón tay trỏ và lòng bàn tay "
                        "nên vừa đủ để nhét thêm một ngón. Nếu còn nhiều chỗ trống, hãy bọc thêm overgrip "
                        "hoặc chọn cỡ grip nhỏ hơn. Các size L0–L4 (4–4 5/8) phổ biến tại Việt Nam."
                    ),
                },
            },
        ],
    },
    {
        "slug": "tension-day-vot-co-ban",
        "learning_category": CAT_GUIDES_STRINGS,
        "learning_category_vi": "Hướng dẫn — Dây",
        "title": "String Tension Basics",
        "title_vi": "Tension dây vợt: nên căng bao nhiêu?",
        "excerpt_vi": "Tension thấp = trampoline (công suất, thoải mái); cao = kiểm soát — nhưng mỗi vợt có khoảng riêng.",
        "blocks": [
            {
                "type": "text",
                "data": {
                    "body_vi": (
                        "Khung tổ ong thường căng 23–27 kg (50–60 lb). Người mới có thể bắt đầu giữa khoảng "
                        "khuyến nghị trên khung. Giảm 1–2 kg nếu cần thoải mái cổ tay; tăng nếu đánh bóng "
                        "hay lệch khung và muốn kiểm soát hơn."
                    ),
                },
            },
        ],
    },
    {
        "slug": "chon-day-poly-hybrid",
        "learning_category": CAT_GUIDES_STRINGS,
        "learning_category_vi": "Hướng dẫn — Dây",
        "title": "Choosing Strings for Power, Control, Spin",
        "title_vi": "Chọn dây poly, multifilament và hybrid",
        "excerpt_vi": "Poly cho độ bền và xoáy; multifilament cho cảm giác tay; hybrid cân bằng cả hai.",
        "blocks": [
            {
                "type": "list",
                "data": {
                    "items_vi": [
                        "Polyester: bền, xoáy tốt, hơi cứng — phổ biến ở người đánh nhiều.",
                        "Multifilament / nylon: êm, dễ chịu, mau đứt hơn nếu đánh mạnh.",
                        "Hybrid (mặt dây poly + dọc multifilament): cân bằng cảm giác và độ bền.",
                        "Baseline có sẵn một số mẫu dây trong mục Phụ kiện / dây — xem đánh giá từng sản phẩm.",
                    ],
                },
            },
        ],
    },
    {
        "slug": "tennis-101-nhap-mon",
        "learning_category": CAT_TENNIS_101,
        "learning_category_vi": "Tennis 101",
        "title": "Tennis 101 for Beginners",
        "title_vi": "Tennis 101 — Bắt đầu chơi tennis",
        "excerpt_vi": "Luật cơ bản, đếm điểm và trang bị tối thiểu cho người mới tại Việt Nam.",
        "blocks": [
            {
                "type": "text",
                "data": {
                    "body_vi": (
                        "Một trận đơn thường chơi best-of-3 set. Điểm: 0–15–30–40–game. "
                        "Bạn cần vợt phù hợp, giày tennis (đế không trơn sân cứng), bóng mới hoặc "
                        "extra duty cho sân cứng, và nước. Baseline Learning Center có thêm bài "
                        "chọn vợt/dây và đánh giá sản phẩm đang bán."
                    ),
                },
            },
        ],
    },
    {
        "slug": "thuat-ngu-vot-tennis",
        "learning_category": CAT_TENNIS_101,
        "learning_category_vi": "Tennis 101",
        "title": "Racquet & String Glossary",
        "title_vi": "Từ điển thuật ngữ vợt & dây",
        "excerpt_vi": "Head size, RA, swingweight, pattern — giải thích ngắn gọn bằng tiếng Việt.",
        "blocks": [
            {
                "type": "list",
                "data": {
                    "items_vi": [
                        "Head size / mặt vợt: diện tích mặt, đơn vị in².",
                        "RA / Flex: độ cứng khung; số cao = cứng hơn.",
                        "Swingweight: cảm giác nặng đầu khi vung vợt.",
                        "String pattern: 16×19 (xoáy, lực) vs 18×20 (kiểm soát).",
                        "Unstrung / chưa căng dây: trọng lượng khung không gồm dây.",
                    ],
                },
            },
        ],
    },
]


def _block(typ: str, data: dict) -> dict:
    return {"type": typ, "data": data}


def _review_blocks(product: Product) -> list[dict]:
    name_vi = product.name_vi or product.name or product.slug
    specs = product.tech_specs or []
    spec_lines = []
    for row in specs[:12]:
        if isinstance(row, dict):
            lv = (row.get("label_vi") or row.get("label") or "").strip()
            vv = (row.get("value_vi") or row.get("value") or "").strip()
            if lv and vv:
                spec_lines.append(f"{lv}: {vv}")
    fp = product.finder_profile or {}
    vectors = (fp.get("vectors") or {}) if isinstance(fp, dict) else {}
    vector_lines = []
    if vectors:
        labels_vi = {
            "power": "Công suất",
            "control": "Kiểm soát",
            "spin": "Xoáy",
            "comfort": "Thoải mái",
            "maneuverability": "Điều hướng",
        }
        for key, val in vectors.items():
            if isinstance(val, (int, float)):
                vector_lines.append(f"{labels_vi.get(key, key)}: {int(val)}/100")

    intro = (
        f"Bài đánh giá ngắn cho {name_vi} — sản phẩm đang có tại Baseline Club. "
        "Thông số dưới đây lấy từ catalog Baseline; hãy đến showroom hoặc đặt hàng online để cảm nhận thực tế."
    )

    blocks = [
        _block("text", {"body_vi": intro}),
    ]
    if spec_lines:
        blocks.append(_block("heading", {"text_vi": "Thông số nổi bật"}))
        blocks.append(_block("list", {"items_vi": spec_lines}))
    if vector_lines:
        blocks.append(_block("heading", {"text_vi": "Điểm theo phong cách (ước lượng)"}))
        blocks.append(_block("list", {"items_vi": vector_lines}))
    desc = (product.description_vi or product.description or "").strip()
    if desc:
        blocks.append(_block("heading", {"text_vi": "Ghi chú từ Baseline"}))
        blocks.append(_block("text", {"body_vi": desc[:1200]}))
    blocks.append(
        _block(
            "cta",
            {"label": "Xem sản phẩm", "label_vi": "Xem sản phẩm", "url": f"/products/{product.slug}"},
        )
    )
    return blocks


RACKET_CATEGORY_SLUGS = frozenset({"rackets", "custom-rackets", "vot-tennis", "tennis-racquets"})


def _is_baseline_racket(product: Product) -> bool:
    if not product.is_active:
        return False
    slugs = {getattr(c, "slug", None) for c in (product.categories or [])}
    if product.category:
        slugs.add(product.category.slug)
    if slugs & RACKET_CATEGORY_SLUGS:
        return True
    name = (product.name_vi or product.name or "").lower()
    return name.startswith("vợt") or "vot tennis" in name or " tennis " in f" {name} "


def _is_baseline_string(product: Product) -> bool:
    if not product.is_active:
        return False
    slug = product.slug or ""
    name = (product.name_vi or product.name or "").lower()
    if "day" in name or "dây" in name or slug.startswith("gs-day-"):
        return True
    return False


def upsert_post(db, tenant_id: int, payload: dict, dry_run: bool) -> str:
    slug = payload["slug"]
    existing = db.scalar(
        select(BlogPost).where(BlogPost.tenant_id == tenant_id, BlogPost.slug == slug)
    )
    if dry_run:
        return "would-update" if existing else "would-create"
    if existing:
        for k, v in payload.items():
            if k != "slug":
                setattr(existing, k, v)
        db.add(existing)
        return "updated"
    post = BlogPost(tenant_id=tenant_id, **payload)
    db.add(post)
    return "created"


def run(dry_run: bool = False) -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        tenant = db.scalar(select(Tenant).where(Tenant.slug == "baseline"))
        if not tenant:
            raise SystemExit("Tenant baseline not found")
        _migrate_existing(db, tenant.id)
        db.commit()

        page = db.scalar(select(Page).where(Page.tenant_id == tenant.id, Page.slug == "blogs"))
        if page and not dry_run:
            page.title_vi = "TRUNG TÂM HỌC TẬP"
            page.subtitle_vi = (
                "Hướng dẫn chọn vợt, dây và đánh giá sản phẩm Baseline — nội dung tiếng Việt, "
                "cập nhật theo catalog của chúng tôi."
            )
            page.nav_label_vi = "HỌC TẬP"
            db.add(page)

        stats = {"guides": 0, "reviews": 0}
        now = datetime.now(timezone.utc).replace(tzinfo=None)

        for g in GUIDES:
            content = g["blocks"]
            payload = {
                "slug": g["slug"],
                "title": g["title"],
                "title_vi": g["title_vi"],
                "excerpt": g.get("excerpt_vi", "")[:500],
                "excerpt_vi": g["excerpt_vi"],
                "content": content,
                "learning_category": g["learning_category"],
                "learning_category_vi": g["learning_category_vi"],
                "product_slugs": [],
                "is_active": True,
                "published_at": now,
            }
            upsert_post(db, tenant.id, payload, dry_run)
            stats["guides"] += 1

        from sqlalchemy.orm import selectinload

        products = (
            db.execute(
                select(Product)
                .where(Product.tenant_id == tenant.id, Product.is_active.is_(True))
                .options(
                    selectinload(Product.category),
                    selectinload(Product.categories),
                    selectinload(Product.images),
                )
            )
            .scalars()
            .all()
        )

        review_targets = [p for p in products if _is_baseline_racket(p) or _is_baseline_string(p)]
        for product in review_targets:
            slug = f"danh-gia-{product.slug}"[:200]
            name_vi = product.name_vi or product.name
            cat = CAT_PRODUCT_REVIEW
            cat_vi = "Đánh giá sản phẩm"
            if _is_baseline_string(product):
                cat = CAT_GUIDES_STRINGS
                cat_vi = "Đánh giá — Dây"
            payload = {
                "slug": slug,
                "title": f"Review: {product.name}",
                "title_vi": f"Đánh giá {name_vi}",
                "excerpt_vi": f"Tóm tắt thông số và gợi ý sử dụng cho {name_vi} tại Baseline Club.",
                "excerpt": f"Baseline review for {product.slug}",
                "content": _review_blocks(product),
                "learning_category": cat,
                "learning_category_vi": cat_vi,
                "product_slugs": [product.slug],
                "cover_image_id": (
                    product.images[0].media_id
                    if product.images and product.images[0].media_id
                    else None
                ),
                "is_active": True,
                "published_at": now,
            }
            upsert_post(db, tenant.id, payload, dry_run)
            stats["reviews"] += 1

        if not dry_run:
            db.commit()
        print(f"Learning center seed: {stats['guides']} guides, {stats['reviews']} product reviews (dry_run={dry_run})")
    finally:
        db.close()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    run(dry_run=args.dry_run)