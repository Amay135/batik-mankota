export const BERAT_DEFAULT_GRAM = 500;

/** Berat dalam gram: kosong = default backend; selain itu harus bilangan bulat positif. */
export function beratGram(nilai: string): number | null {
  const teks = nilai.trim();
  if (!teks) return BERAT_DEFAULT_GRAM;
  const angka = Number(teks);
  return Number.isInteger(angka) && angka >= 1 ? angka : null;
}
