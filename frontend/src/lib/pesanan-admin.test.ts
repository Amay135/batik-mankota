import { describe, expect, it } from "vitest";

import {
  FILTER_PESANAN_KOSONG,
  STATUS_BAYAR,
  STATUS_PESANAN,
  STATUS_REFUND,
  kelasStatusPesanan,
  paramsPesananAdmin,
} from "./pesanan-admin";

describe("paramsPesananAdmin", () => {
  it("hanya mengirim parameter yang terisi", () => {
    const params = paramsPesananAdmin(FILTER_PESANAN_KOSONG);
    expect(params.toString()).toBe("page=1");
  });

  it("memangkas pencarian dan menyertakan filter lain", () => {
    const params = paramsPesananAdmin(
      {
        q: "  Rina  ",
        status: "dibayar",
        status_bayar: "lunas",
        status_refund: "perlu",
        dari: "2026-12-01",
        sampai: "2026-12-31",
      },
      3,
    );
    expect(Object.fromEntries(params.entries())).toEqual({
      page: "3",
      q: "Rina",
      status: "dibayar",
      status_bayar: "lunas",
      status_refund: "perlu",
      dari: "2026-12-01",
      sampai: "2026-12-31",
    });
  });
});

describe("opsi filter", () => {
  it("mencakup seluruh status pesanan backend", () => {
    expect(STATUS_PESANAN.map((s) => s.nilai)).toEqual([
      "menunggu_pembayaran",
      "dibayar",
      "diproses",
      "dikirim",
      "selesai",
      "dibatalkan",
    ]);
    expect(STATUS_BAYAR.map((s) => s.nilai)).toEqual(["menunggu", "lunas", "batal"]);
    expect(STATUS_REFUND.map((s) => s.nilai)).toEqual(["perlu", "selesai"]);
  });

  it("memberi kelas badge berbeda untuk status selesai dan dibatalkan", () => {
    expect(kelasStatusPesanan("selesai")).not.toBe(kelasStatusPesanan("dibatalkan"));
    expect(kelasStatusPesanan("menunggu_pembayaran")).toContain("dash-border");
  });
});
