from datetime import datetime

from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Table,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base

product_categories = Table(
    "product_categories",
    Base.metadata,
    Column("product_id", ForeignKey("products.id", ondelete="CASCADE"), primary_key=True),
    Column("category_id", ForeignKey("categories.id", ondelete="CASCADE"), primary_key=True),
)


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )


class Tenant(Base, TimestampMixin):
    __tablename__ = "tenants"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    slug: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(200))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    users: Mapped[list["User"]] = relationship(back_populates="tenant", cascade="all, delete-orphan")


class User(Base, TimestampMixin):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenants.id"), index=True)
    username: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(300))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    is_super_admin: Mapped[bool] = mapped_column(Boolean, default=False)

    tenant: Mapped["Tenant"] = relationship(back_populates="users")
    tenant_memberships: Mapped[list["UserTenantMembership"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )


class UserTenantMembership(Base, TimestampMixin):
    __tablename__ = "user_tenant_memberships"
    __table_args__ = (UniqueConstraint("user_id", "tenant_id", name="uq_user_tenant_membership"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenants.id", ondelete="CASCADE"), index=True)

    user: Mapped["User"] = relationship(back_populates="tenant_memberships")
    tenant: Mapped["Tenant"] = relationship()


class Media(Base, TimestampMixin):
    __tablename__ = "media"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    tenant_id: Mapped[int | None] = mapped_column(ForeignKey("tenants.id"), nullable=True, index=True)
    filename: Mapped[str] = mapped_column(String(255))
    object_key: Mapped[str] = mapped_column(String(500), unique=True)
    url: Mapped[str] = mapped_column(String(1000))
    content_type: Mapped[str] = mapped_column(String(100))
    size: Mapped[int] = mapped_column(Integer, default=0)


class Category(Base, TimestampMixin):
    __tablename__ = "categories"
    __table_args__ = (UniqueConstraint("tenant_id", "slug", name="uq_category_tenant_slug"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenants.id"), index=True)
    slug: Mapped[str] = mapped_column(String(100))
    name: Mapped[str] = mapped_column(String(100))
    name_vi: Mapped[str | None] = mapped_column(String(100), nullable=True)
    tagline: Mapped[str | None] = mapped_column(String(300), nullable=True)
    tagline_vi: Mapped[str | None] = mapped_column(String(300), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    description_vi: Mapped[str | None] = mapped_column(Text, nullable=True)
    content_blocks: Mapped[list | None] = mapped_column(JSON, nullable=True)
    content_blocks_vi: Mapped[list | None] = mapped_column(JSON, nullable=True)
    parent_id: Mapped[int | None] = mapped_column(
        ForeignKey("categories.id"), nullable=True, index=True
    )
    nav_order: Mapped[int] = mapped_column(Integer, default=0, index=True)

    products: Mapped[list["Product"]] = relationship(
        secondary=product_categories,
        back_populates="categories",
    )


class Collection(Base, TimestampMixin):
    __tablename__ = "collections"
    __table_args__ = (UniqueConstraint("tenant_id", "slug", name="uq_collection_tenant_slug"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenants.id"), index=True)
    slug: Mapped[str] = mapped_column(String(100))
    name: Mapped[str] = mapped_column(String(200))
    name_vi: Mapped[str | None] = mapped_column(String(200), nullable=True)
    tagline: Mapped[str | None] = mapped_column(String(300), nullable=True)
    tagline_vi: Mapped[str | None] = mapped_column(String(300), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    description_vi: Mapped[str | None] = mapped_column(Text, nullable=True)
    hero_image_id: Mapped[int | None] = mapped_column(
        ForeignKey("media.id"), nullable=True
    )
    hero_media: Mapped["Media | None"] = relationship("Media", foreign_keys=[hero_image_id])
    badge: Mapped[str | None] = mapped_column(String(50), nullable=True)
    is_featured: Mapped[bool] = mapped_column(Boolean, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    display_order: Mapped[int] = mapped_column(Integer, default=0)
    content_blocks: Mapped[list | None] = mapped_column(JSON, nullable=True)
    content_blocks_vi: Mapped[list | None] = mapped_column(JSON, nullable=True)

    products: Mapped[list["Product"]] = relationship(back_populates="collection")


class Product(Base, TimestampMixin):
    __tablename__ = "products"
    __table_args__ = (UniqueConstraint("tenant_id", "slug", name="uq_product_tenant_slug"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenants.id"), index=True)
    slug: Mapped[str] = mapped_column(String(200))
    name: Mapped[str] = mapped_column(String(300))
    name_vi: Mapped[str | None] = mapped_column(String(300), nullable=True)
    subtitle: Mapped[str | None] = mapped_column(String(300), nullable=True)
    subtitle_vi: Mapped[str | None] = mapped_column(String(300), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    description_vi: Mapped[str | None] = mapped_column(Text, nullable=True)
    price: Mapped[float] = mapped_column(Float, default=0.0)
    retail_price_exact: Mapped[bool] = mapped_column(Boolean, default=False)
    category_id: Mapped[int | None] = mapped_column(
        ForeignKey("categories.id"), nullable=True
    )
    collection_id: Mapped[int | None] = mapped_column(
        ForeignKey("collections.id"), nullable=True
    )
    badge: Mapped[str | None] = mapped_column(String(50), nullable=True)
    brand: Mapped[str | None] = mapped_column(String(80), nullable=True, index=True)
    gallery_layout: Mapped[str] = mapped_column(
        String(20), default="collage"
    )  # collage | grid | masonry | slideshow
    colors: Mapped[list] = mapped_column(JSON, default=list)
    sizes: Mapped[list] = mapped_column(JSON, default=list)
    tech_specs: Mapped[list] = mapped_column(JSON, default=list)
    features: Mapped[list] = mapped_column(JSON, default=list)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    is_featured: Mapped[bool] = mapped_column(Boolean, default=False)
    is_bestseller: Mapped[bool] = mapped_column(Boolean, default=False)
    list_order: Mapped[int] = mapped_column(Integer, default=0, index=True)
    finder_profile: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    complements: Mapped[list] = mapped_column(JSON, default=list)

    category: Mapped["Category | None"] = relationship(foreign_keys=[category_id])
    categories: Mapped[list["Category"]] = relationship(
        secondary=product_categories,
        back_populates="products",
    )
    collection: Mapped["Collection | None"] = relationship(back_populates="products")
    images: Mapped[list["ProductImage"]] = relationship(
        back_populates="product",
        cascade="all, delete-orphan",
        order_by="ProductImage.position",
    )


class ProductImage(Base):
    __tablename__ = "product_images"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"))
    media_id: Mapped[int | None] = mapped_column(ForeignKey("media.id"), nullable=True)
    url: Mapped[str] = mapped_column(String(1000))
    alt: Mapped[str | None] = mapped_column(String(500), nullable=True)
    color_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    position: Mapped[int] = mapped_column(Integer, default=0)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)

    product: Mapped["Product"] = relationship(back_populates="images")
    media: Mapped["Media | None"] = relationship("Media")


class HomeContent(Base, TimestampMixin):
    __tablename__ = "home_content"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenants.id"), unique=True, index=True)
    hero_kicker: Mapped[str] = mapped_column(String(200), default="EDEN COLLECTION")
    hero_kicker_vi: Mapped[str | None] = mapped_column(String(200), nullable=True)
    hero_title: Mapped[str] = mapped_column(String(300), default="THE EDEN DRESS")
    hero_title_vi: Mapped[str | None] = mapped_column(String(300), nullable=True)
    hero_subtitle: Mapped[str] = mapped_column(
        Text,
        default="A midi dress cut for movement. Precision seams, recycled crepe, and a drape that follows every line.",
    )
    hero_subtitle_vi: Mapped[str | None] = mapped_column(Text, nullable=True)
    hero_image_id: Mapped[int | None] = mapped_column(ForeignKey("media.id"), nullable=True)
    hero_media: Mapped["Media | None"] = relationship("Media", foreign_keys=[hero_image_id])
    hero_gradient: Mapped[bool] = mapped_column(Boolean, default=True)
    hero_text_color: Mapped[str] = mapped_column(String(20), default="#1c1917")
    hero_carousel: Mapped[bool] = mapped_column(Boolean, default=False)
    hero_image_ids: Mapped[list] = mapped_column(JSON, default=list)
    hero_carousel_interval: Mapped[int] = mapped_column(Integer, default=5)
    hero_colors: Mapped[dict] = mapped_column(JSON, default=dict)
    hero_primary_cta: Mapped[str] = mapped_column(String(200), default="SHOP THE DRESS")
    hero_primary_cta_vi: Mapped[str | None] = mapped_column(String(200), nullable=True)
    hero_primary_url: Mapped[str] = mapped_column(String(500), default="/collections/eden-collection")
    hero_secondary_cta: Mapped[str] = mapped_column(String(200), default="EXPLORE THE BRAND")
    hero_secondary_cta_vi: Mapped[str | None] = mapped_column(String(200), nullable=True)
    hero_secondary_url: Mapped[str] = mapped_column(String(500), default="/brand")
    trending_title: Mapped[str] = mapped_column(String(200), default="THE EDEN COLLECTION")
    trending_title_vi: Mapped[str | None] = mapped_column(String(200), nullable=True)
    trending_view_all_label: Mapped[str] = mapped_column(String(200), default="VIEW ALL")
    trending_view_all_label_vi: Mapped[str | None] = mapped_column(String(200), nullable=True)
    trending_view_all_url: Mapped[str] = mapped_column(String(500), default="/collections")
    latest_drops_title: Mapped[str] = mapped_column(String(200), default="LATEST DROPS")
    latest_drops_title_vi: Mapped[str | None] = mapped_column(String(200), nullable=True)
    master_title: Mapped[str] = mapped_column(String(300), default="THE EDEN DRESS")
    master_title_vi: Mapped[str | None] = mapped_column(String(300), nullable=True)
    master_description: Mapped[str] = mapped_column(
        Text,
        default="Three colorways. One silhouette. Cut from recycled performance crepe for movement, elegance, and everyday wear.",
    )
    master_description_vi: Mapped[str | None] = mapped_column(Text, nullable=True)
    master_media_id: Mapped[int | None] = mapped_column(ForeignKey("media.id"), nullable=True)
    master_media: Mapped["Media | None"] = relationship("Media", foreign_keys=[master_media_id])
    brand_hero_title: Mapped[str | None] = mapped_column(String(300), nullable=True)
    brand_hero_title_vi: Mapped[str | None] = mapped_column(String(300), nullable=True)
    brand_hero_subtitle: Mapped[str | None] = mapped_column(Text, nullable=True)
    brand_hero_subtitle_vi: Mapped[str | None] = mapped_column(Text, nullable=True)
    brand_hero_cta: Mapped[str | None] = mapped_column(String(200), nullable=True)
    brand_hero_cta_vi: Mapped[str | None] = mapped_column(String(200), nullable=True)
    brand_hero_image_id: Mapped[int | None] = mapped_column(ForeignKey("media.id"), nullable=True)
    brand_hero_media: Mapped["Media | None"] = relationship("Media", foreign_keys=[brand_hero_image_id])
    brand_hero_gradient: Mapped[bool] = mapped_column(Boolean, default=True)
    brand_hero_text_color: Mapped[str | None] = mapped_column(String(20), nullable=True)
    features: Mapped[list] = mapped_column(JSON, default=list)
    sections: Mapped[list] = mapped_column(JSON, default=list)


class EditorialItem(Base, TimestampMixin):
    __tablename__ = "editorial_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenants.id"), index=True)
    kind: Mapped[str] = mapped_column(String(20), default="image")  # image | quote | product_grid
    title: Mapped[str | None] = mapped_column(String(300), nullable=True)
    title_vi: Mapped[str | None] = mapped_column(String(300), nullable=True)
    subtitle: Mapped[str | None] = mapped_column(String(300), nullable=True)
    subtitle_vi: Mapped[str | None] = mapped_column(String(300), nullable=True)
    quote: Mapped[str | None] = mapped_column(Text, nullable=True)
    quote_vi: Mapped[str | None] = mapped_column(Text, nullable=True)
    author: Mapped[str | None] = mapped_column(String(200), nullable=True)
    author_vi: Mapped[str | None] = mapped_column(String(200), nullable=True)
    caption: Mapped[str | None] = mapped_column(String(500), nullable=True)
    caption_vi: Mapped[str | None] = mapped_column(String(500), nullable=True)
    media_id: Mapped[int | None] = mapped_column(ForeignKey("media.id"), nullable=True)
    media: Mapped["Media | None"] = relationship("Media")
    content: Mapped[list] = mapped_column(JSON, default=list)
    link_text: Mapped[str | None] = mapped_column(String(200), nullable=True)
    link_text_vi: Mapped[str | None] = mapped_column(String(200), nullable=True)
    link_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    position: Mapped[int] = mapped_column(Integer, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class Page(Base, TimestampMixin):
    __tablename__ = "pages"
    __table_args__ = (UniqueConstraint("tenant_id", "slug", name="uq_page_tenant_slug"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenants.id"), index=True)
    slug: Mapped[str] = mapped_column(String(100))
    title: Mapped[str] = mapped_column(String(300))
    title_vi: Mapped[str | None] = mapped_column(String(300), nullable=True)
    subtitle: Mapped[str | None] = mapped_column(Text, nullable=True)
    subtitle_vi: Mapped[str | None] = mapped_column(Text, nullable=True)
    hero_image_id: Mapped[int | None] = mapped_column(ForeignKey("media.id"), nullable=True)
    hero_media: Mapped["Media | None"] = relationship("Media", foreign_keys=[hero_image_id])
    hero_text_color: Mapped[str] = mapped_column(String(20), default="#1c1917")
    gradient: Mapped[bool] = mapped_column(Boolean, default=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    show_in_nav: Mapped[bool] = mapped_column(Boolean, default=True)
    nav_label: Mapped[str | None] = mapped_column(String(100), nullable=True)
    nav_label_vi: Mapped[str | None] = mapped_column(String(100), nullable=True)
    position: Mapped[int] = mapped_column(Integer, default=0)

    blocks: Mapped[list["PageBlock"]] = relationship(
        back_populates="page",
        cascade="all, delete-orphan",
        order_by="PageBlock.position",
    )


class PageBlock(Base):
    __tablename__ = "page_blocks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    page_id: Mapped[int] = mapped_column(ForeignKey("pages.id", ondelete="CASCADE"))
    block_type: Mapped[str] = mapped_column(String(20), default="text")
    data: Mapped[dict] = mapped_column(JSON, default=dict)
    position: Mapped[int] = mapped_column(Integer, default=0)

    page: Mapped["Page"] = relationship(back_populates="blocks")


class BlogPost(Base, TimestampMixin):
    __tablename__ = "blog_posts"
    __table_args__ = (UniqueConstraint("tenant_id", "slug", name="uq_blogpost_tenant_slug"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenants.id"), index=True)
    slug: Mapped[str] = mapped_column(String(200))
    title: Mapped[str] = mapped_column(String(300))
    title_vi: Mapped[str | None] = mapped_column(String(300), nullable=True)
    excerpt: Mapped[str | None] = mapped_column(Text, nullable=True)
    excerpt_vi: Mapped[str | None] = mapped_column(Text, nullable=True)
    cover_image_id: Mapped[int | None] = mapped_column(ForeignKey("media.id"), nullable=True)
    cover_media: Mapped["Media | None"] = relationship("Media", foreign_keys=[cover_image_id])
    hero_text_color: Mapped[str] = mapped_column(String(20), default="#1c1917")
    gradient: Mapped[bool] = mapped_column(Boolean, default=True)
    content: Mapped[list] = mapped_column(JSON, default=list)
    learning_category: Mapped[str | None] = mapped_column(String(80), nullable=True)
    learning_category_vi: Mapped[str | None] = mapped_column(String(120), nullable=True)
    product_slugs: Mapped[list] = mapped_column(JSON, default=list)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    published_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class ShopQuiz(Base, TimestampMixin):
    __tablename__ = "shop_quizzes"
    __table_args__ = (UniqueConstraint("tenant_id", "slug", name="uq_quiz_tenant_slug"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenants.id"), index=True)
    slug: Mapped[str] = mapped_column(String(200))
    title: Mapped[str] = mapped_column(String(300))
    title_vi: Mapped[str | None] = mapped_column(String(300), nullable=True)
    subtitle: Mapped[str | None] = mapped_column(Text, nullable=True)
    subtitle_vi: Mapped[str | None] = mapped_column(Text, nullable=True)
    nav_label: Mapped[str | None] = mapped_column(String(120), nullable=True)
    nav_label_vi: Mapped[str | None] = mapped_column(String(120), nullable=True)
    show_in_nav: Mapped[bool] = mapped_column(Boolean, default=False)
    is_published: Mapped[bool] = mapped_column(Boolean, default=False)
    hero_kicker: Mapped[str | None] = mapped_column(String(200), nullable=True)
    hero_kicker_vi: Mapped[str | None] = mapped_column(String(200), nullable=True)
    hero_badges: Mapped[list] = mapped_column(JSON, default=list)
    faq: Mapped[list] = mapped_column(JSON, default=list)
    dimensions: Mapped[list] = mapped_column(JSON, default=list)
    dimension_weights: Mapped[dict] = mapped_column(JSON, default=dict)
    steps: Mapped[list] = mapped_column(JSON, default=list)
    product_filter: Mapped[dict] = mapped_column(JSON, default=dict)


class SiteSettings(Base, TimestampMixin):
    __tablename__ = "site_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenants.id"), unique=True, index=True)
    site_name: Mapped[str] = mapped_column(String(200), default="INSPO")
    logo_media_id: Mapped[int | None] = mapped_column(ForeignKey("media.id"), nullable=True)
    logo_media: Mapped["Media | None"] = relationship("Media", foreign_keys=[logo_media_id])
    favicon_media_id: Mapped[int | None] = mapped_column(ForeignKey("media.id"), nullable=True)
    favicon_media: Mapped["Media | None"] = relationship("Media", foreign_keys=[favicon_media_id])
    nav_items: Mapped[list] = mapped_column(JSON, default=list)
    currency_code: Mapped[str] = mapped_column(String(3), default="VND")
    usd_to_vnd_rate: Mapped[float] = mapped_column(Float, default=24500.0)
    footer_tagline: Mapped[str | None] = mapped_column(String(500), nullable=True)
    footer_tagline_vi: Mapped[str | None] = mapped_column(String(500), nullable=True)
    collections_subtitle: Mapped[str | None] = mapped_column(String(500), nullable=True)
    collections_subtitle_vi: Mapped[str | None] = mapped_column(String(500), nullable=True)
    footer_links: Mapped[list] = mapped_column(JSON, default=list)
    footer_contact: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    navbar_background_color: Mapped[str | None] = mapped_column(String(20), nullable=True)
    footer_background_color: Mapped[str | None] = mapped_column(String(20), nullable=True)
    footer_text_color: Mapped[str | None] = mapped_column(String(20), nullable=True)
    order_notification_email: Mapped[str | None] = mapped_column(String(320), nullable=True)
    order_webhook_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    storefront_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    bidding_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    zalo_webhook_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    home_popup_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    home_popup_media_id: Mapped[int | None] = mapped_column(ForeignKey("media.id"), nullable=True)
    home_popup_media: Mapped["Media | None"] = relationship("Media", foreign_keys=[home_popup_media_id])
    home_popup_link: Mapped[str | None] = mapped_column(String(500), nullable=True)
    home_popup_items: Mapped[list] = mapped_column(JSON, default=list)
    home_popup_price: Mapped[float | None] = mapped_column(Float, nullable=True)


class Order(Base, TimestampMixin):
    __tablename__ = "orders"
    __table_args__ = (UniqueConstraint("tenant_id", "order_number", name="uq_order_tenant_number"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenants.id"), index=True)
    order_number: Mapped[str] = mapped_column(String(40), index=True)
    status: Mapped[str] = mapped_column(String(30), default="new", index=True)
    payment_method: Mapped[str] = mapped_column(String(30), default="cod")
    currency_code: Mapped[str] = mapped_column(String(3), default="VND")
    customer_name: Mapped[str] = mapped_column(String(200))
    customer_phone: Mapped[str] = mapped_column(String(40), index=True)
    customer_email: Mapped[str | None] = mapped_column(String(320), nullable=True)
    shipping_address: Mapped[str] = mapped_column(Text)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    subtotal: Mapped[float] = mapped_column(Float, default=0.0)
    total: Mapped[float] = mapped_column(Float, default=0.0)
    webhook_delivery_status: Mapped[str | None] = mapped_column(String(30), nullable=True)
    webhook_last_error: Mapped[str | None] = mapped_column(String(500), nullable=True)

    lines: Mapped[list["OrderLine"]] = relationship(
        back_populates="order", cascade="all, delete-orphan"
    )


class OrderLine(Base):
    __tablename__ = "order_lines"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"), index=True)
    product_id: Mapped[int | None] = mapped_column(ForeignKey("products.id"), nullable=True)
    product_slug: Mapped[str] = mapped_column(String(200))
    product_name: Mapped[str] = mapped_column(String(300))
    color: Mapped[str | None] = mapped_column(String(200), nullable=True)
    size: Mapped[str | None] = mapped_column(String(80), nullable=True)
    image_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    quantity: Mapped[int] = mapped_column(Integer, default=1)
    unit_price: Mapped[float] = mapped_column(Float, default=0.0)
    line_total: Mapped[float] = mapped_column(Float, default=0.0)

    order: Mapped["Order"] = relationship(back_populates="lines")


class AuctionLot(Base, TimestampMixin):
    __tablename__ = "auction_lots"
    __table_args__ = (UniqueConstraint("tenant_id", "product_id", name="uq_auction_tenant_product"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenants.id"), index=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"), index=True)
    starting_bid: Mapped[float] = mapped_column(Float, default=0.0)
    min_increment: Mapped[float] = mapped_column(Float, default=100_000.0)
    reserve_price: Mapped[float | None] = mapped_column(Float, nullable=True)
    ends_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="draft", index=True)
    # draft | live | ended | sold | cancelled
    is_published: Mapped[bool] = mapped_column(Boolean, default=False)
    current_bid_amount: Mapped[float | None] = mapped_column(Float, nullable=True)
    current_bid_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    headline: Mapped[str | None] = mapped_column(String(500), nullable=True)
    headline_vi: Mapped[str | None] = mapped_column(String(500), nullable=True)

    product: Mapped["Product"] = relationship("Product", foreign_keys=[product_id])
    bids: Mapped[list["AuctionBid"]] = relationship(
        back_populates="lot", cascade="all, delete-orphan"
    )


class AuctionBid(Base, TimestampMixin):
    __tablename__ = "auction_bids"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    lot_id: Mapped[int] = mapped_column(ForeignKey("auction_lots.id", ondelete="CASCADE"), index=True)
    amount: Mapped[float] = mapped_column(Float)
    bidder_name: Mapped[str] = mapped_column(String(200))
    bidder_phone: Mapped[str] = mapped_column(String(40), index=True)
    bidder_email: Mapped[str | None] = mapped_column(String(320), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="leading", index=True)
    # leading | outbid | won | lost | rejected
    note: Mapped[str | None] = mapped_column(Text, nullable=True)

    lot: Mapped["AuctionLot"] = relationship(back_populates="bids")


class AnalyticsEvent(Base):
    """First-party storefront telemetry (page views, product views, funnel)."""

    __tablename__ = "analytics_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenants.id"), index=True)
    occurred_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)
    event_type: Mapped[str] = mapped_column(String(32), index=True)
    path: Mapped[str] = mapped_column(String(500), default="")
    product_id: Mapped[int | None] = mapped_column(
        ForeignKey("products.id", ondelete="SET NULL"), nullable=True, index=True
    )
    visitor_key: Mapped[str] = mapped_column(String(64), index=True)
    session_key: Mapped[str] = mapped_column(String(64), index=True)
    referrer: Mapped[str | None] = mapped_column(String(500), nullable=True)
    referrer_host: Mapped[str | None] = mapped_column(String(200), nullable=True, index=True)
    device_class: Mapped[str | None] = mapped_column(String(20), nullable=True)
