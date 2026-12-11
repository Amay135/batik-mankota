import { describe, expect, it } from "vitest";

import { slugOtomatis } from "./slug";

describe("slugOtomatis", () => {
  it("membuat slug dari nama", () => {
    expect(slugOtomatis("Kemeja Batik Parang Pria")).toBe("kemeja-batik-parang-pria");
  });

  it("membersihkan spasi, tanda baca, dan aksen", () => {
    expect(slugOtomatis("  Blus  &  Rok! ")).toBe("blus-rok");
    expect(slugOtomatis("Batik Café")).toBe("batik-cafe");
  });

  it("memakai fallback saat nama tidak menghasilkan huruf/angka", () => {
    expect(slugOtomatis("!!!")).toBe("produk");
  });
});
