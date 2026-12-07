import { describe, expect, it } from "vitest";

import { BATAS_FOTO_BYTE, galatFoto } from "./foto";

function berkas(nama: string, type: string, size: number) {
  return { name: nama, type, size } as File;
}

describe("galatFoto", () => {
  it("menerima JPEG, PNG, dan WebP di bawah batas", () => {
    expect(galatFoto(berkas("a.jpg", "image/jpeg", 1024))).toBeNull();
    expect(galatFoto(berkas("a.png", "image/png", 1024))).toBeNull();
    expect(galatFoto(berkas("a.webp", "image/webp", 1024))).toBeNull();
  });

  it("menolak format lain", () => {
    expect(galatFoto(berkas("a.gif", "image/gif", 1024))).toContain("format");
  });

  it("menolak file di atas 5 MB", () => {
    expect(galatFoto(berkas("a.jpg", "image/jpeg", BATAS_FOTO_BYTE + 1))).toContain(
      "5 MB",
    );
  });
});
