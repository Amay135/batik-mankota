import { describe, expect, it } from "vitest";

import { ambilPengaturanPublik } from "./pengaturan-publik";

const DATA = {
  nama_toko: "Batik Mankota",
  logo_url: null,
  deskripsi: "",
  alamat: "",
  kota: "",
  provinsi: "",
  kode_pos: "",
  telepon: "",
  email: "",
  jam_buka: null,
  jam_tutup: null,
  hari_operasional: [],
  pengumuman: "",
};

describe("ambilPengaturanPublik", () => {
  it("mengembalikan data API saat berhasil", async () => {
    const fetchPalsu = (async () =>
      new Response(JSON.stringify(DATA), { status: 200 })) as unknown as typeof fetch;
    expect(await ambilPengaturanPublik(fetchPalsu)).toEqual(DATA);
  });

  it("mengembalikan null saat API gagal tanpa melempar error", async () => {
    const fetchPalsu = (async () =>
      new Response("{}", { status: 500 })) as unknown as typeof fetch;
    expect(await ambilPengaturanPublik(fetchPalsu)).toBeNull();

    const fetchJaringanGagal = (async () => {
      throw new Error("koneksi putus");
    }) as unknown as typeof fetch;
    expect(await ambilPengaturanPublik(fetchJaringanGagal)).toBeNull();
  });
});
