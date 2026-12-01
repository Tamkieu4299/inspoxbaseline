import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import { injectSeoIntoHtml, seoDefaultsForTenant } from "./seo/buildDefaults";

const tenantSlug = process.env.VITE_TENANT_SLUG || "shop1";
const storefrontUrl = (process.env.VITE_STOREFRONT_URL || "").trim();
const seoDefaults = seoDefaultsForTenant(tenantSlug);
if (storefrontUrl) seoDefaults.url = storefrontUrl.endsWith("/") ? storefrontUrl : `${storefrontUrl}/`;

export default defineConfig({
  plugins: [
    react(),
    {
      name: "inject-seo-defaults",
      transformIndexHtml(html) {
        // Bake per-store defaults at build time so crawlers never see __SEO_*__ placeholders.
        // Container entrypoint may refresh from /api/site/seo when the backend is up.
        return injectSeoIntoHtml(html, seoDefaults);
      },
    },
  ],
  server: {
    port: 5173,
    proxy: {
      "/api": {
        target: process.env.VITE_API_URL || "http://localhost:8000",
        changeOrigin: true,
      },
    },
  },
});
