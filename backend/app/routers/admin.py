import csv
import io

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ..database import get_db
from ..models import (
    BlogPost,
    Category,
    Collection,
    EditorialItem,
    HomeContent,
    Media,
    Page,
    PageBlock,
    Product,
    ProductImage,
    ShopQuiz,
    Order,
    SiteSettings,
    Tenant,
)
from ..product_complements import normalize_complement_links
from ..product_serialization import serialize_product_out
from ..product_sizes import normalize_product_sizes
from ..schemas import (
    BlogPostIn,
    BlogPostOut,
    CategoryIn,
    CategoryOut,
    CollectionIn,
    CollectionOut,
    EditorialItemIn,
    EditorialItemOut,
    HomeContentIn,
    HomeContentOut,
    MediaOut,
    PageIn,
    PageOut,
    ProductIn,
    ProductOut,
    ShopQuizIn,
    ShopQuizOut,
    SiteSettingsIn,
    SiteSettingsOut,
    OrderAdminOut,
    OrderStatusPatchIn,
)
from ..security import AdminDep

router = APIRouter(prefix="/api/admin", tags=["admin"])


def _apply_collection(collection: Collection, payload: CollectionIn):
    for field, value in payload.model_dump().items():
        setattr(collection, field, value)


def _resolve_category_ids(payload: ProductIn) -> list[int]:
    ids = [int(x) for x in (payload.category_ids or []) if x]
    if not ids and payload.category_id:
        ids = [int(payload.category_id)]
    # preserve order, dedupe
    seen: set[int] = set()
    out: list[int] = []
    for cid in ids:
        if cid not in seen:
            seen.add(cid)
            out.append(cid)
    return out


def _sync_product_categories(
    db: Session, product: Product, category_ids: list[int], tenant_id: int
) -> None:
    if not category_ids:
        product.categories = []
        return
    cats = (
        db.execute(
            select(Category).where(
                Category.id.in_(category_ids),
                Category.tenant_id == tenant_id,
            )
        )
        .scalars()
        .all()
    )
    order = {cid: i for i, cid in enumerate(category_ids)}
    product.categories = sorted(cats, key=lambda c: order.get(c.id, 999))


def _apply_product(db: Session, product: Product | None, payload: ProductIn, tenant_id: int):
    from ..pricing import apply_retail_price_on_save

    category_ids = _resolve_category_ids(payload)
    data = payload.model_dump(exclude={"images", "category_ids"})
    if data.get("price") is not None:
        slug = data.get("slug") or (product.slug if product else None)
        pid = product.id if product else None
        data["price"] = apply_retail_price_on_save(
            data["price"],
            product_id=pid,
            slug=slug,
            retail_price_exact=bool(data.get("retail_price_exact")),
        )
    data["complements"] = normalize_complement_links(data.get("complements"))
    data["sizes"] = normalize_product_sizes(data.get("sizes"))
    data["category_id"] = category_ids[0] if category_ids else None
    if product is None:
        product = Product(**data, tenant_id=tenant_id)
        db.add(product)
        db.flush()
    else:
        for field, value in data.items():
            setattr(product, field, value)
    _sync_product_categories(db, product, category_ids, tenant_id)
    for img in payload.images:
        url = img.url
        if img.media_id:
            media = db.get(Media, img.media_id)
            if media:
                url = media.url
        db.add(
            ProductImage(
                product_id=product.id,
                media_id=img.media_id,
                url=url,
                alt=img.alt,
                color_name=(img.color_name or "").strip() or None,
                position=img.position,
                enabled=img.enabled,
            )
        )
    return product


# ---------------- Media ----------------
@router.get("/media", response_model=list[MediaOut])
def list_media(db: Session = Depends(get_db), tenant: Tenant = AdminDep):
    return (
        db.execute(
            select(Media)
            .where(Media.tenant_id == tenant.id)
            .order_by(Media.created_at.desc())
        )
        .scalars()
        .all()
    )


