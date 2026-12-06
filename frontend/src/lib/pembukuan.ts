"use client";

import { useSyncExternalStore } from "react";

import type { Transaksi } from "@/components/kasir/riwayat-context";
import type { BarisPembukuan, Shift } from "@/types/pembukuan";
import type { ShiftApi } from "@/types/skema";

// Impor relatif: file ini ikut dites Vitest yang belum mengenal alias "@".
import { api, ApiError } from "./api";

// ===== Perhitungan =====

/**
 * Satu baris per shift. Transaksi masuk ke shift berdasarkan waktu pembayarannya.
 * saldoSistem = saldo awal + penjualan tunai - pengeluaran (QRIS dan debit tidak masuk laci).
 * selisih = uang aktual - saldoSistem.
 */
export function hitungPembukuan(shifts: Shift[], transaksi: Transaksi[]): BarisPembukuan[] {
  return shifts.map((s) => {
    const mulai = Date.parse(s.dibuka);
    const selesai = s.ditutup ? Date.parse(s.ditutup) : Infinity;
    const milikShift = transaksi.filter((t) => {
      // Transaksi baru menyimpan id shift; yang lama dicocokkan berdasarkan waktu.
      if (t.shiftId) return t.shiftId === s.id;
      const waktu = Date.parse(t.waktu);
      return waktu >= mulai && waktu < selesai;
    });
    // Yang dijumlahkan nilai belanja (total), bukan uang diterima, agar kembalian tidak ikut terhitung.
    const jumlah = (metode: string) =>
      milikShift.filter((t) => t.metode === metode).reduce((a, t) => a + t.total, 0);

    const tunai = jumlah("Tunai");
    const qris = jumlah("QRIS");
    const debit = jumlah("Debit");
    const totalPengeluaran = (s.pengeluaran ?? []).reduce((a, p) => a + p.jumlah, 0);
    const saldoSistem = s.saldoAwal + tunai - totalPengeluaran;
    const selisih = s.uangAktual === undefined ? null : s.uangAktual - saldoSistem;
    const status = !s.ditutup
      ? "Aktif"
      : selisih === null
        ? "Belum dihitung"
        : selisih === 0
          ? "Sesuai"
          : selisih > 0
            ? "Lebih"
            : "Kurang";

    return {
      ...s,
      transaksi: milikShift,
      tunai,
      qris,
      debit,
      totalPenjualan: tunai + qris + debit,
      totalPengeluaran,
      saldoSistem,
      selisih,
      status,
    };
  });
}

/** Ambil angka dari ketikan seperti "Rp500.000". Dibatasi 12 digit. */
export const angkaRupiah = (teks: string) => Number(teks.replace(/\D/g, "").slice(0, 12)) || 0;

// ===== Data dari backend =====

type Keadaan = { daftar: Shift[] | null; sibuk: boolean; galat: string };

const AWAL: Keadaan = { daftar: null, sibuk: false, galat: "" };
const KOSONG: Shift[] = [];

let keadaan = AWAL;
const pendengar = new Set<() => void>();

function atur(baru: Partial<Keadaan>) {
  keadaan = { ...keadaan, ...baru };
  pendengar.forEach((panggil) => panggil());
}

const pesan = (e: unknown) => (e instanceof ApiError ? e.message : "Tidak dapat terhubung ke server.");

const dariApi = (s: ShiftApi): Shift => ({
  id: String(s.id),
  pemegang: s.pemegang,
  saldoAwal: s.saldo_awal,
  dibuka: s.dibuka,
  ditutup: s.ditutup,
  uangAktual: s.uang_aktual ?? undefined,
  pengeluaran: s.pengeluaran.map((p) => ({ ...p, id: String(p.id) })),
});

async function muat() {
  try {
    atur({ daftar: (await api<ShiftApi[]>("/kasir/shift/")).map(dariApi) });
  } catch (e) {
    atur({ galat: pesan(e) });
  }
}

function langganan(panggil: () => void) {
  pendengar.add(panggil);
  // Muat saat dipakai pertama kali dan saat kembali ke tab (perubahan dari perangkat lain).
  if (pendengar.size === 1) {
    void muat();
    window.addEventListener("focus", muat);
  }
  return () => {
    pendengar.delete(panggil);
    if (pendengar.size === 0) window.removeEventListener("focus", muat);
  };
}

/** Kirim perubahan lalu muat ulang. false = ditolak; pesannya ada di `galat`. */
async function kirim(path: string, method: "POST" | "PATCH", body: unknown): Promise<boolean> {
  if (keadaan.sibuk) return false; // cegah klik ganda
  atur({ sibuk: true, galat: "" });
  let berhasil = true;
  try {
    await api(path, { method, body });
  } catch (e) {
    berhasil = false;
    atur({ galat: pesan(e) });
  }
  await muat();
  atur({ sibuk: false });
  return berhasil;
}

const idAktif = () => keadaan.daftar?.find((s) => !s.ditutup)?.id;

export const bukaShift = (karyawanId: number, saldoAwal: number) =>
  kirim("/kasir/shift/", "POST", { karyawan_id: karyawanId, saldo_awal: saldoAwal });

export const ubahSaldoAwal = (saldoAwal: number) =>
  kirim(`/kasir/shift/${idAktif()}/`, "PATCH", { saldo_awal: saldoAwal });

export const tambahPengeluaran = (jumlah: number, keterangan: string) =>
  kirim(`/kasir/shift/${idAktif()}/pengeluaran/`, "POST", { jumlah, keterangan });

export const tutupShift = (uangAktual: number) =>
  kirim(`/kasir/shift/${idAktif()}/tutup/`, "POST", { uang_aktual: uangAktual });

/** siap = false sampai data server diterima. */
export function usePembukuan() {
  const { daftar, sibuk, galat } = useSyncExternalStore(langganan, () => keadaan, () => AWAL);
  const semua = daftar ?? KOSONG;
  return { daftar: semua, aktif: semua.find((s) => !s.ditutup) ?? null, siap: daftar !== null, sibuk, galat };
}
