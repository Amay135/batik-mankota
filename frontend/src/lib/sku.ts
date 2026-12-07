const KODE_WARNA: Record<string, string> = {
  indigo: "IND",
  soga: "SGA",
  krem: "KRM",
  hitam: "HTM",
};

export const PANJANG_SKU = 40;

/** Cermin generator backend: inisial nama produk + kode warna + ukuran. */
export function skuOtomatis(nama: string, warna: string, ukuran: string): string {
  const bersih = nama.normalize("NFKD").replace(/[̀-ͯ]/g, "");
  const kata = bersih.match(/[A-Za-z0-9]+/g) ?? [];
  const inisial = (kata.map((k) => k[0]).join("") || "PRD").toUpperCase().slice(0, 8);
  const kodeWarna = KODE_WARNA[warna] ?? warna.slice(0, 3).toUpperCase();
  return `${inisial}-${kodeWarna}-${ukuran}`.toUpperCase().slice(0, PANJANG_SKU);
}
