"use client";

import { useSyncExternalStore } from "react";

import type { BarisPembukuan, Shift, StatusShift } from "@/types/pembukuan";
import type { ShiftApi } from "@/types/skema";

// Impor relatif: file ini ikut dites Vitest yang belum mengenal alias "@".
import { api, ApiError } from "./api";

/** Ambil angka dari ketikan seperti "Rp500.000". Dibatasi 12 digit. */
export const angkaRupiah = (teks: string) => Number(teks.replace(/\D/g, "").slice(0, 12)) || 0;

/** Data rekap dari backend; tidak ada perhitungan total di frontend. */
export function petakanShift(s: ShiftApi): Shift {
  return {
    id: String(s.id),
    pemegang: s.pemegang,
    saldoAwal: s.saldo_awal,
    dibuka: s.dibuka,
    ditutup: s.ditutup,
    uangAktual: s.uang_aktual ?? undefined,
    pengeluaran: s.pengeluaran.map((p) => ({ ...p, id: String(p.id) })),
    jumlahTransaksi: s.jumlah_transaksi,
    tunai: s.penjualan_tunai,
    qris: s.penjualan_qris,
    transfer: s.penjualan_transfer,
    totalPenjualan: s.total_penjualan,
    totalPengeluaran: s.pengeluaran_kas,
    kasSeharusnya: s.kas_seharusnya,
    selisih: s.selisih,
  };
}

/** Label status hanya tampilan dari hasil backend. */
export function statusShift(s: Shift): StatusShift {
  if (!s.ditutup) return "Aktif";
  if (s.selisih === null) return "Belum dihitung";
  return s.selisih === 0 ? "Sesuai" : s.selisih > 0 ? "Lebih" : "Kurang";
}

export function barisPembukuan(shifts: Shift[]): BarisPembukuan[] {
  return shifts.map((s) => ({ ...s, status: statusShift(s) }));
}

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

async function muat() {
  try {
    atur({ daftar: (await api<ShiftApi[]>("/kasir/shift/")).map(petakanShift) });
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

/** Kirim perubahan lalu muat ulang. null = ditolak; pesannya ada di `galat`. */
async function kirim(
  path: string,
  method: "POST" | "PATCH",
  body: unknown,
): Promise<Shift | null> {
  if (keadaan.sibuk) return null; // cegah klik ganda
  atur({ sibuk: true, galat: "" });
  let hasil: Shift | null = null;
  try {
    hasil = petakanShift(await api<ShiftApi>(path, { method, body }));
  } catch (e) {
    atur({ galat: pesan(e) });
  }
  await muat();
  atur({ sibuk: false });
  return hasil;
}

const idAktif = () => keadaan.daftar?.find((s) => !s.ditutup)?.id;

export async function bukaShift(karyawanId: number, saldoAwal: number): Promise<boolean> {
  return (await kirim("/kasir/shift/", "POST", { karyawan_id: karyawanId, saldo_awal: saldoAwal })) !== null;
}

export async function ubahSaldoAwal(saldoAwal: number): Promise<boolean> {
  return (await kirim(`/kasir/shift/${idAktif()}/`, "PATCH", { saldo_awal: saldoAwal })) !== null;
}

export async function tambahPengeluaran(jumlah: number, keterangan: string): Promise<boolean> {
  return (await kirim(`/kasir/shift/${idAktif()}/pengeluaran/`, "POST", { jumlah, keterangan })) !== null;
}

/** Mengembalikan shift tertutup dengan selisih dari backend, atau null bila gagal. */
export const tutupShift = (uangAktual: number) =>
  kirim(`/kasir/shift/${idAktif()}/tutup/`, "POST", { uang_aktual: uangAktual });

/** siap = false sampai data server diterima. */
export function usePembukuan() {
  const { daftar, sibuk, galat } = useSyncExternalStore(langganan, () => keadaan, () => AWAL);
  const semua = daftar ?? KOSONG;
  return { daftar: semua, aktif: semua.find((s) => !s.ditutup) ?? null, siap: daftar !== null, sibuk, galat, muatUlang: muat };
}