@router.delete("/media/{media_id}")
def delete_media(media_id: int, db: Session = Depends(get_db), tenant: Tenant = AdminDep):
    media = db.get(Media, media_id)
    if media is None or media.tenant_id != tenant.id:
        raise HTTPException(status_code=404, detail="Media not found")
    referenced = (
        db.scalar(select(ProductImage.id).where(ProductImage.media_id == media_id))
        or db.scalar(select(Collection.id).where(Collection.hero_image_id == media_id))
        or db.scalar(select(EditorialItem.id).where(EditorialItem.media_id == media_id))
        or db.scalar(
            select(HomeContent.id).where(
                (HomeContent.hero_image_id == media_id) | (HomeContent.master_media_id == media_id)
            )
        )
        or db.scalar(select(Page.id).where(Page.hero_image_id == media_id))
        or db.scalar(select(BlogPost.id).where(BlogPost.cover_image_id == media_id))
        or db.scalar(
            select(SiteSettings.id).where(
                (SiteSettings.logo_media_id == media_id) | (SiteSettings.favicon_media_id == media_id)
            )
        )
    )
    if referenced:
        raise HTTPException(
            status_code=409,
            detail="Media is still in use by products or pages and cannot be deleted.",
        )
    try:
        from ..minio_client import get_client

        get_client().remove_object(settings.MINIO_BUCKET, media.object_key)
    except Exception:
        pass
    db.delete(media)
    db.commit()
    return {"ok": True}


# ---------------- Categories ----------------
@router.get("/categories", response_model=list[CategoryOut])
def list_categories(db: Session = Depends(get_db), tenant: Tenant = AdminDep):
    return (
        db.execute(
            select(Category).where(Category.tenant_id == tenant.id).order_by(
                Category.parent_id.nullsfirst(), Category.nav_order, Category.name
            )
        )
        .scalars()
        .all()
    )


@router.post("/categories", response_model=CategoryOut)
def create_category(payload: CategoryIn, db: Session = Depends(get_db), tenant: Tenant = AdminDep):
    category = Category(**payload.model_dump(), tenant_id=tenant.id)
    db.add(category)
    db.commit()
    db.refresh(category)
    return category


@router.put("/categories/{category_id}", response_model=CategoryOut)
def update_category(
    category_id: int, payload: CategoryIn, db: Session = Depends(get_db), tenant: Tenant = AdminDep
):
    category = db.scalar(
        select(Category).where(Category.id == category_id, Category.tenant_id == tenant.id)
    )
    if category is None:
        raise HTTPException(status_code=404, detail="Category not found")
    for field, value in payload.model_dump().items():
        setattr(category, field, value)
    db.commit()
    db.refresh(category)
    return category


@router.delete("/categories/{category_id}")
def delete_category(category_id: int, db: Session = Depends(get_db), tenant: Tenant = AdminDep):
    category = db.scalar(
        select(Category).where(Category.id == category_id, Category.tenant_id == tenant.id)
    )
    if category is None:
        raise HTTPException(status_code=404, detail="Category not found")
    db.delete(category)
    db.commit()
    return {"ok": True}


# ---------------- Collections ----------------
@router.get("/collections", response_model=list[CollectionOut])
def list_collections(db: Session = Depends(get_db), tenant: Tenant = AdminDep):
    return [
        CollectionOut.model_validate(
            {**{k: v for k, v in c.__dict__.items() if not k.startswith("_")}, "products": []}
        )
        for c in db.execute(
            select(Collection)
            .where(Collection.tenant_id == tenant.id)
            .order_by(Collection.display_order)
        )
        .scalars()
        .all()
    ]


@router.post("/collections", response_model=CollectionOut)
def create_collection(
    payload: CollectionIn, db: Session = Depends(get_db), tenant: Tenant = AdminDep
):
    collection = Collection(**payload.model_dump(), tenant_id=tenant.id)
    db.add(collection)
    db.commit()
    db.refresh(collection)
    return CollectionOut.model_validate(
        {**{k: v for k, v in collection.__dict__.items() if not k.startswith("_")}, "products": []}
    )


@router.put("/collections/{collection_id}", response_model=CollectionOut)
def update_collection(
    collection_id: int, payload: CollectionIn, db: Session = Depends(get_db), tenant: Tenant = AdminDep
):
    collection = db.scalar(
        select(Collection).where(Collection.id == collection_id, Collection.tenant_id == tenant.id)
    )
    if collection is None:
        raise HTTPException(status_code=404, detail="Collection not found")
    _apply_collection(collection, payload)
    db.commit()
    db.refresh(collection)
    return CollectionOut.model_validate(
        {**{k: v for k, v in collection.__dict__.items() if not k.startswith("_")}, "products": []}
    )


@router.delete("/collections/{collection_id}")
def delete_collection(collection_id: int, db: Session = Depends(get_db), tenant: Tenant = AdminDep):
    collection = db.scalar(
        select(Collection).where(Collection.id == collection_id, Collection.tenant_id == tenant.id)
    )
    if collection is None:
        raise HTTPException(status_code=404, detail="Collection not found")
    db.delete(collection)
    db.commit()
    return {"ok": True}


