export type Pengeluaran = {
  id: string;
  waktu: string; // ISO
  jumlah: number; // Rupiah bulat, diambil dari laci kas
  keterangan: string;
};

/** Rekap shift: semua angka total dihitung backend, frontend hanya menampilkan. */
export type Shift = {
  id: string;
  pemegang: string;
  saldoAwal: number; // uang kembalian di laci, Rupiah bulat
  dibuka: string; // ISO
  ditutup: string | null; // null = shift masih aktif
  pengeluaran: Pengeluaran[];
  uangAktual?: number; // hasil hitung fisik saat tutup shift
  jumlahTransaksi: number;
  tunai: number;
  qris: number;
  transfer: number;
  totalPenjualan: number;
  totalPengeluaran: number;
  kasSeharusnya: number;
  selisih: number | null; // null = uang fisik belum dihitung
};

export type StatusShift = "Aktif" | "Sesuai" | "Lebih" | "Kurang" | "Belum dihitung";

export type BarisPembukuan = Shift & {
  status: StatusShift;
};
