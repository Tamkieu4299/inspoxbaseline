import { Link, Navigate, useSearchParams } from "react-router-dom";
import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "../api";
import { useLanguage } from "../i18n";
import RevealOnScroll from "../components/RevealOnScroll";
import type { BlogPost } from "../types";

const CATEGORY_KEYS = [
  { key: "", labelVi: "Tất cả", labelEn: "All" },
  { key: "guides-racquets", labelVi: "Hướng dẫn — Vợt", labelEn: "Racquet guides" },
  { key: "guides-strings", labelVi: "Hướng dẫn — Dây", labelEn: "String guides" },
  { key: "tennis-101", labelVi: "Tennis 101", labelEn: "Tennis 101" },
  { key: "product-review", labelVi: "Đánh giá sản phẩm", labelEn: "Product reviews" },
] as const;

function formatDate(date: string, lang: string) {
  return new Date(date).toLocaleDateString(lang === "vi" ? "vi-VN" : "en-US", {
    year: "numeric",
    month: "long",
    day: "numeric",
  });
}

function postHref(slug: string) {
  return `/learning-center/${slug}`;
}

export default function BlogsPage() {
  const { lang, t } = useLanguage();
  const [searchParams, setSearchParams] = useSearchParams();
  const category = searchParams.get("category") || "";
  const [qInput, setQInput] = useState(searchParams.get("q") || "");
  const q = searchParams.get("q") || "";

  const { data: blog, isLoading: pageLoading, isError: pageError } = useQuery({
    queryKey: ["page", "blogs", lang],
    queryFn: () => api.getPage("blogs", lang),
    retry: false,
  });
  const { data: posts, isLoading: postsLoading } = useQuery({
    queryKey: ["blog-posts", lang, category, q],
    queryFn: () => api.getBlogPosts(lang, { category: category || undefined, q: q || undefined }),
  });

  const postLinkPrefix = useMemo(() => "/learning-center", []);

  if (pageLoading || postsLoading) {
    return (
      <main className="pt-20 max-w-[1440px] mx-auto px-8 py-16">
        <p className="font-body text-body-md text-secondary">{t("loading")}</p>
      </main>
    );
  }

  if (pageError || !blog) {
    return <Navigate to="/" replace />;
  }

  function applySearch(e: React.FormEvent) {
    e.preventDefault();
    const next = new URLSearchParams(searchParams);
    if (qInput.trim()) next.set("q", qInput.trim());
    else next.delete("q");
    setSearchParams(next);
  }

  function setCategory(key: string) {
    const next = new URLSearchParams(searchParams);
    if (key) next.set("category", key);
    else next.delete("category");
    setSearchParams(next);
  }

  return (
    <main className="pt-20">
      <section className="relative w-full h-[420px] min-h-[320px] flex items-end pb-14 px-8 max-w-[1440px] mx-auto overflow-hidden">
        {blog.hero_media?.url && (
          <div
            className="absolute inset-0 bg-cover bg-center"
            style={{ backgroundImage: `url('${blog.hero_media.url}')` }}
          />
        )}
        {blog.gradient !== false && (
          <div className="absolute inset-0 bg-gradient-to-t from-surface-container-lowest via-surface-container-lowest/60 to-transparent" />
        )}
        <RevealOnScroll immediate className="relative z-10 max-w-3xl flex flex-col items-start gap-3">
          <h1
            className="font-display text-display-lg-mobile md:text-display-lg text-primary uppercase leading-none tracking-tighter"
            style={blog.hero_text_color ? { color: blog.hero_text_color } : undefined}
          >
            {lang === "vi" ? t("learning.heroTitle") : blog.title}
          </h1>
          <p
            className="font-body text-body-lg text-secondary max-w-xl"
            style={blog.hero_text_color ? { color: blog.hero_text_color } : undefined}
          >
            {lang === "vi" ? t("learning.heroSubtitle") : blog.subtitle}
          </p>
        </RevealOnScroll>
      </section>

      <section className="py-10 px-4 md:px-8 max-w-[1440px] mx-auto space-y-8">
        <form onSubmit={applySearch} className="flex flex-col sm:flex-row gap-3 max-w-xl">
          <input
            type="search"
            value={qInput}
            onChange={(e) => setQInput(e.target.value)}
            placeholder={t("learning.searchPlaceholder")}
            className="flex-1 border border-surface-container-high px-4 py-3 font-body text-body-md bg-white"
          />
          <button
            type="submit"
            className="px-6 py-3 bg-primary text-on-primary font-label text-label-caps uppercase"
          >
            {t("learning.search")}
          </button>
        </form>

        <div className="flex flex-wrap gap-2">
          {CATEGORY_KEYS.map((c) => {
            const label = lang === "vi" ? c.labelVi : c.labelEn;
            const active = category === c.key;
            return (
              <button
                key={c.key || "all"}
                type="button"
                onClick={() => setCategory(c.key)}
                className={`px-4 py-2 font-label text-label-caps text-sm border transition-colors ${
                  active
                    ? "bg-forest-green text-white border-forest-green"
                    : "bg-white text-secondary border-surface-container-high hover:border-forest-green"
                }`}
              >
                {label}
              </button>
            );
          })}
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-6">
          {(posts || []).map((post: BlogPost, index) => (
            <RevealOnScroll key={post.id} className="h-full" delay={(index % 6) * 50}>
              <Link
                to={`${postLinkPrefix}/${post.slug}`}
                className="group flex flex-col h-full border border-surface-container-high bg-white hover:border-forest-green transition-colors"
              >
                <div className="w-full aspect-[4/3] bg-surface-container-low overflow-hidden">
                  {post.cover_media?.url && (
                    <img
                      src={post.cover_media.url}
                      alt={post.title}
                      className="w-full h-full object-cover group-hover:scale-105 transition-transform duration-500"
                    />
                  )}
                </div>
                <div className="p-6 flex flex-col gap-2 flex-grow">
                  {post.learning_category && (
                    <span className="font-label text-label-caps text-forest-green">
                      {post.learning_category}
                    </span>
                  )}
                  {post.published_at && (
                    <span className="font-label text-label-caps text-secondary">
                      {formatDate(post.published_at, lang)}
                    </span>
                  )}
                  <h2 className="font-headline text-headline-md text-primary uppercase leading-tight group-hover:text-forest-green transition-colors">
                    {post.title}
                  </h2>
                  {post.excerpt && (
                    <p className="font-body text-body-md text-secondary">{post.excerpt}</p>
                  )}
                </div>
              </Link>
            </RevealOnScroll>
          ))}
        </div>
        {(!posts || posts.length === 0) && (
          <p className="font-body text-body-md text-secondary">{t("blog.noPosts")}</p>
        )}
      </section>
    </main>
  );
}