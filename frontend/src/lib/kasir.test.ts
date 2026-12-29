import { describe, expect, it } from "vitest";

import { ApiError } from "./api";
import {
  buatKunciIdempotensi,
  pesanGalatKasir,
  varianDariKatalog,
  varianDariScan,
} from "./kasir";
import type { ProdukKasir, VarianScan } from "@/types/skema";

describe("pemetaan varian kasir", () => {
  it("memakai harga & stok dari produk/varian backend", () => {
    const produk = {
      id: 1,
      slug: "kemeja-parang",
      nama: "Kemeja Parang",
      kategori: { slug: "pria", nama: "Pria" },
      harga: 365000,
      foto_utama: "/media/a.jpg",
      stok_total: 8,
      varian: [
        {
          id: 11,
          warna: "indigo",
          warna_label: "Indigo",
          ukuran: "M",
          ukuran_label: "M",
          sku: "KP-ID-M",
          barcode: "1111111111",
          stok: 8,
        },
      ],
    } satisfies ProdukKasir;

    expect(varianDariKatalog(produk, produk.varian[0])).toEqual({
      varianId: 11,
      produkId: 1,
      nama: "Kemeja Parang",
      foto: "/media/a.jpg",
      warna: "indigo",
      warnaLabel: "Indigo",
      ukuran: "M",
      ukuranLabel: "M",
      sku: "KP-ID-M",
      harga: 365000,
      stok: 8,
    });
  });

  it("memetakan hasil scan barcode ke varian jual", () => {
    const scan = {
      id: 11,
      nama: "Kemeja Parang",
      sku: "KP-ID-M",
      barcode: "1111111111",
      warna: "Indigo",
      ukuran: "M",
      harga: 365000,
      stok: 8,
    } satisfies VarianScan;
    expect(varianDariScan(scan)).toMatchObject({
      varianId: 11,
      warnaLabel: "Indigo",
      ukuranLabel: "M",
      harga: 365000,
      stok: 8,
    });
  });
});

describe("galat & idempotensi kasir", () => {
  it("menampilkan pesan dari backend", () => {
    const err = new ApiError(409, {
      code: "INSUFFICIENT_STOCK",
      message: "Stok Kemeja Parang tidak mencukupi.",
    });
    expect(pesanGalatKasir(err, "cadangan")).toBe(
      "Stok Kemeja Parang tidak mencukupi.",
    );
    expect(pesanGalatKasir(new Error("jaringan"), "cadangan")).toBe("cadangan");
  });

  it("membuat kunci idempotensi unik yang tidak kosong", () => {
    const a = buatKunciIdempotensi();
    const b = buatKunciIdempotensi();
    expect(a.length).toBeGreaterThan(8);
    expect(a).not.toBe(b);
  });
});
