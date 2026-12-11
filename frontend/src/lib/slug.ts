/** Slug URL dari nama produk; cermin slugify backend untuk pratinjau di form. */
export function slugOtomatis(nama: string): string {
  return (
    nama
      .normalize("NFKD")
      .replace(/[̀-ͯ]/g, "")
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, "-")
      .replace(/^-+|-+$/g, "")
      .slice(0, 160) || "produk"
  );
}
