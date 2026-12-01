import type { SitePublic } from "../types";

function upsertMeta(attr: "name" | "property", key: string, content: string) {
  if (!content.trim()) return;
  const sel = `meta[${attr}="${key}"]`;
  let el = document.querySelector(sel) as HTMLMetaElement | null;
  if (!el) {
    el = document.createElement("meta");
    el.setAttribute(attr, key);
    document.head.appendChild(el);
  }
  el.content = content;
}

export function applySiteSeo(site: SitePublic, canonicalUrl?: string) {
  const title = site.site_name?.trim() || document.title;
  const description =
    (site.footer_tagline || site.collections_subtitle || "").trim() || title;
  const image = (site.logo_url || site.favicon_url || "").trim();
  const url = (canonicalUrl || window.location.origin + "/").trim();

  document.title = title;
  upsertMeta("name", "description", description);
  upsertMeta("property", "og:type", "website");
  upsertMeta("property", "og:site_name", title);
  upsertMeta("property", "og:title", title);
  upsertMeta("property", "og:description", description);
  upsertMeta("property", "og:url", url);
  if (image) upsertMeta("property", "og:image", image);
  upsertMeta("name", "twitter:card", image ? "summary_large_image" : "summary");
  upsertMeta("name", "twitter:title", title);
  upsertMeta("name", "twitter:description", description);
  if (image) upsertMeta("name", "twitter:image", image);

  let canonical = document.querySelector("link[rel='canonical']") as HTMLLinkElement | null;
  if (!canonical) {
    canonical = document.createElement("link");
    canonical.rel = "canonical";
    document.head.appendChild(canonical);
  }
  canonical.href = url;
}