# ---------------- Products ----------------
@router.get("/products", response_model=list[ProductOut])
def list_products(db: Session = Depends(get_db), tenant: Tenant = AdminDep):
    return [
        serialize_product_out(p)
        for p in db.execute(
            select(Product)
            .options(selectinload(Product.images), selectinload(Product.categories))
            .where(Product.tenant_id == tenant.id)
            .order_by(Product.created_at.desc())
        )
        .scalars()
        .all()
    ]


@router.get("/products/{product_id}", response_model=ProductOut)
def get_product(product_id: int, db: Session = Depends(get_db), tenant: Tenant = AdminDep):
    product = (
        db.execute(
            select(Product)
            .options(selectinload(Product.images), selectinload(Product.categories))
            .where(Product.id == product_id, Product.tenant_id == tenant.id)
        )
        .scalars()
        .one_or_none()
    )
    if product is None:
        raise HTTPException(status_code=404, detail="Product not found")
    return serialize_product_out(product)


@router.post("/products", response_model=ProductOut)
def create_product(payload: ProductIn, db: Session = Depends(get_db), tenant: Tenant = AdminDep):
    product = _apply_product(db, None, payload, tenant.id)
    db.commit()
    db.refresh(product)
    return serialize_product_out(product)


@router.put("/products/{product_id}", response_model=ProductOut)
def update_product(
    product_id: int, payload: ProductIn, db: Session = Depends(get_db), tenant: Tenant = AdminDep
):
    product = db.scalar(
        select(Product).where(Product.id == product_id, Product.tenant_id == tenant.id)
    )
    if product is None:
        raise HTTPException(status_code=404, detail="Product not found")
    for img in list(product.images):
        db.delete(img)
    _apply_product(db, product, payload, tenant.id)
    db.commit()
    db.refresh(product)
    return serialize_product_out(product)


@router.delete("/products/{product_id}")
def delete_product(product_id: int, db: Session = Depends(get_db), tenant: Tenant = AdminDep):
    product = db.scalar(
        select(Product).where(Product.id == product_id, Product.tenant_id == tenant.id)
    )
    if product is None:
        raise HTTPException(status_code=404, detail="Product not found")
    db.delete(product)
    db.commit()
    return {"ok": True}


# ---------------- Home Content ----------------
@router.get("/home", response_model=HomeContentOut)
def get_home(db: Session = Depends(get_db), tenant: Tenant = AdminDep):
    home = db.scalar(
        select(HomeContent)
        .options(
            selectinload(HomeContent.hero_media),
            selectinload(HomeContent.master_media),
            selectinload(HomeContent.brand_hero_media),
        )
        .where(HomeContent.tenant_id == tenant.id)
    )
    if home is None:
        home = HomeContent(tenant_id=tenant.id)
        db.add(home)
        db.commit()
        db.refresh(home)
    return home


@router.put("/home", response_model=HomeContentOut)
def update_home(payload: HomeContentIn, db: Session = Depends(get_db), tenant: Tenant = AdminDep):
    home = db.scalar(select(HomeContent).where(HomeContent.tenant_id == tenant.id))
    if home is None:
        home = HomeContent(tenant_id=tenant.id)
        db.add(home)
    from ..home_sections import normalize_home_sections

    data = payload.model_dump()
    if data.get("hero_image_ids") and not data.get("hero_carousel"):
        data["hero_carousel"] = True
    if "sections" in data:
        data["sections"] = normalize_home_sections(data.get("sections"))
    for field, value in data.items():
        setattr(home, field, value)
    db.commit()
    db.refresh(home)
    return home


# ---------------- Editorial / Brand ----------------
@router.get("/editorial", response_model=list[EditorialItemOut])
def list_editorial(db: Session = Depends(get_db), tenant: Tenant = AdminDep):
    return (
        db.execute(
            select(EditorialItem)
            .where(EditorialItem.tenant_id == tenant.id)
            .order_by(EditorialItem.position, EditorialItem.id)
        )
        .scalars()
        .all()
    )


@router.post("/editorial", response_model=EditorialItemOut)
def create_editorial(payload: EditorialItemIn, db: Session = Depends(get_db), tenant: Tenant = AdminDep):
    item = EditorialItem(**payload.model_dump(), tenant_id=tenant.id)
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


