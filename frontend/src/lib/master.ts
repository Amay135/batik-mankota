/** Rapikan nama master: buang spasi tepi dan rangkap. Perbandingan nama case-insensitive. */
export function rapikanNama(nama: string): string {
  return nama.trim().replace(/\s+/g, " ");
}
