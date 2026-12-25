from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class TenantOut(ORMModel):
    id: int
    slug: str
    name: str


class UserOut(ORMModel):
    id: int
    username: str
    tenant_id: int
    is_super_admin: bool = False


class LoginIn(BaseModel):
    username: str
    password: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    tenant: TenantOut
    user: UserOut
    accessible_tenants: list[TenantOut] = Field(default_factory=list)


class MeOut(BaseModel):
    user: UserOut
    tenant: TenantOut
    accessible_tenants: list[TenantOut] = Field(default_factory=list)


class AdminUserOut(ORMModel):
    id: int
    username: str
    is_active: bool
    is_super_admin: bool
    tenant_ids: list[int] = Field(default_factory=list)
    created_at: datetime


class AdminUserCreateIn(BaseModel):
    username: str
    is_super_admin: bool = False
    tenant_ids: list[int] = Field(default_factory=list)


class AdminUserUpdateIn(BaseModel):
    is_active: bool | None = None
    is_super_admin: bool | None = None
    tenant_ids: list[int] | None = None


class AdminUserCreateOut(BaseModel):
    user: AdminUserOut
    generated_password: str


class TenantAdminOut(ORMModel):
    id: int
    slug: str
    name: str
    is_active: bool
    created_at: datetime
    admin_username: str | None = None


class TenantCreateIn(BaseModel):
    slug: str
    name: str
    admin_password: str | None = None


class TenantUpdateIn(BaseModel):
    name: str | None = None
    is_active: bool | None = None


class ResetPasswordIn(BaseModel):
    password: str


class MediaOut(ORMModel):
    id: int
    filename: str
    url: str
    content_type: str
    size: int


class CatalogContentBlock(BaseModel):
    block_type: str
    position: int = 0
    data: dict = Field(default_factory=dict)


class CategoryBase(BaseModel):
    slug: str
    name: str
    name_vi: str | None = None
    tagline: str | None = None
    tagline_vi: str | None = None
    description: str | None = None
    description_vi: str | None = None
    content_blocks: list[CatalogContentBlock] = Field(default_factory=list)
    content_blocks_vi: list[CatalogContentBlock] | None = None
    parent_id: int | None = None
    nav_order: int = 0

    @field_validator("content_blocks", mode="before")
    @classmethod
    def _coerce_category_content_blocks(cls, v: Any) -> list:
        return v if v is not None else []


class CategoryIn(CategoryBase):
    pass


class CategoryOut(CategoryBase, ORMModel):
    id: int


class ProductImageIn(BaseModel):
    media_id: int | None = None
    url: str = ""
    alt: str | None = None
    color_name: str | None = None
    position: int = 0
    enabled: bool = True


class ProductComplementLink(BaseModel):
    product_id: int
    role: str = "pair"


class ProductSummaryCard(BaseModel):
    id: int
    slug: str
    name: str
    price: float = 0.0
    retail_price_exact: bool = False
    brand: str | None = None
    image_url: str | None = None


class ProductComplementOut(BaseModel):
    role: str
    product: ProductSummaryCard


class ProductImageOut(ORMModel):
    id: int
    media_id: int | None
    url: str
    alt: str | None
    color_name: str | None = None
    position: int
    enabled: bool


class ProductBase(BaseModel):
    slug: str
    name: str
    name_vi: str | None = None
    subtitle: str | None = None
    subtitle_vi: str | None = None
    description: str | None = None
    description_vi: str | None = None
    price: float = 0.0
    retail_price_exact: bool = False
    category_id: int | None = None
    collection_id: int | None = None
    badge: str | None = None
    brand: str | None = None
    gallery_layout: str = "collage"
    colors: list[Any] = Field(default_factory=list)
    sizes: list[Any] = Field(default_factory=list)
    tech_specs: list[Any] = Field(default_factory=list)
    features: list[Any] = Field(default_factory=list)
    is_active: bool = True
    is_featured: bool = False
    is_bestseller: bool = False
    list_order: int = 0
    finder_profile: dict[str, Any] | None = None
    complements: list[ProductComplementLink] = Field(default_factory=list)


class ProductIn(ProductBase):
    images: list[ProductImageIn] = Field(default_factory=list)
    category_ids: list[int] = Field(default_factory=list)

    @field_validator("category_id", "collection_id", mode="before")
    @classmethod
    def _optional_fk_not_empty_str(cls, v: object) -> object:
        if v is None or v == "":
            return None
        if isinstance(v, str) and not str(v).strip():
            return None
        return v


