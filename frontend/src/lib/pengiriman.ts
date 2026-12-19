/** Label dan urutan tahapan pesanan / perjalanan paket (status Biteship). */

const LABEL_KIRIM: Record<string, string> = {
  confirmed: "Pesanan kurir dikonfirmasi",
  scheduled: "Penjemputan dijadwalkan",
  allocated: "Kurir ditugaskan",
  picking_up: "Kurir menuju lokasi penjemputan",
  picked: "Paket dijemput kurir",
  dropping_off: "Paket dalam perjalanan ke alamat tujuan",
  on_hold: "Pengiriman ditahan sementara",
  courier_not_found: "Kurir belum ditemukan",
  delivered: "Paket sudah diterima",
  rejected: "Paket ditolak penerima",
  return_in_transit: "Paket sedang dikembalikan ke pengirim",
  returned: "Paket dikembalikan ke pengirim",
  disposed: "Paket dimusnahkan",
  cancelled: "Pengiriman dibatalkan",
};

export function labelStatusKirim(kode: string): string {
  if (!kode) return "Status diperbarui";
  const label = LABEL_KIRIM[kode];
  if (label) return label;
  const teks = kode.replace(/_/g, " ");
  return teks.charAt(0).toUpperCase() + teks.slice(1);
}

export const TAHAPAN_PESANAN = [
  { kode: "menunggu_pembayaran", label: "Menunggu bayar" },
  { kode: "dibayar", label: "Dibayar" },
  { kode: "diproses", label: "Diproses" },
  { kode: "dikirim", label: "Dikirim" },
  { kode: "selesai", label: "Selesai" },
] as const;

/** Indeks tahap aktif di TAHAPAN_PESANAN; -1 untuk pesanan dibatalkan atau status tak dikenal. */
export function posisiTahapan(status: string): number {
  return TAHAPAN_PESANAN.findIndex((t) => t.kode === status);
}

interface Riwayat {
  waktu: string;
  status: string;
  keterangan: string;
}

/** Terbaru di atas. Waktu yang tak bisa dibaca dianggap paling lama; urutan asli dijaga untuk waktu sama. */
export function urutkanRiwayat<T extends Riwayat>(riwayat: T[]): T[] {
  const ms = (r: Riwayat) => {
    const t = Date.parse(r.waktu);
    return Number.isNaN(t) ? -Infinity : t;
  };
  return riwayat
    .map((r, i) => ({ r, i }))
    .sort((a, b) => ms(b.r) - ms(a.r) || b.i - a.i)
    .map((x) => x.r);
}
