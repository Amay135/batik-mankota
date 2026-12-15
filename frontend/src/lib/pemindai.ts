/** Ambil token dari hasil scanner: URL /q/<token> atau nilai mentah (barcode/SKU). */
export function ekstrakTokenScan(teks: string): string {
  const nilai = teks.trim();
  if (!nilai) return "";
  const cocok = nilai.match(/\/q\/([^/?#\s]+)/);
  return cocok ? cocok[1] : nilai;
}
