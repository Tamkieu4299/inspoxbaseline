import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { api } from "../api";
import { useLanguage } from "../i18n";
import RevealOnScroll from "./RevealOnScroll";

export default function ProductLearningArticles({ productSlug }: { productSlug: string }) {
  const { lang, t } = useLanguage();
  const { data: posts } = useQuery({
    queryKey: ["blog-posts", "product", productSlug, lang],
    queryFn: () => api.getBlogPosts(lang, { product_slug: productSlug }),
  });

  if (!posts?.length) return null;

  return (
    <RevealOnScroll>
      <section className="mt-16 pt-12 border-t border-surface-container-high max-w-3xl">
        <h2 className="font-headline text-headline-lg text-primary uppercase tracking-tight mb-2">
          {t("learning.onProductTitle")}
        </h2>
        <p className="font-body text-body-md text-secondary mb-6">{t("learning.onProductSubtitle")}</p>
        <ul className="space-y-4">
          {posts.map((post) => (
            <li key={post.id}>
              <Link
                to={`/learning-center/${post.slug}`}
                className="group block border border-surface-container-high p-4 hover:border-forest-green transition-colors"
              >
                {post.learning_category && (
                  <span className="font-label text-label-caps text-secondary block mb-1">
                    {post.learning_category}
                  </span>
                )}
                <span className="font-headline text-headline-sm text-primary uppercase group-hover:text-forest-green transition-colors">
                  {post.title}
                </span>
                {post.excerpt && (
                  <p className="font-body text-body-sm text-secondary mt-2 line-clamp-2">{post.excerpt}</p>
                )}
              </Link>
            </li>
          ))}
        </ul>
        <Link
          to="/learning-center"
          className="inline-block mt-6 font-label text-label-caps text-forest-green hover:underline"
        >
          {t("learning.browseAll")}
        </Link>
      </section>
    </RevealOnScroll>
  );
}