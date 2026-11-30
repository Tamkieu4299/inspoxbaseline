/** Build-time SEO defaults when API is not available (per VITE_TENANT_SLUG). */
export type SeoDefaults = {
  title: string;
  description: string;
  image: string;
  url: string;
};

const BASELINE: SeoDefaults = {
  title: "BASELINE CLUB",
  description: "Baseline Club — vợt tennis, pickleball và lifestyle.",
  image: "",
  url: "https://baselineclub.vn/",
};

const SHOP1: SeoDefaults = {
  title: "INSPO Active",
  description: "INSPO — activewear and lifestyle storefront.",
  image: "",
  url: "https://inspoactive.com/",
};

export function seoDefaultsForTenant(slug: string | undefined): SeoDefaults {
  const s = (slug || "shop1").trim().toLowerCase();
  if (s === "baseline") return { ...BASELINE };
  return { ...SHOP1 };
}

export const SEO_PLACEHOLDER = {
  title: "__SEO_TITLE__",
  description: "__SEO_DESCRIPTION__",
  image: "__SEO_IMAGE__",
  url: "__SEO_URL__",
} as const;

export function injectSeoIntoHtml(html: string, d: SeoDefaults): string {
  let out = html;
  const map: Record<string, string> = {
    [SEO_PLACEHOLDER.title]: escapeAttr(d.title),
    [SEO_PLACEHOLDER.description]: escapeAttr(d.description),
    [SEO_PLACEHOLDER.image]: escapeAttr(d.image),
    [SEO_PLACEHOLDER.url]: escapeAttr(d.url),
  };
  for (const [ph, val] of Object.entries(map)) {
    out = out.split(ph).join(val);
  }
  return out;
}

function escapeAttr(s: string): string {
  return s
    .replace(/&/g, "&amp;")
    .replace(/"/g, "&quot;")
    .replace(/</g, "&lt;");
}