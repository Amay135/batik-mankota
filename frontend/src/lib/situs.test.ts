import { describe, expect, it } from "vitest";

import { SITUS, formatHariOperasional, infoToko, tautanWa } from "./situs";

const PUBLIK = {
  nama_toko: "Batik Mankota Solo",
  logo_url: "http://localhost:8000/media/toko/logo.png",
  deskripsi: "Batik tulis Laweyan.",
  alamat: "Jl. Malioboro 1",
  kota: "Surakarta",
  provinsi: "Jawa Tengah",
  kode_pos: "57148",
  telepon: "0812-3456-7890",
  email: "toko@mankota.test",
  jam_buka: "09:00:00",
  jam_tutup: "17:00:00",
  hari_operasional: ["senin", "selasa", "rabu", "kamis", "jumat", "sabtu"] as const,
  pengumuman: "Tutup Minggu.",
};

describe("formatHariOperasional", () => {
  it("menggabungkan hari berurutan dan mempertahankan urutan minggu", () => {
    expect(formatHariOperasional(["senin", "selasa", "rabu", "kamis", "jumat", "sabtu"])).toBe(
      "Senin–Sabtu",
    );
    expect(formatHariOperasional(["jumat", "senin", "rabu"])).toBe("Senin, Rabu, Jumat");
    expect(formatHariOperasional(["senin", "selasa", "kamis", "jumat"])).toBe(
      "Senin–Selasa, Kamis–Jumat",
    );
  });

  it("semua hari jadi Setiap hari dan kosong tetap kosong", () => {
    expect(
      formatHariOperasional([
        "senin",
        "selasa",
        "rabu",
        "kamis",
        "jumat",
        "sabtu",
        "minggu",
      ]),
    ).toBe("Setiap hari");
    expect(formatHariOperasional([])).toBe("");
  });
});

describe("tautanWa", () => {
  it("menormalkan nomor lokal ke format internasional", () => {
    expect(tautanWa("0812-3456-7890")).toBe("https://wa.me/6281234567890");
    expect(tautanWa("6281234567890")).toBe("https://wa.me/6281234567890");
    expect(tautanWa("")).toBeNull();
  });
});

describe("infoToko", () => {
  it("memakai fallback bawaan saat pengaturan belum tersedia", () => {
    const toko = infoToko(null);
    expect(toko.nama).toBe(SITUS.nama);
    expect(toko.alamat).toBe(SITUS.alamat);
    expect(toko.waLink).toBe(SITUS.waLink);
    expect(toko.email).toBe(SITUS.email);
    expect(toko.jamLayanan).toBe(SITUS.jamLayanan);
    expect(toko.logoUrl).toBeNull();
  });

  it("menggabungkan pengaturan publik dan menjadikan logo relatif", () => {
    const toko = infoToko({
      ...PUBLIK,
      hari_operasional: [...PUBLIK.hari_operasional],
    });
    expect(toko.nama).toBe("Batik Mankota Solo");
    expect(toko.logoUrl).toBe("/media/toko/logo.png");
    expect(toko.alamat).toBe("Jl. Malioboro 1, Surakarta, Jawa Tengah, 57148");
    expect(toko.wa).toBe("0812-3456-7890");
    expect(toko.waLink).toBe("https://wa.me/6281234567890");
    expect(toko.jamLayanan).toBe("Senin–Sabtu, 09.00–17.00");
    expect(toko.pengumuman).toBe("Tutup Minggu.");
  });

  it("field kosong kembali ke fallback tanpa error", () => {
    const toko = infoToko({
      ...PUBLIK,
      nama_toko: "",
      deskripsi: " ",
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
      logo_url: null,
    });
    expect(toko.nama).toBe(SITUS.nama);
    expect(toko.alamat).toBe(SITUS.alamat);
    expect(toko.waLink).toBe(SITUS.waLink);
    expect(toko.jamLayanan).toBe(SITUS.jamLayanan);
  });
});
