import type { components } from "./api";

type Skema = components["schemas"];
export type Pengguna = Skema["User"];
export type BarisAudit = Skema["AuditLog"];
export type HalamanAudit = Skema["PaginatedAuditLogList"];
export type Role = Skema["RoleEnum"];

// Endpoint akun hanya mengembalikan staff; skema model memuat "user".
export type Akun = Omit<Skema["AkunAdmin"], "role"> & { role: Exclude<Role, "user"> };
export type AkunBaru = Skema["BuatAkun"];
export type UbahAkun = Skema["PatchedUbahAkun"];
export type Setup2fa = Skema["Setup2fa"];
export type HasilVerifikasi2fa = Skema["HasilVerifikasi2fa"];

export type AlamatTersimpan = Skema["AlamatTersimpan"];
export type AlamatBaru = Omit<AlamatTersimpan, "id" | "utama"> & { utama?: boolean };
export type OpsiPengiriman = Skema["OpsiPengiriman"];
export type Lacak = Skema["Lacak"];
export type Snap = Skema["Snap"];
export type TujuanKeranjang = Skema["TujuanKeranjang"];

// Fase 1: katalog, stok, ulasan, panduan ukuran.
export type KategoriAdmin = Skema["KategoriAdmin"];
export type PatchedKategoriAdmin = Skema["PatchedKategoriAdmin"];
export type MotifAdmin = Skema["MotifAdmin"];
export type PatchedMotifAdmin = Skema["PatchedMotifAdmin"];
export type AtributAdmin = Skema["AtributAdmin"];
export type ProdukAdmin = Skema["ProdukAdmin"];
export type PatchedProdukAdmin = Skema["PatchedProdukAdmin"];
export type VarianAdmin = Skema["VarianAdmin"];
export type PatchedVarianAdmin = Skema["PatchedVarianAdmin"];
export type FotoAdmin = Skema["FotoAdmin"];
export type UlasanAdmin = Skema["UlasanAdmin"];
export type PanduanUkuranAdmin = Skema["PanduanUkuranAdmin"];
export type LabelCetak = Skema["LabelCetak"];
export type LabelCetakUkuran = Skema["LabelCetakUkuranEnum"];
export type VarianScan = Skema["VarianScan"];
export type Stok = Skema["Stok"];
export type HalamanStok = Skema["PaginatedStokList"];
export type Mutasi = Skema["Mutasi"];
export type HalamanMutasi = Skema["PaginatedMutasiList"];
export type Penyesuaian = Skema["Penyesuaian"];
export type BuatOpname = Skema["BuatOpname"];
export type Opname = Skema["Opname"];
export type OpnameItem = Skema["OpnameItem"];
export type OpnameRingkas = Skema["OpnameRingkas"];
export type HalamanOpname = Skema["PaginatedOpnameRingkasList"];

// Fase 2: ringkasan dashboard admin.
export type RingkasanDasbor = Skema["RingkasanDasbor"];
export type AktivitasDasbor = Skema["AktivitasDasbor"];

// Fase 3: pelanggan & riwayat pembelian (tanpa member/poin).
export type Pelanggan = Skema["Pelanggan"];
export type PelangganDetail = Skema["PelangganDetail"];
export type StatistikPelanggan = Skema["StatistikPelanggan"];
export type HalamanPelanggan = Skema["PaginatedPelangganList"];
export type RiwayatPesananPelanggan = Skema["PesananPelanggan"];
export type HalamanRiwayatPesanan = Skema["PaginatedPesananPelangganList"];
export type RingkasanPelanggan = Skema["RingkasanPelanggan"];

// Fase 4: laporan admin (read-only).
export type LaporanPenjualan = Skema["LaporanPenjualan"];
export type TitikGrafikPenjualan = Skema["GrafikPenjualan"];
export type ProdukTerlaris = Skema["ProdukTerlaris"];
export type HalamanProdukTerlaris = Skema["HalamanProdukTerlaris"];
export type NilaiStok = Skema["NilaiStok"];
export type RingkasanNilaiStok = Skema["RingkasanNilaiStok"];
export type HalamanNilaiStok = Skema["HalamanNilaiStok"];
export type StokMenipis = Skema["StokMenipis"];
export type HalamanStokMenipis = Skema["HalamanStokMenipis"];

// Fase 5: pengaturan toko (profil, operasional, info read-only).
export type Pengaturan = Skema["Pengaturan"];
export type PengaturanPublik = Skema["PengaturanPublik"];
export type HariOperasional = Skema["HariOperasionalEnum"];

export type Galat = Skema["Galat"];

// Kasir: karyawan dan absensi.
export type Karyawan = Skema["Karyawan"];
export type Absensi = Skema["Absensi"];
export type ShiftApi = Skema["Shift"];

// Tahap 7: pengadaan, pemasok, pengeluaran, keuangan.
export type Pemasok = Skema["Pemasok"];
export type PatchedPemasok = Skema["PatchedPemasok"];
export type HalamanPemasok = Skema["HalamanPemasok"];

export type Pengadaan = Skema["PesananRingkas"];
export type PengadaanDetail = Skema["PesananDetail"];
export type HalamanPengadaan = Skema["HalamanPesanan"];
export type ItemPengadaan = Skema["ItemPengadaan"];
export type BuatPengadaan = Skema["BuatPengadaan"];
export type PatchedUbahPengadaan = Skema["PatchedUbahPesanan"];
export type TerimaBarang = Skema["TerimaBarang"];
export type Penerimaan = Skema["Penerimaan"];
export type HalamanPenerimaan = Skema["HalamanPenerimaan"];
export type StatusPengadaan = Skema["PurchaseOrderStatusEnum"];

export type Pengeluaran = Skema["PengeluaranKeuangan"];
export type HalamanPengeluaran = Skema["HalamanPengeluaran"];
export type BuatPengeluaran = Skema["BuatPengeluaran"];
export type PatchedUbahPengeluaran = Skema["PatchedUbahPengeluaran"];
export type KategoriPengeluaran = Skema["ExpenseKategoriEnum"];
export type MetodePengeluaran = Skema["ExpenseMetodeEnum"];
export type StatusPengeluaran = Skema["ExpenseStatusEnum"];

export type RingkasanKeuangan = Skema["RingkasanKeuangan"];
export type GrafikKeuangan = Skema["GrafikKeuangan"];

export type BarisPengadaan = Skema["BarisPengadaan"];
export type HalamanPengadaanLaporan = Skema["HalamanPengadaan"];
export type BarisSupplier = Skema["BarisSupplier"];
export type HalamanSupplier = Skema["HalamanSupplier"];
export type BarisPengeluaran = Skema["BarisPengeluaran"];
export type HalamanPengeluaranLaporan = Skema["HalamanPengeluaranLaporan"];