class ProductOut(ProductBase, ORMModel):
    id: int
    created_at: datetime
    images: list[ProductImageOut] = Field(default_factory=list)
    complement_products: list[ProductComplementOut] = Field(default_factory=list)
    category: CategoryOut | None = None
    categories: list[CategoryOut] = Field(default_factory=list)
    collection: "CollectionSummary | None" = None


class ProductSummary(ProductOut):
    pass


class CollectionBase(BaseModel):
    slug: str
    name: str
    name_vi: str | None = None
    tagline: str | None = None
    tagline_vi: str | None = None
    description: str | None = None
    description_vi: str | None = None
    content_blocks: list[CatalogContentBlock] = Field(default_factory=list)
    content_blocks_vi: list[CatalogContentBlock] | None = None
    hero_image_id: int | None = None
    badge: str | None = None
    is_featured: bool = False
    is_active: bool = True
    display_order: int = 0

    @field_validator("content_blocks", mode="before")
    @classmethod
    def _coerce_collection_content_blocks(cls, v: Any) -> list:
        return v if v is not None else []


class CollectionIn(CollectionBase):
    pass


class CollectionSummary(CollectionBase, ORMModel):
    id: int
    hero_media: MediaOut | None = None


class CollectionOut(CollectionSummary):
    products: list[ProductOut] = Field(default_factory=list)


class HomeContentIn(BaseModel):
    hero_kicker: str = "EDEN COLLECTION"
    hero_kicker_vi: str | None = None
    hero_title: str = "THE EDEN DRESS"
    hero_title_vi: str | None = None
    hero_subtitle: str = ""
    hero_subtitle_vi: str | None = None
    hero_image_id: int | None = None
    hero_gradient: bool = True
    hero_text_color: str = "#1c1917"
    hero_carousel: bool = False
    hero_image_ids: list[int] = Field(default_factory=list)
    hero_carousel_interval: int = 5
    hero_colors: dict[str, str] = Field(default_factory=dict)
    hero_primary_cta: str = "SHOP THE DRESS"
    hero_primary_cta_vi: str | None = None
    hero_primary_url: str = "/collections/eden-collection"
    hero_secondary_cta: str = "EXPLORE THE BRAND"
    hero_secondary_cta_vi: str | None = None
    hero_secondary_url: str = "/brand"
    trending_title: str = "THE EDEN COLLECTION"
    trending_title_vi: str | None = None
    trending_view_all_label: str = "VIEW ALL"
    trending_view_all_label_vi: str | None = None
    trending_view_all_url: str = "/collections"
    latest_drops_title: str = "LATEST DROPS"
    latest_drops_title_vi: str | None = None
    master_title: str = "THE EDEN DRESS"
    master_title_vi: str | None = None
    master_description: str = ""
    master_description_vi: str | None = None
    master_media_id: int | None = None
    features: list[Any] = Field(default_factory=list)
    sections: list[Any] = Field(default_factory=list)
    brand_hero_title: str | None = None
    brand_hero_title_vi: str | None = None
    brand_hero_subtitle: str | None = None
    brand_hero_subtitle_vi: str | None = None
    brand_hero_cta: str | None = None
    brand_hero_cta_vi: str | None = None
    brand_hero_image_id: int | None = None
    brand_hero_gradient: bool = True
    brand_hero_text_color: str | None = None


class HomeContentOut(HomeContentIn, ORMModel):
    id: int
    hero_media: MediaOut | None = None
    master_media: MediaOut | None = None
    brand_hero_media: MediaOut | None = None


class EditorialItemIn(BaseModel):
    kind: str = "image"
    title: str | None = None
    title_vi: str | None = None
    subtitle: str | None = None
    subtitle_vi: str | None = None
    quote: str | None = None
    quote_vi: str | None = None
    author: str | None = None
    author_vi: str | None = None
    caption: str | None = None
    caption_vi: str | None = None
    media_id: int | None = None
    content: list[Any] = Field(default_factory=list)
    link_text: str | None = None
    link_text_vi: str | None = None
    link_url: str | None = None
    position: int = 0
    is_active: bool = True


class EditorialItemOut(EditorialItemIn, ORMModel):
    id: int
    media: MediaOut | None = None


class ProductListOut(BaseModel):
    items: list[ProductOut]
    total: int
    page: int
    page_size: int
    total_pages: int


