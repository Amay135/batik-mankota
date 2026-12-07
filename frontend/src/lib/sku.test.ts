import { describe, expect, it } from "vitest";

import { skuOtomatis } from "./sku";

describe("skuOtomatis", () => {
  it("memakai inisial nama, kode warna, dan ukuran", () => {
    expect(skuOtomatis("Kemeja Batik Jawa", "indigo", "M")).toBe("KBJ-IND-M");
    expect(skuOtomatis("Kemeja Batik Jawa", "soga", "L")).toBe("KBJ-SGA-L");
  });

  it("membersihkan spasi, tanda baca, dan huruf kecil", () => {
    expect(skuOtomatis("  blus  &  rok! ", "krem", "ALL")).toBe("BR-KRM-ALL");
  });

  it("tetap menghasilkan SKU saat nama kosong", () => {
    expect(skuOtomatis("", "hitam", "XL")).toBe("PRD-HTM-XL");
  });
});
