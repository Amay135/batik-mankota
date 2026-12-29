"use client";

import type {
  BuatTransaksiPos,
  HalamanProdukKasir,
  HalamanTransaksiPos,
  Pelanggan,
  ProdukKasir,
  Struk,
  TransaksiPos,
  VarianKasir,
  VarianScan,
} from "@/types/skema";

import { ApiError, api, pesanGalat } from "./api";

export const METODE_BAYAR = [
  { nilai: "tunai", label: "Tunai" },
  { nilai: "qris", label: "QRIS" },
  { nilai: "transfer_bank", label: "Transfer Bank" },
] as const;
export type MetodeBayarPos = (typeof METODE_BAYAR)[number]["nilai"];

/** Satu varian yang siap dijual di keranjang; harga & stok berasal dari backend. */
export type VarianJual = {
  varianId: number;
  produkId: number | null;
  nama: string;
  foto: string | null;
  warna: string;
  warnaLabel: string;
  ukuran: string;
  ukuranLabel: string;
  sku: string;
  harga: number;
  stok: number;
};

export type BarisKeranjang = VarianJual & { qty: number };

export function varianDariKatalog(
  produk: ProdukKasir,
  varian: VarianKasir,
): VarianJual {
  return {
    varianId: varian.id,
    produkId: produk.id,
    nama: produk.nama,
    foto: produk.foto_utama,
    warna: varian.warna,
    warnaLabel: varian.warna_label,
    ukuran: varian.ukuran,
    ukuranLabel: varian.ukuran_label,
    sku: varian.sku,
    harga: produk.harga,
    stok: varian.stok,
  };
}

export function varianDariScan(varian: VarianScan): VarianJual {
  return {
    varianId: varian.id,
    produkId: null,
    nama: varian.nama,
    foto: null,
    warna: "",
    warnaLabel: varian.warna,
    ukuran: "",
    ukuranLabel: varian.ukuran,
    sku: varian.sku,
    harga: varian.harga,
    stok: varian.stok,
  };
}

export async function ambilProdukKasir(
  params: URLSearchParams,
): Promise<HalamanProdukKasir> {
  return api<HalamanProdukKasir>(`/kasir/produk/?${params}`);
}

export async function ambilTransaksiPos(
  params: URLSearchParams,
): Promise<HalamanTransaksiPos> {
  return api<HalamanTransaksiPos>(`/kasir/transaksi/?${params}`);
}

export async function ambilStruk(nomor: string): Promise<Struk> {
  return api<Struk>(
    `/kasir/transaksi/${encodeURIComponent(nomor)}/struk/`,
  );
}

export async function kirimTransaksiPos(
  body: BuatTransaksiPos,
  idempotencyKey: string,
): Promise<TransaksiPos> {
  return api<TransaksiPos>("/kasir/transaksi/", {
    method: "POST",
    body,
    headers: { "Idempotency-Key": idempotencyKey },
  });
}

export async function cariPelanggan(q: string): Promise<Pelanggan[]> {
  const data = await api<{ results: Pelanggan[] }>(
    `/pelanggan/?per_halaman=10&q=${encodeURIComponent(q)}`,
  );
  return data.results;
}

export async function buatPelanggan(data: {
  nama: string;
  telepon: string;
  email: string;
  alamat: string;
}): Promise<Pelanggan> {
  return api<Pelanggan>("/pelanggan/", { method: "POST", body: data });
}

export function pesanGalatKasir(err: unknown, cadangan: string): string {
  if (err instanceof ApiError) return pesanGalat(err.data) || cadangan;
  return cadangan;
}

/** Idempotency-Key acak; dipakai ulang saat retry payload yang sama. */
export function buatKunciIdempotensi(): string {
  if (typeof crypto !== "undefined" && "randomUUID" in crypto) {
    return crypto.randomUUID();
  }
  return `${Date.now()}-${Math.random().toString(36).slice(2)}`;
}