class HomeOut(BaseModel):
    hero: dict[str, Any]
    trending: list[CollectionOut]
    latest_drops: list[ProductOut]
    master: dict[str, Any]
    sections: list[Any] = Field(default_factory=list)


class EditorialOut(BaseModel):
    hero_title: str
    hero_subtitle: str
    hero_cta: str
    hero_image: str | None = None
    hero_gradient: bool = True
    hero_text_color: str = "#1c1917"
    items: list[EditorialItemOut]


class PageBlockIn(BaseModel):
    block_type: str = "text"
    data: dict[str, Any] = Field(default_factory=dict)
    position: int = 0


class PageBlockOut(ORMModel):
    id: int
    block_type: str
    data: dict[str, Any]
    position: int


class PageBase(BaseModel):
    slug: str
    title: str
    title_vi: str | None = None
    subtitle: str | None = None
    subtitle_vi: str | None = None
    hero_image_id: int | None = None
    hero_text_color: str = "#1c1917"
    gradient: bool = True
    is_active: bool = True
    show_in_nav: bool = True
    nav_label: str | None = None
    nav_label_vi: str | None = None
    position: int = 0


class PageIn(PageBase):
    blocks: list[PageBlockIn] = Field(default_factory=list)


class PageNavOut(ORMModel):
    id: int
    slug: str
    title: str
    title_vi: str | None = None
    nav_label: str | None = None
    nav_label_vi: str | None = None
    position: int


class PageOut(PageBase, ORMModel):
    id: int
    hero_media: MediaOut | None = None
    blocks: list[PageBlockOut] = Field(default_factory=list)


class BlogPostBase(BaseModel):
    slug: str
    title: str
    title_vi: str | None = None
    excerpt: str | None = None
    excerpt_vi: str | None = None
    cover_image_id: int | None = None
    hero_text_color: str = "#1c1917"
    gradient: bool = True
    content: list[Any] = Field(default_factory=list)
    learning_category: str | None = None
    learning_category_vi: str | None = None
    product_slugs: list[str] = Field(default_factory=list)
    is_active: bool = True
    published_at: datetime | None = None


class BlogPostIn(BlogPostBase):
    pass


class BlogPostSummaryOut(BlogPostBase, ORMModel):
    id: int
    cover_media: MediaOut | None = None
    created_at: datetime


class BlogPostOut(BlogPostSummaryOut):
    pass


class FooterLinkConfig(BaseModel):
    key: str
    enabled: bool = True
    label: str | None = None
    label_vi: str | None = None
    url: str | None = None


class FooterLinkPublic(BaseModel):
    label: str
    url: str | None = None


class FooterSocialLinkConfig(BaseModel):
    icon: str
    url: str


class FooterFloatingLinkConfig(BaseModel):
    icon: str
    url: str


class FooterContactConfig(BaseModel):
    phone: str | None = None
    email: str | None = None
    address: str | None = None
    address_vi: str | None = None
    business_registration: str | None = None
    business_registration_vi: str | None = None
    showroom_note: str | None = None
    showroom_note_vi: str | None = None
    opening_hours: str | None = None
    opening_hours_vi: str | None = None
    map_embed_url: str | None = None
    facebook_page_embed_url: str | None = None
    registration_badge_media_id: int | None = None
    registration_badge_url: str | None = None
    useful_links_title: str | None = None
    useful_links_title_vi: str | None = None
    categories_title: str | None = None
    categories_title_vi: str | None = None
    copyright_text: str | None = None
    copyright_text_vi: str | None = None
    show_product_categories: bool = True
    follow_section_title: str | None = None
    follow_section_title_vi: str | None = None
    floating_contact_enabled: bool = True
    floating_contact_links: list[FooterFloatingLinkConfig] = Field(default_factory=list)
    show_footer_brand: bool = True
    show_footer_tagline: bool = True
    show_footer_contact_details: bool = True
    show_footer_social_icons: bool = True
    show_footer_registration_badge: bool = True
    social_links: list[FooterSocialLinkConfig] = Field(default_factory=list)


class FooterSocialLinkPublic(BaseModel):
    icon: str
    url: str


class FooterFloatingLinkPublic(BaseModel):
    icon: str
    url: str


