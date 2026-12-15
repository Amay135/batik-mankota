import type { Transaksi } from "@/components/kasir/riwayat-context";

export type Pengeluaran = {
  id: string;
  waktu: string; // ISO
  jumlah: number; // Rupiah bulat, diambil dari laci kas
  keterangan: string;
};

export type Shift = {
  id: string;
  pemegang: string;
  saldoAwal: number; // uang kembalian di laci, Rupiah bulat
  dibuka: string; // ISO
  ditutup: string | null; // null = shift masih aktif
  // Opsional karena shift lama belum menyimpannya.
  pengeluaran?: Pengeluaran[];
  uangAktual?: number; // hasil hitung fisik saat tutup shift
};

export type StatusShift = "Aktif" | "Sesuai" | "Lebih" | "Kurang" | "Belum dihitung";

export type BarisPembukuan = Shift & {
  transaksi: Transaksi[];
  tunai: number;
  qris: number;
  debit: number;
  totalPenjualan: number;
  totalPengeluaran: number;
  saldoSistem: number;
  selisih: number | null; // null = uang fisik belum dihitung
  status: StatusShift;
};
