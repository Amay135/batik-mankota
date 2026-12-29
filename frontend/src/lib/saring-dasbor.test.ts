import { describe, expect, it } from "vitest";

import { saringProduk } from "./saring-dasbor";

const produk = [
  { id: 1, nama: "Batik Parang", kategori: 1, jenis: "batik", motif: "parang", aktif: true },
  { id: 2, nama: "Batik Sogan", kategori: 1, jenis: "batik", motif: "sogan", aktif: true },
  { id: 3, nama: "Kemeja Kawung", kategori: 2, jenis: "non-batik", motif: "kawung", aktif: false },
];

describe("saringProduk", () => {
  const kosong = { q: "", kategori: "", jenis: "", motif: "", aktif: "" };

  it("mengembalikan semua saat filter kosong", () => {
    expect(saringProduk(produk, kosong)).toHaveLength(3);
  });

  it("mencari nama tanpa peduli huruf besar/kecil dan spasi tepi", () => {
    expect(saringProduk(produk, { ...kosong, q: "  parang " }).map((p) => p.id)).toEqual([1]);
  });

  it("menyaring kategori, jenis, motif, dan status terbit", () => {
    expect(saringProduk(produk, { ...kosong, kategori: "1" }).map((p) => p.id)).toEqual([1, 2]);
    expect(saringProduk(produk, { ...kosong, jenis: "non-batik" }).map((p) => p.id)).toEqual([3]);
    expect(saringProduk(produk, { ...kosong, motif: "kawung" }).map((p) => p.id)).toEqual([3]);
    expect(saringProduk(produk, { ...kosong, aktif: "false" }).map((p) => p.id)).toEqual([3]);
  });

  it("menganggap aktif yang tidak diisi sebagai terbit", () => {
    const tanpaAktif = [{ ...produk[0], aktif: undefined }];
    expect(saringProduk(tanpaAktif, { ...kosong, aktif: "true" })).toHaveLength(1);
  });

  it("menganggap jenis yang tidak diisi sebagai batik", () => {
    const tanpaJenis = [{ ...produk[0], jenis: undefined }];
    expect(saringProduk(tanpaJenis, { ...kosong, jenis: "batik" })).toHaveLength(1);
    expect(saringProduk(tanpaJenis, { ...kosong, jenis: "non-batik" })).toHaveLength(0);
  });
});
