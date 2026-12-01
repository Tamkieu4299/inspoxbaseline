/** Build-time SEO defaults when API is not available (per VITE_TENANT_SLUG). */
export type SeoDefaults = {
  title: string;
  description: string;
  image: string;
  url: string;
};

function defaultOgImage(slug: string): string {
  const fromEnv = (process.env.VITE_DEFAULT_OG_IMAGE || "").trim();
  if (fromEnv) return fromEnv;
  if (slug === "baseline") {
    return "https://media.inspoactive.com/inspo-media/media/abf2252a00344d758bad8262cea55934.png";
  }
  return "https://media.inspoactive.com/inspo-media/media/f98e73305af7470e9334e67cc5626121.jpg";
}

const BASELINE: SeoDefaults = {
  title: "BASELINE CLUB",
  description: "Baseline Club — vợt tennis, pickleball và lifestyle.",
  image: defaultOgImage("baseline"),
  url: "https://baselineclub.vn/",
};

const SHOP1: SeoDefaults = {
  title: "INSPO Active",
  description: "INSPO — activewear and lifestyle storefront.",
  image: defaultOgImage("shop1"),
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