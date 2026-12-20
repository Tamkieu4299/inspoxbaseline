import { useEffect, useMemo, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { api } from "../api";
import Icon from "../components/Icon";
import Lightbox from "../components/Lightbox";
import ProductGallery, { isGalleryLayout } from "../components/ProductGallery";
import RevealOnScroll from "../components/RevealOnScroll";
import { AuctionLiveBadge } from "../components/AuctionLiveBadge";
import ProductFeatureGrid from "../components/ProductFeatureGrid";
import { ProductDescription, ProductTechSpecList } from "../components/ProductStoryAndSpecs";
import { useLanguage } from "../i18n";
import { useStoreCurrency } from "../useStoreCurrency";
import { roundRetailVnd } from "../money";
import { useCart } from "../cart/CartContext";
import ProductComplementsSection from "../components/ProductComplementsSection";
import ProductLearningArticles from "../components/ProductLearningArticles";
import { trackAddToCart, trackProductView } from "../analytics/track";
import {
  canPurchaseWithVariants,
  colorDisplayName,
  enabledProductImages,
  firstImageIndexForColorway,
  getProductVariantOptions,
} from "../productDisplay";

export default function ProductDetail() {
  const { lang, t } = useLanguage();
  const { formatPrice } = useStoreCurrency();
  const { addLine } = useCart();
  const [added, setAdded] = useState(false);
  const { slug = "" } = useParams();
  const [lightboxIndex, setLightboxIndex] = useState<number | null>(null);
  const [selectedColorIndex, setSelectedColorIndex] = useState<number | null>(null);
  const [selectedSize, setSelectedSize] = useState<string | null>(null);

  const { data: site } = useQuery({ queryKey: ["site"], queryFn: () => api.getSite(lang) });
  const { data: product, isLoading } = useQuery({
    queryKey: ["product", slug, lang],
    queryFn: () => api.getProduct(slug, lang),
  });
  const { data: auction } = useQuery({
    queryKey: ["auction", slug, lang],
    queryFn: () => api.getAuction(slug, lang),
    enabled: Boolean(site?.bidding_enabled && slug),
    retry: false,
  });
  const auctionLive = auction?.state === "live";

  useEffect(() => {
    if (!product?.slug) return;
    trackProductView(product.slug);
  }, [product?.slug]);

  const variantOptions = useMemo(
    () => (product ? getProductVariantOptions(product) : null),
    [product]
  );
  const { colors, sizes, sizeOptions, hasColors, hasSizes } = variantOptions ?? {
    colors: [],
    sizes: [],
    sizeOptions: [],
    hasColors: false,
    hasSizes: false,
  };
  const gripSizePicker =
    hasSizes &&
    (product?.categories?.some((c) => c.slug === "rackets") ||
      sizes.every((s) => /^GRIP\s/i.test(s)));

  const selectedColor =
    hasColors && selectedColorIndex != null && selectedColorIndex >= 0
      ? colors[selectedColorIndex] ?? null
      : null;

  const galleryImages = useMemo(
    () => (product ? enabledProductImages(product.images) : []),
    [product]
  );

  const galleryFocusIndex = useMemo(() => {
    if (!product || !selectedColor?.name) return undefined;
    const idx = firstImageIndexForColorway(product.images, selectedColor.name);
    return idx ?? undefined;
  }, [product, selectedColor?.name]);

  const galleryLayout = product?.gallery_layout;
  const isSlideshowGallery = isGalleryLayout(galleryLayout) && galleryLayout === "slideshow";

  useEffect(() => {
    setSelectedColorIndex(null);
    setSelectedSize(null);
    setLightboxIndex(null);
  }, [slug, product?.id]);

  useEffect(() => {
    if (!selectedSize) return;
    const opt = sizeOptions.find((o) => o.name === selectedSize);
    if (opt && !opt.available) setSelectedSize(null);
  }, [selectedSize, sizeOptions]);

  function selectColorway(idx: number) {
    setSelectedColorIndex(idx);
    const colorName = colors[idx]?.name;
    if (!colorName || !product) return;
    const imageIdx = firstImageIndexForColorway(product.images, colorName);
    if (imageIdx == null) return;
    if (isSlideshowGallery) return;
    setLightboxIndex(imageIdx);
  }

  if (isLoading || !product) {
    return (
      <main className="pt-20 max-w-[1440px] mx-auto px-8 py-16">
        <p className="font-body text-body-md text-secondary">{t("loading")}</p>
      </main>
    );
  }

  const canAddToCart = variantOptions
    ? canPurchaseWithVariants(variantOptions, { size: selectedSize })
    : false;

  return (
    <>
      <main className="max-w-[1440px] mx-auto px-4 sm:px-6 md:px-8 pt-20 md:pt-24 pb-12 md:pb-24">
        <div className="grid grid-cols-1 md:grid-cols-12 gap-6 mb-16">
          <RevealOnScroll className="md:col-span-7" immediate>
            <ProductGallery
              images={galleryImages}
              name={product.name}
              layout={product.gallery_layout}
              activeIndex={galleryFocusIndex}
              onImageClick={(index) => setLightboxIndex(index)}
            />
          </RevealOnScroll>

          <RevealOnScroll className="md:col-span-5 flex flex-col md:pl-4 pt-8 md:pt-0" delay={80}>
            {product.badge && (
              <div className="mb-4">
                <span className="font-label text-label-caps bg-primary text-on-primary px-2 py-1 uppercase tracking-widest inline-block">
                  {product.badge}
                </span>
              </div>
            )}
            <h1 className="font-display text-display-lg-mobile md:text-display-lg text-primary uppercase mb-1 tracking-tighter">
              {product.name}
            </h1>
            {product.subtitle && (
              <p className="font-body text-body-md text-secondary max-w-2xl leading-relaxed mb-2">{product.subtitle}</p>
            )}
            <p className="font-headline text-headline-md text-primary mb-4">
              {formatPrice(Number(product.price) || 0, { roundRetail: !product.retail_price_exact })}
            </p>
            <ProductDescription description={product.description} title={product.name} />

            {hasColors && (
              <div className="mb-8">
                <h3 className="font-label text-label-caps text-primary mb-2 uppercase">
                  {t("product.colorway")}
                  {selectedColor ? `: ${colorDisplayName(selectedColor, lang).toUpperCase()}` : ""}
                </h3>
                <div className="flex flex-wrap gap-2">
                  {colors.map((c, idx) => {
                    const active = selectedColorIndex === idx;
                    return (
                      <button
                        key={`${c.name}-${idx}`}
                        type="button"
                        aria-label={colorDisplayName(c, lang)}
                        aria-pressed={active}
                        onClick={() => selectColorway(idx)}
                        className={`w-12 h-12 border-2 cursor-pointer focus:outline-none focus:ring-2 focus:ring-primary focus:ring-offset-2 transition-colors ${
                          active ? "border-primary" : "border-outline hover:border-primary"
                        }`}
                        style={{ backgroundColor: c.hex || "#eee" }}
                        title={colorDisplayName(c, lang)}
                      />
                    );
                  })}
                </div>
              </div>
            )}

            {hasSizes && (
              <div className="mb-8">
                <div className="flex justify-between items-end mb-2">
                  <h3 className="font-label text-label-caps text-primary uppercase">
                    {gripSizePicker ? t("product.gripSize") : t("product.size")}
                  </h3>
                </div>
                <div className="grid grid-cols-3 sm:grid-cols-4 md:grid-cols-5 gap-2">
                  {sizeOptions.map((opt) => {
                    const active = selectedSize === opt.name;
                    const soldOut = !opt.available;
                    return (
                      <button
                        key={opt.name}
                        type="button"
                        disabled={soldOut}
                        aria-disabled={soldOut}
                        onClick={() => !soldOut && setSelectedSize(opt.name)}
                        className={`py-2 border font-body text-body-md transition-colors ${
                          soldOut
                            ? "border-outline-variant bg-surface-container text-secondary/70 opacity-60 cursor-not-allowed"
                            : active
                              ? "border-primary bg-primary text-on-primary"
                              : "border-outline text-primary hover:border-primary hover:bg-surface-container"
                        }`}
                      >
                        <span className={soldOut ? "line-through decoration-secondary/60" : undefined}>{opt.name}</span>
                        {soldOut ? (
                          <span className="block font-label text-[9px] uppercase tracking-wider mt-0.5 text-secondary">
                            {t("product.sizeSoldOut")}
                          </span>
                        ) : null}
                      </button>
                    );
                  })}
                </div>
              </div>
            )}

            {auctionLive ? (
              <div className="mb-6 p-4 border border-red-500/35 bg-red-50/40 motion-safe:animate-auction-live-border">
                <div className="mb-2">
                  <AuctionLiveBadge label={t("auctions.live")} size="sm" />
                </div>
                <p className="font-body text-body-sm text-secondary mb-3">{t("product.auctionOnly")}</p>
                <Link
                  to={`/auctions/${slug}`}
                  className="inline-flex items-center gap-2 bg-primary text-on-primary font-label text-label-caps uppercase px-4 py-3"
                >
                  {t("auctions.viewAndBid")}
                </Link>
              </div>
            ) : null}

            {!auctionLive && !canAddToCart && hasSizes ? (
              <p className="font-body text-body-sm text-secondary mb-2">{t("product.selectSizeHint")}</p>
            ) : null}
            {!auctionLive && (
              <>
                <button
                  type="button"
                  disabled={!canAddToCart}
                  onClick={() => {
                    if (!product) return;
                    const img = enabledProductImages(product.images)[0];
                    trackAddToCart(product.slug);
                    addLine({
                      productId: product.id,
                      slug: product.slug,
                      name: product.name,
                      price: product.retail_price_exact
                        ? Number(product.price) || 0
                        : roundRetailVnd(Number(product.price) || 0),
                      color: selectedColor ? colorDisplayName(selectedColor, lang) : null,
                      size: selectedSize,
                      imageUrl: img?.url ?? null,
                    });
                    setAdded(true);
                    window.setTimeout(() => setAdded(false), 2500);
                  }}
                  className="w-full bg-primary text-on-primary font-label text-label-caps uppercase py-4 mb-2 hover:bg-inverse-surface transition-colors tracking-widest flex justify-center items-center gap-2 disabled:opacity-40 disabled:cursor-not-allowed"
                >
                  {t("product.addToCart")} <Icon name="arrow_forward" className="text-[20px]" />
                </button>
                {added ? (
                  <p className="font-body text-body-sm text-forest-green mb-4">
                    {t("product.addedToCart")}{" "}
                    <Link to="/cart" className="underline">
                      {t("cart.viewCart")}
                    </Link>
                  </p>
                ) : (
                  <div className="mb-6" />
                )}
              </>
            )}

            <ProductTechSpecList techSpecs={product.tech_specs} />
          </RevealOnScroll>
        </div>

        {product.complement_products && product.complement_products.length > 0 ? (
          <RevealOnScroll delay={100}>
            <ProductComplementsSection items={product.complement_products} />
          </RevealOnScroll>
        ) : null}

        <ProductLearningArticles productSlug={product.slug} />

        <RevealOnScroll delay={120}>
          <ProductFeatureGrid features={product.features} />
        </RevealOnScroll>
      </main>
      {lightboxIndex !== null && (
        <Lightbox
          images={galleryImages}
          name={product.name}
          startIndex={lightboxIndex}
          onClose={() => setLightboxIndex(null)}
        />
      )}
    </>
  );
}
