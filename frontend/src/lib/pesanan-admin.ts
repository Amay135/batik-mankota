/** Opsi filter dan pembentuk query daftar pesanan marketplace admin (sumber: orders.Status). */

export const STATUS_PESANAN = [
  { nilai: "menunggu_pembayaran", label: "Menunggu pembayaran" },
  { nilai: "dibayar", label: "Sudah dibayar" },
  { nilai: "diproses", label: "Sedang diproses" },
  { nilai: "dikirim", label: "Dalam pengiriman" },
  { nilai: "selesai", label: "Selesai" },
  { nilai: "dibatalkan", label: "Dibatalkan" },
] as const;

export const STATUS_BAYAR = [
  { nilai: "menunggu", label: "Menunggu pembayaran" },
  { nilai: "lunas", label: "Lunas" },
  { nilai: "batal", label: "Dibatalkan" },
] as const;

export const STATUS_REFUND = [
  { nilai: "perlu", label: "Perlu ditangani" },
  { nilai: "selesai", label: "Sudah ditangani" },
] as const;

export type FilterPesananAdmin = {
  q: string;
  status: string;
  status_bayar: string;
  status_refund: string;
  dari: string;
  sampai: string;
};

export const FILTER_PESANAN_KOSONG: FilterPesananAdmin = {
  q: "",
  status: "",
  status_bayar: "",
  status_refund: "",
  dari: "",
  sampai: "",
};

export function paramsPesananAdmin(
  filter: FilterPesananAdmin,
  halaman = 1,
): URLSearchParams {
  const params = new URLSearchParams({ page: String(halaman) });
  const q = filter.q.trim();
  if (q) params.set("q", q);
  if (filter.status) params.set("status", filter.status);
  if (filter.status_bayar) params.set("status_bayar", filter.status_bayar);
  if (filter.status_refund) params.set("status_refund", filter.status_refund);
  if (filter.dari) params.set("dari", filter.dari);
  if (filter.sampai) params.set("sampai", filter.sampai);
  return params;
}

export function kelasStatusPesanan(status: string): string {
  if (status === "selesai") return "border-emerald-200 bg-emerald-50 text-emerald-800";
  if (status === "dibatalkan") return "border-rose-200 bg-rose-50 text-rose-800";
  if (status === "dikirim") return "border-sky-200 bg-sky-50 text-sky-800";
  if (status === "diproses" || status === "dibayar")
    return "border-amber-200 bg-amber-50 text-amber-800";
  return "border-dash-border bg-dash-bg-alt text-dash-text-muted";
}