@router.put("/editorial/{item_id}", response_model=EditorialItemOut)
def update_editorial(
    item_id: int, payload: EditorialItemIn, db: Session = Depends(get_db), tenant: Tenant = AdminDep
):
    item = db.scalar(
        select(EditorialItem).where(EditorialItem.id == item_id, EditorialItem.tenant_id == tenant.id)
    )
    if item is None:
        raise HTTPException(status_code=404, detail="Editorial item not found")
    for field, value in payload.model_dump().items():
        setattr(item, field, value)
    db.commit()
    db.refresh(item)
    return item


@router.delete("/editorial/{item_id}")
def delete_editorial(item_id: int, db: Session = Depends(get_db), tenant: Tenant = AdminDep):
    item = db.scalar(
        select(EditorialItem).where(EditorialItem.id == item_id, EditorialItem.tenant_id == tenant.id)
    )
    if item is None:
        raise HTTPException(status_code=404, detail="Editorial item not found")
    db.delete(item)
    db.commit()
    return {"ok": True}


# ---------------- Pages ----------------
def _apply_page(db: Session, page: Page | None, payload: PageIn, tenant_id: int):
    data = payload.model_dump(exclude={"blocks"})
    if page is None:
        page = Page(**data, tenant_id=tenant_id)
        db.add(page)
        db.flush()
    else:
        for field, value in data.items():
            setattr(page, field, value)
    for block in payload.blocks:
        db.add(
            PageBlock(
                page_id=page.id,
                block_type=block.block_type,
                data=block.data,
                position=block.position,
            )
        )
    return page


@router.get("/pages", response_model=list[PageOut])
def list_pages(db: Session = Depends(get_db), tenant: Tenant = AdminDep):
    return (
        db.execute(
            select(Page)
            .options(selectinload(Page.hero_media), selectinload(Page.blocks))
            .where(Page.tenant_id == tenant.id)
            .order_by(Page.position, Page.id)
        )
        .scalars()
        .all()
    )


@router.post("/pages", response_model=PageOut)
def create_page(payload: PageIn, db: Session = Depends(get_db), tenant: Tenant = AdminDep):
    page = _apply_page(db, None, payload, tenant.id)
    db.commit()
    db.refresh(page)
    return PageOut.model_validate(page)


@router.put("/pages/{page_id}", response_model=PageOut)
def update_page(
    page_id: int, payload: PageIn, db: Session = Depends(get_db), tenant: Tenant = AdminDep
):
    page = db.scalar(
        select(Page).where(Page.id == page_id, Page.tenant_id == tenant.id)
    )
    if page is None:
        raise HTTPException(status_code=404, detail="Page not found")
    for block in list(page.blocks):
        db.delete(block)
    _apply_page(db, page, payload, tenant.id)
    db.commit()
    db.refresh(page)
    return PageOut.model_validate(page)


@router.delete("/pages/{page_id}")
def delete_page(page_id: int, db: Session = Depends(get_db), tenant: Tenant = AdminDep):
    page = db.scalar(
        select(Page).where(Page.id == page_id, Page.tenant_id == tenant.id)
    )
    if page is None:
        raise HTTPException(status_code=404, detail="Page not found")
    db.delete(page)
    db.commit()
    return {"ok": True}


# ---------------- Blog Posts ----------------
@router.get("/blog-posts", response_model=list[BlogPostOut])
def list_blog_posts(db: Session = Depends(get_db), tenant: Tenant = AdminDep):
    return (
        db.execute(
            select(BlogPost)
            .options(selectinload(BlogPost.cover_media))
            .where(BlogPost.tenant_id == tenant.id)
            .order_by(BlogPost.published_at.desc().nulls_last(), BlogPost.created_at.desc())
        )
        .scalars()
        .all()
    )


@router.post("/blog-posts", response_model=BlogPostOut)
def create_blog_post(payload: BlogPostIn, db: Session = Depends(get_db), tenant: Tenant = AdminDep):
    post = BlogPost(**payload.model_dump(), tenant_id=tenant.id)
    db.add(post)
    db.commit()
    db.refresh(post)
    return BlogPostOut.model_validate(post)


@router.put("/blog-posts/{post_id}", response_model=BlogPostOut)
def update_blog_post(
    post_id: int, payload: BlogPostIn, db: Session = Depends(get_db), tenant: Tenant = AdminDep
):
    post = db.scalar(
        select(BlogPost).where(BlogPost.id == post_id, BlogPost.tenant_id == tenant.id)
    )
    if post is None:
        raise HTTPException(status_code=404, detail="Blog post not found")
    for field, value in payload.model_dump().items():
        setattr(post, field, value)
    db.commit()
    db.refresh(post)
    return BlogPostOut.model_validate(post)


