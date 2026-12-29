import { describe, expect, it } from "vitest";

import { BERAT_DEFAULT_GRAM, beratGram } from "./produk";

describe("beratGram", () => {
  it("memakai default backend bila kosong", () => {
    expect(beratGram("")).toBe(BERAT_DEFAULT_GRAM);
    expect(beratGram("   ")).toBe(500);
  });

  it("menerima bilangan bulat positif", () => {
    expect(beratGram("750")).toBe(750);
    expect(beratGram("1")).toBe(1);
  });

  it("menolak nol, negatif, desimal, dan bukan angka", () => {
    expect(beratGram("0")).toBeNull();
    expect(beratGram("-5")).toBeNull();
    expect(beratGram("12.5")).toBeNull();
    expect(beratGram("abc")).toBeNull();
  });
});
