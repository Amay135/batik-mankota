export type ItemMenu = {
  /** Id kapabilitas di backend/apps/accounts/admin_scope.py; kosong bila halaman tanpa API terkunci. */
  id?: string;
  label: string;
  /** Kosong = belum tersedia; dirender nonaktif, bukan tautan ke halaman kosong. */
  href?: string;
};

export type GrupMenu = { judul: string; item: ItemMenu[] };

/** Sidebar dashboard admin: hanya fitur yang sudah ada, sisanya penanda "Segera". */
export const ADMIN_MENU: GrupMenu[] = [
  { judul: "Dashboard", item: [{ label: "Dashboard", href: "/dashboard" }] },
  {
    judul: "Manajemen",
    item: [
      { id: "ADM-33", label: "Pesanan", href: "/dashboard/pesanan" },
      { id: "ADM-10", label: "Produk", href: "/dashboard/produk" },
      { id: "ADM-12", label: "Inventaris", href: "/dashboard/inventaris" },
      { id: "ADM-15", label: "Ulasan", href: "/dashboard/ulasan" },
      { id: "ADM-16", label: "Panduan Ukuran", href: "/dashboard/panduan-ukuran" },
      { id: "ADM-21", label: "Pemasok", href: "/dashboard/supplier" },
      { id: "ADM-22", label: "Pengadaan", href: "/dashboard/pengadaan" },
      { id: "ADM-18", label: "Pelanggan", href: "/dashboard/pelanggan" },
    ],
  },
  {
    judul: "Bisnis",
    item: [
      { id: "ADM-24", label: "Keuangan", href: "/dashboard/keuangan" },
      { id: "ADM-23", label: "Pengeluaran", href: "/dashboard/pengeluaran" },
      { id: "ADM-17", label: "Laporan", href: "/dashboard/laporan" },
    ],
  },
  {
    judul: "Manajemen Karyawan",
    item: [{ id: "ADM-19", label: "Data Karyawan", href: "/dashboard/karyawan" }],
  },
  {
    judul: "Manajemen Absensi",
    item: [
      { id: "ADM-19", label: "Monitoring Absensi", href: "/dashboard/absensi" },
      { id: "ADM-19", label: "Rekap Absensi", href: "/dashboard/rekap-absensi" },
    ],
  },
  {
    judul: "Administrasi",
    item: [
      { id: "ADM-01", label: "Akun", href: "/dashboard/akun" },
      { id: "ADM-03", label: "Log Audit", href: "/dashboard/audit" },
      { id: "ADM-31", label: "Pengaturan", href: "/dashboard/pengaturan" },
    ],
  },
];

/** Tab halaman Inventaris; `id` = kapabilitas admin_scope.py yang dibuka tab tersebut. */
export const INVENTARIS_TABS = [
  { nilai: "stok", label: "Stok", id: "ADM-12" },
  { nilai: "mutasi", label: "Mutasi Stok", id: "ADM-12" },
  { nilai: "opname", label: "Opname", id: "ADM-13" },
  { nilai: "menipis", label: "Stok Menipis", id: "ADM-14" },
  { nilai: "label", label: "Label Barcode", id: "ADM-11" },
] as const;
