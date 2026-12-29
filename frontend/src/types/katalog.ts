export type Teknik = "tulis" | "cap" | "kombinasi";
export type Warna = "indigo" | "soga" | "krem" | "hitam";
export type Ukuran = "S" | "M" | "L" | "XL" | "XXL" | "ALL";

export interface ProdukRingkas {
  id: number;
  slug: string;
  nama: string;
  kategori: { slug: string; nama: string; label_pendek: string };
  teknik: Teknik;
  teknik_label: string;
  label: string;
  deskripsi_singkat: string;
  harga: number;
  unggulan: boolean;
  motif: string | null;
  bentuk: string;
  warna_utama: Warna;
  foto_utama: string | null;
}

export interface Varian {
  id: number;
  warna: Warna;
  ukuran: Ukuran;
  sku: string;
  stok?: number;
  status_stok?: "Tersedia" | "Tinggal sedikit" | "Habis";
}
export interface UlasanProduk {
  id: number;
  nama: string;
  rating: number;
  teks: string;
  dibuat: string;
}
export interface FotoProduk {
  jenis: "depan" | "detail" | "belakang" | "model";
  url: string | null;
}
// Respons ProdukDetailTamuSerializer untuk pengunjung tanpa login.
export interface ProdukTamuDetail extends ProdukRingkas {
  deskripsi: string;
  foto: FotoProduk[];
}
export interface ProdukDetail extends ProdukRingkas {
  ulasan: UlasanProduk[];
  deskripsi: string;
  bahan_detail: string;
  perawatan: string;
  koleksi: string;
  perajin: string;
  cerita_judul: string;
  cerita_isi: string;
  rating: string;
  jumlah_ulasan: number;
  terjual: number;
  varian: Varian[];
  foto: FotoProduk[];
  tersedia: boolean;
  terkait: ProdukRingkas[];
}

export interface HasilKatalog {
  jumlah: number;
  halaman: number;
  per_halaman: number;
  total_halaman: number;
  dari: number;
  sampai: number;
  hasil: ProdukRingkas[];
  meta: { total_produk: number; total_perajin: number; harga_min: number; harga_maks: number };
}

export interface DataKategori {
  total: number;
  kategori: { slug: string; nama: string; label_pendek: string; jumlah: number }[];
}
