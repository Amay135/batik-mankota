import { describe, expect, it } from "vitest";

import { OPSI_PERIODE, persenDecimal, queryPeriode } from "./laporan";

describe("queryPeriode", () => {
  it("mengirim periode bawaan tanpa tanggal", () => {
    expect(queryPeriode("30-hari", "", "")).toBe("periode=30-hari");
  });

  it("menyertakan dari dan sampai untuk rentang custom", () => {
    expect(queryPeriode("custom", "2026-11-01", "2026-11-28")).toBe(
      "periode=custom&dari=2026-11-01&sampai=2026-11-28",
    );
  });

  it("menolak rentang custom yang belum lengkap", () => {
    expect(queryPeriode("custom", "2026-11-01", "")).toBeNull();
    expect(queryPeriode("custom", "", "2026-11-28")).toBeNull();
  });

  it("menyediakan semua periode yang didukung backend", () => {
    expect(OPSI_PERIODE.map((o) => o.nilai)).toEqual([
      "hari-ini",
      "7-hari",
      "30-hari",
      "bulan-ini",
      "bulan-lalu",
      "tahun-ini",
      "custom",
    ]);
  });
});

describe("persenDecimal", () => {
  it("menampilkan margin Desimal dengan koma Indonesia", () => {
    expect(persenDecimal("54.17")).toBe("54,17%");
    expect(persenDecimal("-10.00")).toBe("-10,00%");
    expect(persenDecimal("40")).toBe("40%");
    expect(persenDecimal(null)).toBe("-");
  });
});
