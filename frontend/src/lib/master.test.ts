import { describe, expect, it } from "vitest";

import { rapikanNama } from "./master";

describe("rapikanNama", () => {
  it("membuang spasi tepi dan rangkap", () => {
    expect(rapikanNama("  sarung  ")).toBe("sarung");
    expect(rapikanNama("Batik   Pria")).toBe("Batik Pria");
  });

  it("tidak mengubah kapitalisasi", () => {
    expect(rapikanNama("Sarung")).toBe("Sarung");
  });
});