class FooterContactPublic(BaseModel):
    phone: str | None = None
    email: str | None = None
    address: str | None = None
    business_registration: str | None = None
    showroom_note: str | None = None
    opening_hours: str | None = None
    map_embed_url: str | None = None
    facebook_page_embed_url: str | None = None
    registration_badge_url: str | None = None
    useful_links_title: str | None = None
    categories_title: str | None = None
    copyright_line: str | None = None
    show_product_categories: bool = True
    show_footer_brand: bool = True
    show_footer_tagline: bool = True
    show_footer_contact_details: bool = True
    show_footer_social_icons: bool = True
    show_footer_registration_badge: bool = True
    follow_section_title: str | None = None
    social_links: list[FooterSocialLinkPublic] = Field(default_factory=list)
    floating_contact_links: list[FooterFloatingLinkPublic] = Field(default_factory=list)


class SiteSettingsBase(BaseModel):
    site_name: str = "INSPO"
    logo_media_id: int | None = None
    favicon_media_id: int | None = None
    nav_items: list[Any] = Field(default_factory=list)
    currency_code: str = "VND"
    usd_to_vnd_rate: float = 24500.0
    footer_tagline: str | None = None
    footer_tagline_vi: str | None = None
    collections_subtitle: str | None = None
    collections_subtitle_vi: str | None = None
    footer_links: list[FooterLinkConfig] = Field(default_factory=list)
    footer_contact: FooterContactConfig | None = None
    navbar_background_color: str | None = None
    footer_background_color: str | None = None
    footer_text_color: str | None = None
    order_notification_email: str | None = None
    order_webhook_url: str | None = None
    storefront_url: str | None = None
    bidding_enabled: bool = False
    zalo_webhook_url: str | None = None
    home_popup_enabled: bool = False
    home_popup_media_id: int | None = None
    home_popup_link: str | None = None
    home_popup_items: list[dict[str, Any]] = Field(default_factory=list)
    home_popup_price: float | None = None


class SiteSettingsIn(SiteSettingsBase):
    pass


class SiteSettingsOut(SiteSettingsBase, ORMModel):
    id: int
    logo_media: MediaOut | None = None
    favicon_media: MediaOut | None = None
    home_popup_media: MediaOut | None = None


class HomePopupProductPublic(BaseModel):
    slug: str
    name: str
    label: str | None = None
    image_url: str | None = None
    price: float
    compare_at_price: float | None = None


class HomePopupFlyerPublic(BaseModel):
    image_url: str
    link: str | None = None
    label: str | None = None


class SiteSeoPublic(BaseModel):
    title: str
    description: str | None = None
    image_url: str | None = None
    canonical_url: str | None = None


class SitePublic(BaseModel):
    site_name: str
    logo_url: str | None = None
    favicon_url: str | None = None
    nav_items: list[Any] = Field(default_factory=list)
    currency_code: str = "VND"
    usd_to_vnd_rate: float = 24500.0
    supported_currencies: list[str] = Field(default_factory=lambda: ["VND"])
    footer_tagline: str | None = None
    collections_subtitle: str | None = None
    footer_links: list[FooterLinkPublic] = Field(default_factory=list)
    footer_contact: FooterContactPublic | None = None
    navbar_background_color: str | None = None
    footer_background_color: str | None = None
    footer_text_color: str | None = None
    bidding_enabled: bool = False
    home_popup_enabled: bool = False
    home_popup_image_url: str | None = None
    home_popup_link: str | None = None
    home_popup_price: float | None = None
    home_popup_products: list[HomePopupProductPublic] = Field(default_factory=list)
    home_popup_flyers: list[HomePopupFlyerPublic] = Field(default_factory=list)


class ShopQuizBase(BaseModel):
    slug: str
    title: str
    title_vi: str | None = None
    subtitle: str | None = None
    subtitle_vi: str | None = None
    nav_label: str | None = None
    nav_label_vi: str | None = None
    show_in_nav: bool = False
    is_published: bool = False
    hero_kicker: str | None = None
    hero_kicker_vi: str | None = None
    hero_badges: list[Any] = Field(default_factory=list)
    faq: list[Any] = Field(default_factory=list)
    dimensions: list[Any] = Field(default_factory=list)
    dimension_weights: dict[str, Any] = Field(default_factory=dict)
    steps: list[Any] = Field(default_factory=list)
    product_filter: dict[str, Any] = Field(default_factory=dict)


class ShopQuizIn(ShopQuizBase):
    pass


class ShopQuizOut(ShopQuizBase, ORMModel):
    id: int
    created_at: datetime
    updated_at: datetime


