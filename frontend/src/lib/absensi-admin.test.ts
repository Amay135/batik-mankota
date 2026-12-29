import { describe, expect, it } from "vitest";

import { jamInput, keIso, rentangRekap } from "./absensi-admin";

const KOSONG = { tanggal: "", bulan: "", dari: "", sampai: "" };

describe("rentangRekap", () => {
  it("harian memakai tanggal yang sama", () => {
    expect(rentangRekap("harian", { ...KOSONG, tanggal: "2026-12-19" })).toEqual({
      dari: "2026-12-19",
      sampai: "2026-12-19",
    });
    expect(rentangRekap("harian", KOSONG)).toBeNull();
  });

  it("mingguan dari Senin sampai Minggu", () => {
    // 2026-12-19 = Sabtu.
    expect(
      rentangRekap("mingguan", { ...KOSONG, tanggal: "2026-12-19" }),
    ).toEqual({ dari: "2026-12-14", sampai: "2026-12-20" });
    expect(
      rentangRekap("mingguan", { ...KOSONG, tanggal: "2026-12-14" }),
    ).toEqual({ dari: "2026-12-14", sampai: "2026-12-20" });
  });

  it("bulanan memperhitungkan jumlah hari dan kabisat", () => {
    expect(rentangRekap("bulanan", { ...KOSONG, bulan: "2026-02" })).toEqual({
      dari: "2026-02-01",
      sampai: "2026-02-28",
    });
    expect(rentangRekap("bulanan", { ...KOSONG, bulan: "2028-02" })).toEqual({
      dari: "2028-02-01",
      sampai: "2028-02-29",
    });
    expect(rentangRekap("bulanan", { ...KOSONG, bulan: "2026-12" })).toEqual({
      dari: "2026-12-01",
      sampai: "2026-12-31",
    });
    expect(rentangRekap("bulanan", { ...KOSONG, bulan: "2026-13" })).toBeNull();
    expect(rentangRekap("bulanan", { ...KOSONG, bulan: "12-2026" })).toBeNull();
  });

  it("rentang tanggal harus lengkap dan berurutan", () => {
    expect(
      rentangRekap("rentang", {
        ...KOSONG,
        dari: "2026-12-01",
        sampai: "2026-12-15",
      }),
    ).toEqual({ dari: "2026-12-01", sampai: "2026-12-15" });
    expect(
      rentangRekap("rentang", { ...KOSONG, dari: "2026-12-15", sampai: "2026-12-01" }),
    ).toBeNull();
    expect(rentangRekap("rentang", { ...KOSONG, dari: "2026-12-01" })).toBeNull();
  });
});

describe("jamInput dan keIso", () => {
  it("mengubah ISO UTC ke jam WIB dan kembali ke ISO WIB", () => {
    expect(jamInput("2026-12-19T01:30:00Z")).toBe("08:30");
    expect(keIso("2026-12-19", "08:30")).toBe("2026-12-19T08:30:00+07:00");
    expect(keIso("2026-12-19", "")).toBeNull();
  });
});
