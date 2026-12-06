import { describe, expect, it } from "vitest";
import { categoryMenuLinks, categoryMenuTree, filterStorefrontCategories } from "./categoryNav";

const sample = [
  { id: 1, slug: "accessories", name: "ACCESSORIES", parent_id: null, nav_order: 90 },
  { id: 2, slug: "tennis-strings", name: "STRINGS", parent_id: 1, nav_order: 10 },
  { id: 3, slug: "tennis-bags", name: "BAGS", parent_id: 1, nav_order: 30 },
  { id: 9, slug: "brand-head", name: "HEAD", parent_id: null, nav_order: 0 },
];

describe("categoryNav", () => {
  it("filters brand-* slugs from storefront nav", () => {
    const filtered = filterStorefrontCategories(sample);
    expect(filtered.some((c) => c.slug.startsWith("brand-"))).toBe(false);
    expect(filtered).toHaveLength(3);
  });

  it("builds flyout children under accessories", () => {
    const tree = categoryMenuTree(sample);
    const acc = tree.find((n) => n.slug === "accessories");
    expect(acc?.children?.map((c) => c.slug).sort()).toEqual(["tennis-bags", "tennis-strings"]);
  });

  it("footer links use child categories when present", () => {
    const links = categoryMenuLinks(sample);
    const slugs = links.map((l) => l.to);
    expect(slugs).toContain("/products?category=tennis-bags");
    expect(slugs).toContain("/products?category=tennis-strings");
  });
});