@router.delete("/blog-posts/{post_id}")
def delete_blog_post(post_id: int, db: Session = Depends(get_db), tenant: Tenant = AdminDep):
    post = db.scalar(
        select(BlogPost).where(BlogPost.id == post_id, BlogPost.tenant_id == tenant.id)
    )
    if post is None:
        raise HTTPException(status_code=404, detail="Blog post not found")
    db.delete(post)
    db.commit()
    return {"ok": True}


# ---------------- Site Settings / Branding ----------------
def _get_or_create_site(db: Session, tenant_id: int) -> SiteSettings:
    from ..currency import normalize_base_currency
    from sqlalchemy.orm import selectinload

    site = db.scalar(
        select(SiteSettings)
        .options(
            selectinload(SiteSettings.logo_media),
            selectinload(SiteSettings.favicon_media),
            selectinload(SiteSettings.home_popup_media),
        )
        .where(SiteSettings.tenant_id == tenant_id)
    )
    if site is None:
        site = SiteSettings(tenant_id=tenant_id)
        db.add(site)
        db.commit()
        db.refresh(site)
    normalized = normalize_base_currency(site.currency_code)
    if (site.currency_code or "").upper() != normalized:
        site.currency_code = normalized
        db.commit()
        db.refresh(site)
    return site


@router.get("/site", response_model=SiteSettingsOut)
def get_site_settings(db: Session = Depends(get_db), tenant: Tenant = AdminDep):
    from ..footer_contact import normalize_footer_contact
    from ..footer_links import normalize_footer_link_configs

    site = _get_or_create_site(db, tenant.id)
    site.footer_links = normalize_footer_link_configs(site.footer_links)
    site.footer_contact = normalize_footer_contact(site.footer_contact)
    return SiteSettingsOut.model_validate(site)


@router.put("/site", response_model=SiteSettingsOut)
def update_site_settings(
    payload: SiteSettingsIn, db: Session = Depends(get_db), tenant: Tenant = AdminDep
):
    from ..currency import normalize_base_currency
    from ..footer_contact import normalize_footer_contact

    site = _get_or_create_site(db, tenant.id)
    data = payload.model_dump()
    data["currency_code"] = normalize_base_currency(data.get("currency_code"))
    rate = float(data.get("usd_to_vnd_rate") or 24500)
    data["usd_to_vnd_rate"] = rate if rate > 0 else 24500.0
    if "footer_links" in data and data["footer_links"] is not None:
        from ..footer_links import normalize_footer_link_configs

        data["footer_links"] = normalize_footer_link_configs(data["footer_links"])
    if "footer_contact" in data and data["footer_contact"] is not None:
        fc = data["footer_contact"]
        if hasattr(fc, "model_dump"):
            fc = fc.model_dump()
        data["footer_contact"] = normalize_footer_contact(fc)
    for field, value in data.items():
        setattr(site, field, value)
    db.commit()
    db.refresh(site)
    site.footer_contact = normalize_footer_contact(site.footer_contact)
    return SiteSettingsOut.model_validate(site)


# ---------------- Shop quizzes ----------------
@router.get("/quizzes", response_model=list[ShopQuizOut])
def list_quizzes(db: Session = Depends(get_db), tenant: Tenant = AdminDep):
    rows = (
        db.execute(
            select(ShopQuiz)
            .where(ShopQuiz.tenant_id == tenant.id)
            .order_by(ShopQuiz.slug)
        )
        .scalars()
        .all()
    )
    return [ShopQuizOut.model_validate(q) for q in rows]


@router.post("/quizzes", response_model=ShopQuizOut)
def create_quiz(payload: ShopQuizIn, db: Session = Depends(get_db), tenant: Tenant = AdminDep):
    exists = db.scalar(
        select(ShopQuiz.id).where(
            ShopQuiz.tenant_id == tenant.id,
            ShopQuiz.slug == payload.slug,
        )
    )
    if exists:
        raise HTTPException(status_code=400, detail="Quiz slug already exists")
    quiz = ShopQuiz(**payload.model_dump(), tenant_id=tenant.id)
    db.add(quiz)
    db.commit()
    db.refresh(quiz)
    return ShopQuizOut.model_validate(quiz)


