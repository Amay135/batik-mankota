export type FilterProduk = {
  q: string;
  kategori: string;
  jenis: string;
  motif: string;
  aktif: string;
};

/** Filter klien untuk tabel produk admin (endpoint kelola tidak punya parameter filter). */
export function saringProduk<
  T extends {
    nama: string;
    kategori: number;
    jenis?: string | null;
    motif?: string | null;
    aktif?: boolean;
  },
>(daftar: T[], f: FilterProduk): T[] {
  const q = f.q.trim().toLowerCase();
  return daftar.filter(
    (p) =>
      (!q || p.nama.toLowerCase().includes(q)) &&
      (!f.kategori || String(p.kategori) === f.kategori) &&
      (!f.jenis || (p.jenis ?? "batik") === f.jenis) &&
      (!f.motif || p.motif === f.motif) &&
      (f.aktif === "" || String(p.aktif ?? true) === f.aktif),
  );
}
