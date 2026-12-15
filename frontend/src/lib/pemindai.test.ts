import { describe, expect, it } from "vitest";

import { ekstrakTokenScan } from "./pemindai";

describe("ekstrakTokenScan", () => {
  it("mengembalikan barcode mentah tanpa spasi", () => {
    expect(ekstrakTokenScan(" 1234567890 ")).toBe("1234567890");
    expect(ekstrakTokenScan("PARANG-M")).toBe("PARANG-M");
  });

  it("mengambil token dari URL QR lama", () => {
    expect(ekstrakTokenScan("https://mankota.id/q/abc123")).toBe("abc123");
    expect(ekstrakTokenScan("https://mankota.id/q/abc123/?sumber=qr")).toBe("abc123");
  });

  it("mengembalikan string kosong untuk input kosong", () => {
    expect(ekstrakTokenScan("   ")).toBe("");
  });
});
