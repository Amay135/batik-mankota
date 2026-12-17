import { describe, expect, it } from "vitest";

import { drafDari, selisihPengaturan, validasiPengaturan, type DrafPengaturan } from "./pengaturan";

const KOSONG: DrafPengaturan = {
  nama_toko: "Batik Mankota",
  deskripsi: "",
  alamat: "",
  kota: "",
  provinsi: "",
  kode_pos: "",
  telepon: "",
  email: "",
  jam_buka: "",
  jam_tutup: "",
  hari_operasional: [],
  pengumuman: "",
};

describe("drafDari", () => {
  it("mengisi nilai kosong dan memotong detik jam", () => {
    expect(
      drafDari({
        nama_toko: "Toko",
        jam_buka: "08:00:00",
        jam_tutup: null,
        hari_operasional: ["senin"],
        zona_waktu: "Asia/Jakarta",
        logo_url: null,
        pengiriman: { penyedia: "Biteship", kurir: [], gratis_ongkir_min: 0 },
        pembayaran: [],
        diperbarui: "2026-01-01T00:00:00Z",
      }),
    ).toMatchObject({ jam_buka: "08:00", jam_tutup: "", hari_operasional: ["senin"] });
  });
});

describe("selisihPengaturan", () => {
  it("hanya mengirim field yang berubah", () => {
    const draf = { ...KOSONG, kota: "Solo" };
    expect(selisihPengaturan(KOSONG, draf)).toEqual({ kota: "Solo" });
  });

  it("jam yang dikosongkan menjadi null dan hari dibandingkan per item", () => {
    const tersimpan: DrafPengaturan = {
      ...KOSONG,
      jam_buka: "08:00",
      jam_tutup: "20:00",
      hari_operasional: ["senin"],
    };
    const draf: DrafPengaturan = {
      ...KOSONG,
      hari_operasional: ["senin", "selasa"],
    };
    expect(selisihPengaturan(tersimpan, draf)).toEqual({
      jam_buka: null,
      jam_tutup: null,
      hari_operasional: ["senin", "selasa"],
    });
  });

  it("tidak mengirim apa pun bila sama", () => {
    expect(selisihPengaturan(KOSONG, { ...KOSONG })).toEqual({});
  });
});

describe("validasiPengaturan", () => {
  it("menerima nilai default", () => {
    expect(validasiPengaturan(KOSONG)).toEqual({});
  });

  it("menolak nama kosong, email dan telepon tidak valid", () => {
    const galat = validasiPengaturan({
      ...KOSONG,
      nama_toko: " ",
      email: "bukan-email",
      telepon: "12ab",
    });
    expect(Object.keys(galat).sort()).toEqual(["email", "nama_toko", "telepon"]);
  });

  it("jam harus diisi bersama dan tutup setelah buka", () => {
    expect(validasiPengaturan({ ...KOSONG, jam_buka: "08:00" })).toHaveProperty("jam_buka");
    expect(
      validasiPengaturan({ ...KOSONG, jam_buka: "20:00", jam_tutup: "08:00" }),
    ).toHaveProperty("jam_tutup");
  });
});
