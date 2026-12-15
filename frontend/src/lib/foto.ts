export const MAKS_FOTO = 10;
export const BATAS_FOTO_BYTE = 5 * 1024 * 1024;
export const TIPE_FOTO = ["image/jpeg", "image/png", "image/webp"];

/** Validasi cepat di klien; backend tetap memeriksa isi file dengan Pillow. */
export function galatFoto(file: File): string | null {
  if (!TIPE_FOTO.includes(file.type)) {
    return `${file.name}: format harus JPG, PNG, atau WebP.`;
  }
  if (file.size > BATAS_FOTO_BYTE) {
    return `${file.name}: ukuran maksimal 5 MB.`;
  }
  return null;
}