class QuizNavOut(BaseModel):
    slug: str
    title: str
    nav_label: str | None = None


class QuizMatchProductOut(BaseModel):
    id: int
    slug: str
    name: str
    brand: str | None = None
    price: float
    retail_price_exact: bool = False
    image_url: str | None = None
    finder_profile: dict[str, Any] | None = None
    complement_products: list[ProductComplementOut] = Field(default_factory=list)


class ShopQuizPublicOut(ShopQuizBase):
    id: int
    match_products: list[QuizMatchProductOut] = Field(default_factory=list)


class OrderLineCreateIn(BaseModel):
    product_id: int
    quantity: int = 1
    color: str | None = None
    size: str | None = None


class OrderCreateIn(BaseModel):
    customer_name: str
    customer_phone: str
    shipping_address: str
    customer_email: str | None = None
    note: str | None = None
    items: list[OrderLineCreateIn] = Field(min_length=1)


class OrderLineOut(ORMModel):
    id: int
    product_id: int | None = None
    product_slug: str
    product_name: str
    color: str | None = None
    size: str | None = None
    quantity: int
    unit_price: float
    line_total: float


class OrderPublicOut(BaseModel):
    id: int
    order_number: str
    status: str
    payment_method: str
    currency_code: str
    customer_name: str
    customer_phone: str
    shipping_address: str
    note: str | None = None
    subtotal: float
    total: float
    created_at: datetime
    lines: list[OrderLineOut] = Field(default_factory=list)


class OrderCreatedOut(BaseModel):
    id: int
    order_number: str
    total: float
    currency_code: str


class OrderStatusPatchIn(BaseModel):
    status: str


class OrderAdminOut(ORMModel):
    id: int
    order_number: str
    status: str
    payment_method: str
    currency_code: str
    customer_name: str
    customer_phone: str
    customer_email: str | None = None
    shipping_address: str
    note: str | None = None
    subtotal: float
    total: float
    webhook_delivery_status: str | None = None
    webhook_last_error: str | None = None
    created_at: datetime
    updated_at: datetime
    lines: list[OrderLineOut] = Field(default_factory=list)


class AuctionBidIn(BaseModel):
    amount: float
    bidder_name: str
    bidder_phone: str
    bidder_email: str | None = None


class AuctionBidPublicOut(BaseModel):
    id: int
    amount: float
    bidder_name: str
    created_at: datetime
    status: str


class AuctionBidAdminOut(BaseModel):
    id: int
    amount: float
    bidder_name: str
    bidder_phone: str
    bidder_email: str | None = None
    status: str
    created_at: datetime
    note: str | None = None


class AuctionLotBaseIn(BaseModel):
    product_id: int
    starting_bid: float = 0
    min_increment: float = 100_000
    reserve_price: float | None = None
    ends_at: datetime | None = None
    status: str = "draft"
    is_published: bool = False
    headline: str | None = None
    headline_vi: str | None = None


class AuctionLotAdminOut(BaseModel):
    id: int
    product_id: int
    starting_bid: float
    min_increment: float
    reserve_price: float | None
    ends_at: datetime | None
    status: str
    is_published: bool
    current_bid_amount: float | None
    headline: str | None
    headline_vi: str | None
    created_at: datetime
    updated_at: datetime
    product_slug: str | None = None
    product_name: str | None = None
    bid_count: int = 0


class AuctionLotSummaryOut(BaseModel):
    id: int
    product_slug: str
    product_name: str
    image_url: str | None = None
    subtitle: str | None = None
    starting_bid: float
    current_bid: float | None = None
    min_next_bid: float
    ends_at: datetime | None = None
    state: str
    bid_count: int = 0
    headline: str | None = None


class AuctionLotDetailOut(AuctionLotSummaryOut):
    description: str | None = None
    tech_specs: list[Any] = Field(default_factory=list)
    features: list[Any] = Field(default_factory=list)
    images: list[ProductImageOut] = Field(default_factory=list)
    reserve_met: bool = True
    min_increment: float = 0
    recent_bids: list[AuctionBidPublicOut] = Field(default_factory=list)


class AuctionBidPlacedOut(BaseModel):
    ok: bool = True
    bid_id: int
    amount: float
    min_next_bid: float
    message: str
    message_vi: str


from pydantic import model_validator


class ProductInValidator(ProductIn):
    @model_validator(mode="after")
    def check_slug(self):
        if not self.slug:
            self.slug = ""
        return self


ProductOut.model_rebuild()
