import { describe, expect, it } from "vitest";
import { roundRetailVnd } from "./money";

describe("roundRetailVnd", () => {
  it("leaves small amounts unchanged", () => {
    expect(roundRetailVnd(5799)).toBe(5799);
  });

  it("rounds to nearest 10,000₫ for retail", () => {
    expect(roundRetailVnd(5_799_000)).toBe(5_800_000);
    expect(roundRetailVnd(4_321_000)).toBe(4_320_000);
  });
});