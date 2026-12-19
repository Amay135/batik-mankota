import { describe, expect, it } from "vitest";

import { labelStatusKirim, posisiTahapan, urutkanRiwayat } from "./pengiriman";

describe("labelStatusKirim", () => {
  it("menerjemahkan status Biteship yang dikenal", () => {
    expect(labelStatusKirim("picked")).toBe("Paket dijemput kurir");
    expect(labelStatusKirim("delivered")).toBe("Paket sudah diterima");
  });
  it("status tak dikenal dibuat terbaca, kosong diberi label umum", () => {
    expect(labelStatusKirim("sorting_hub")).toBe("Sorting hub");
    expect(labelStatusKirim("")).toBe("Status diperbarui");
  });
});

describe("posisiTahapan", () => {
  it("mengikuti urutan pesanan dan -1 untuk batal", () => {
    expect(posisiTahapan("menunggu_pembayaran")).toBe(0);
    expect(posisiTahapan("dikirim")).toBe(3);
    expect(posisiTahapan("selesai")).toBe(4);
    expect(posisiTahapan("dibatalkan")).toBe(-1);
  });
});

describe("urutkanRiwayat", () => {
  const r = (waktu: string, status: string) => ({ waktu, status, keterangan: "" });
  it("menaruh yang terbaru di atas tanpa mengubah array asal", () => {
    const asal = [r("2026-12-01T10:00:00+07:00", "picked"), r("2026-12-02T09:00:00+07:00", "delivered"), r("2026-11-30T08:00:00+07:00", "confirmed")];
    expect(urutkanRiwayat(asal).map((x) => x.status)).toEqual(["delivered", "picked", "confirmed"]);
    expect(asal[0].status).toBe("picked");
  });
  it("waktu tak terbaca jadi paling lama", () => {
    const hasil = urutkanRiwayat([r("", "a"), r("2026-12-01T10:00:00+07:00", "b")]);
    expect(hasil.map((x) => x.status)).toEqual(["b", "a"]);
  });
});