@router.put("/quizzes/{quiz_id}", response_model=ShopQuizOut)
def update_quiz(
    quiz_id: int, payload: ShopQuizIn, db: Session = Depends(get_db), tenant: Tenant = AdminDep
):
    quiz = db.scalar(
        select(ShopQuiz).where(ShopQuiz.id == quiz_id, ShopQuiz.tenant_id == tenant.id)
    )
    if quiz is None:
        raise HTTPException(status_code=404, detail="Quiz not found")
    if payload.slug != quiz.slug:
        clash = db.scalar(
            select(ShopQuiz.id).where(
                ShopQuiz.tenant_id == tenant.id,
                ShopQuiz.slug == payload.slug,
                ShopQuiz.id != quiz_id,
            )
        )
        if clash:
            raise HTTPException(status_code=400, detail="Quiz slug already exists")
    for field, value in payload.model_dump().items():
        setattr(quiz, field, value)
    db.commit()
    db.refresh(quiz)
    return ShopQuizOut.model_validate(quiz)


@router.delete("/quizzes/{quiz_id}")
def delete_quiz(quiz_id: int, db: Session = Depends(get_db), tenant: Tenant = AdminDep):
    quiz = db.scalar(
        select(ShopQuiz).where(ShopQuiz.id == quiz_id, ShopQuiz.tenant_id == tenant.id)
    )
    if quiz is None:
        raise HTTPException(status_code=404, detail="Quiz not found")
    db.delete(quiz)
    db.commit()
    return {"ok": True}


ORDER_STATUSES = frozenset({"new", "confirmed", "shipped", "cancelled"})


@router.get("/orders", response_model=list[OrderAdminOut])
def list_orders(
    db: Session = Depends(get_db),
    tenant: Tenant = AdminDep,
    status: str | None = Query(None),
    limit: int = Query(100, ge=1, le=500),
):
    stmt = (
        select(Order)
        .where(Order.tenant_id == tenant.id)
        .options(selectinload(Order.lines))
        .order_by(Order.created_at.desc())
        .limit(limit)
    )
    if status:
        stmt = stmt.where(Order.status == status)
    rows = db.scalars(stmt).all()
    return [OrderAdminOut.model_validate(o) for o in rows]


@router.get("/orders/export.csv")
def export_orders_csv(db: Session = Depends(get_db), tenant: Tenant = AdminDep):
    rows = db.scalars(
        select(Order)
        .where(Order.tenant_id == tenant.id)
        .options(selectinload(Order.lines))
        .order_by(Order.created_at.desc())
    ).all()
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "order_number",
            "status",
            "created_at",
            "customer_name",
            "customer_phone",
            "customer_email",
            "shipping_address",
            "note",
            "payment_method",
            "currency",
            "total",
            "line_product",
            "line_color",
            "line_size",
            "line_qty",
            "line_unit_price",
            "line_total",
        ]
    )
    for order in rows:
        base = [
            order.order_number,
            order.status,
            order.created_at.isoformat() if order.created_at else "",
            order.customer_name,
            order.customer_phone,
            order.customer_email or "",
            order.shipping_address.replace("\n", " "),
            (order.note or "").replace("\n", " "),
            order.payment_method,
            order.currency_code,
            order.total,
        ]
        line_rows = order.lines or []
        if not line_rows:
            writer.writerow(base + ["", "", "", "", "", ""])
            continue
        for line in line_rows:
            writer.writerow(
                base
                + [
                    line.product_name,
                    line.color or "",
                    line.size or "",
                    line.quantity,
                    line.unit_price,
                    line.line_total,
                ]
            )
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="orders.csv"'},
    )


@router.get("/orders/{order_id}", response_model=OrderAdminOut)
def get_order(order_id: int, db: Session = Depends(get_db), tenant: Tenant = AdminDep):
    order = db.scalar(
        select(Order)
        .where(Order.id == order_id, Order.tenant_id == tenant.id)
        .options(selectinload(Order.lines))
    )
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    return OrderAdminOut.model_validate(order)


@router.patch("/orders/{order_id}", response_model=OrderAdminOut)
def update_order_status(
    order_id: int,
    payload: OrderStatusPatchIn,
    db: Session = Depends(get_db),
    tenant: Tenant = AdminDep,
):
    status = (payload.status or "").strip().lower()
    if status not in ORDER_STATUSES:
        raise HTTPException(status_code=400, detail="Invalid status")
    order = db.scalar(select(Order).where(Order.id == order_id, Order.tenant_id == tenant.id))
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    order.status = status
    db.commit()
    db.refresh(order)
    order = db.scalar(
        select(Order)
        .where(Order.id == order_id)
        .options(selectinload(Order.lines))
    )
    return OrderAdminOut.model_validate(order)
