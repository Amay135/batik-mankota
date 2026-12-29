/** Pilihan periode laporan; nilai dikirim apa adanya ke API `periode`. */
export const OPSI_PERIODE = [
  { nilai: "hari-ini", label: "Hari ini" },
  { nilai: "7-hari", label: "7 hari terakhir" },
  { nilai: "30-hari", label: "30 hari terakhir" },
  { nilai: "bulan-ini", label: "Bulan ini" },
  { nilai: "bulan-lalu", label: "Bulan sebelumnya" },
  { nilai: "tahun-ini", label: "Tahun ini" },
  { nilai: "custom", label: "Rentang tanggal" },
] as const;

/** Query string filter periode, atau null bila rentang custom belum lengkap. */
export function queryPeriode(
  periode: string,
  dari: string,
  sampai: string,
): string | null {
  if (periode === "custom" && (!dari || !sampai)) return null;
  const params = new URLSearchParams({ periode });
  if (periode === "custom") {
    params.set("dari", dari);
    params.set("sampai", sampai);
  }
  return params.toString();
}

/** Persen dari DecimalField backend (string "54.17") ke format Indonesia. */
export function persenDecimal(nilai: string | null): string {
  if (nilai === null) return "-";
  const [bulat, pecahan] = nilai.split(".");
  const angka = Number(bulat).toLocaleString("id-ID");
  return pecahan ? `${angka},${pecahan}%` : `${angka}%`;
}
