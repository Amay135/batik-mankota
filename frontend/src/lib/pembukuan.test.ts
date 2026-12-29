import { describe, expect, it } from "vitest";

import type { ShiftApi } from "@/types/skema";

import { barisPembukuan, petakanShift, statusShift } from "./pembukuan";

const API: ShiftApi = {
  id: 7,
  pemegang: "Sari",
  saldo_awal: 500_000,
  uang_aktual: 740_000,
  dibuka: "2026-12-25T01:00:00Z",
  ditutup: "2026-12-25T10:00:00Z",
  pengeluaran: [{ id: 3, waktu: "2026-12-25T02:00:00Z", jumlah: 50_000, keterangan: "plastik" }],
  jumlah_transaksi: 4,
  penjualan_tunai: 300_000,
  penjualan_qris: 200_000,
  penjualan_transfer: 100_000,
  total_penjualan: 600_000,
  pengeluaran_kas: 50_000,
  kas_seharusnya: 750_000,
  selisih: -10_000,
};

describe("petakanShift", () => {
  it("memakai angka rekap backend apa adanya", () => {
    expect(petakanShift(API)).toMatchObject({
      id: "7",
      saldoAwal: 500_000,
      uangAktual: 740_000,
      jumlahTransaksi: 4,
      tunai: 300_000,
      qris: 200_000,
      transfer: 100_000,
      totalPenjualan: 600_000,
      totalPengeluaran: 50_000,
      kasSeharusnya: 750_000,
      selisih: -10_000,
    });
  });

  it("status diturunkan dari status tutup dan selisih backend", () => {
    expect(statusShift(petakanShift({ ...API, ditutup: null, selisih: null }))).toBe("Aktif");
    expect(statusShift(petakanShift({ ...API, selisih: 0 }))).toBe("Sesuai");
    expect(statusShift(petakanShift({ ...API, selisih: 5_000 }))).toBe("Lebih");
    expect(statusShift(petakanShift({ ...API, selisih: -5_000 }))).toBe("Kurang");
    expect(barisPembukuan([petakanShift(API)])[0].status).toBe("Kurang");
  });
});
