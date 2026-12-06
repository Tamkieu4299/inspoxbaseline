import { describe, expect, it } from "vitest";
import { sanitizeAdminProductBody } from "../api";
import { blankProductDraft, productDraftToApiBody } from "./productDraft";

describe("sanitizeAdminProductBody", () => {
  it("nulls empty collection_id at the API layer", () => {
    const body = sanitizeAdminProductBody({ slug: "x", collection_id: "" });
    expect((body as { collection_id: null }).collection_id).toBeNull();
  });
});

describe("productDraftToApiBody", () => {
  it("converts empty collection_id to null", () => {
    const d = { ...blankProductDraft(), slug: "x", name: "X", collection_id: "" as const };
    const body = productDraftToApiBody(d);
    expect(body.collection_id).toBeNull();
  });

  it("converts empty category_id to null", () => {
    const d = { ...blankProductDraft(), slug: "x", name: "X", category_id: "" as const };
    const body = productDraftToApiBody(d);
    expect(body.category_id).toBeNull();
  });

  it("keeps retail_price_exact flag", () => {
    const d = {
      ...blankProductDraft(),
      slug: "x",
      name: "X",
      price: 5_799_000,
      retail_price_exact: true,
    };
    const body = productDraftToApiBody(d);
    expect(body.retail_price_exact).toBe(true);
    expect(body.price).toBe(5_799_000);
  });
});