import type {
  KategoriPengeluaran,
  MetodePengeluaran,
  StatusPengeluaran,
} from "@/types/skema";

/** Label sama dengan TextChoices backend; nilai dikirim apa adanya. */
export const STATUS_PENGADAAN = [
  { nilai: "draft", label: "Draf" },
  { nilai: "diajukan", label: "Diajukan" },
  { nilai: "diterima_sebagian", label: "Diterima sebagian" },
  { nilai: "ditutup", label: "Ditutup (sisa dibatalkan)" },
  { nilai: "selesai", label: "Selesai" },
  { nilai: "dibatalkan", label: "Dibatalkan" },
] as const;

export const KATEGORI_PENGELUARAN: { nilai: KategoriPengeluaran; label: string }[] = [
  { nilai: "perlengkapan", label: "Pembelian perlengkapan" },
  { nilai: "operasional", label: "Operasional toko" },
  { nilai: "transportasi", label: "Transportasi" },
  { nilai: "pengemasan", label: "Pengemasan" },
  { nilai: "listrik_air", label: "Listrik dan air" },
  { nilai: "internet", label: "Internet" },
  { nilai: "pemeliharaan", label: "Pemeliharaan" },
  { nilai: "lainnya", label: "Lainnya" },
];

export const METODE_PENGELUARAN: { nilai: MetodePengeluaran; label: string }[] = [
  { nilai: "tunai", label: "Tunai" },
  { nilai: "transfer", label: "Transfer bank" },
  { nilai: "qris", label: "QRIS" },
  { nilai: "lainnya", label: "Lainnya" },
];

export const STATUS_PENGELUARAN: { nilai: StatusPengeluaran; label: string }[] = [
  { nilai: "draft", label: "Draf" },
  { nilai: "dikonfirmasi", label: "Dikonfirmasi" },
];
