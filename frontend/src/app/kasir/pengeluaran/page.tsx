"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";

import { rupiah, waktuJakarta } from "@/lib/format";
import { angkaRupiah, tambahPengeluaran, usePembukuan } from "@/lib/pembukuan";

const th = "whitespace-nowrap px-3 py-2.5 font-semibold";
const td = "px-3 py-3";
const inputCls = "h-9 rounded-md border border-[#e8dfcf] bg-white px-2.5 text-[11px]";

export default function PengeluaranPage() {
  const { daftar: shifts, aktif, siap, sibuk, galat } = usePembukuan();
  const [jumlah, setJumlah] = useState(0);
  const [keterangan, setKeterangan] = useState("");

  const baris = shifts
    .flatMap((s) => (s.pengeluaran ?? []).map((p) => ({ ...p, pemegang: s.pemegang })))
    .sort((a, b) => b.waktu.localeCompare(a.waktu));
  const total = baris.reduce((a, p) => a + p.jumlah, 0);
  const bisaSimpan = jumlah > 0 && keterangan.trim() !== "" && !sibuk;

  async function simpan(e: FormEvent) {
    e.preventDefault();
    if (!aktif || !bisaSimpan) return;
    // Isian dipertahankan bila server menolak.
    if (!(await tambahPengeluaran(jumlah, keterangan.trim()))) return;
    setJumlah(0);
    setKeterangan("");
  }

  return (
    <main className="flex-1 px-8 pb-3 pt-6">
      <h1 className="mb-1 text-[26px] font-normal">Pengeluaran</h1>
      <p className="mb-4 text-[#8a7f73]">Catat uang yang diambil dari laci kas.</p>

      {galat && (
        <div role="alert" className="mb-3 text-[11px] text-[#6b2430]">
          {galat}
        </div>
      )}

      {!siap ? null : (
        <>
          {aktif ? (
            <form onSubmit={simpan} className="mb-4 flex flex-wrap items-end gap-3 rounded-lg border border-[#e8dfcf] bg-white p-4">
              <label className="flex flex-col gap-1 text-[10px] text-[#8a7f73]">
                Jumlah
                <input
                  inputMode="numeric"
                  className={`${inputCls} w-[150px] text-[#2b2420]`}
                  value={jumlah ? rupiah(jumlah) : ""}
                  placeholder="Rp0"
                  onChange={(e) => setJumlah(angkaRupiah(e.target.value))}
                />
              </label>
              <label className="flex min-w-[220px] flex-1 flex-col gap-1 text-[10px] text-[#8a7f73]">
                Keterangan
                <input
                  maxLength={100}
                  className={`${inputCls} text-[#2b2420]`}
                  value={keterangan}
                  placeholder="Mis. beli plastik"
                  onChange={(e) => setKeterangan(e.target.value)}
                />
              </label>
              <button
                type="submit"
                disabled={!bisaSimpan}
                className="h-9 cursor-pointer rounded-md border-0 bg-[#6b2430] px-4 text-[11px] font-semibold text-white disabled:cursor-not-allowed disabled:opacity-60"
              >
                Simpan pengeluaran
              </button>
              <div className="w-full text-[10px] text-[#8a7f73]">Dicatat pada shift: {aktif.pemegang}</div>
            </form>
          ) : (
            <div className="mb-4 rounded-lg border border-[#e8dfcf] bg-white p-4 text-[#8a7f73]">
              Belum ada shift aktif.{" "}
              <Link href="/kasir" className="font-medium text-[#6b2430]">
                Buka shift dulu →
              </Link>
            </div>
          )}

          <div className="mb-2 text-[11px] text-[#8a7f73]">
            Total semua pengeluaran <b className="ml-1 font-semibold text-[#2b2420]">{rupiah(total)}</b>
          </div>

          <div className="overflow-x-auto rounded-lg border border-[#e8dfcf] bg-white">
            <table className="w-full border-collapse text-left text-[11px]">
              <thead className="border-b border-[#e8dfcf] text-[10px] uppercase tracking-wide text-[#8a7f73]">
                <tr>
                  <th className={th}>Waktu</th>
                  <th className={th}>Kasir</th>
                  <th className={th}>Keterangan</th>
                  <th className={`${th} text-right`}>Jumlah</th>
                </tr>
              </thead>
              <tbody>
                {baris.length === 0 && (
                  <tr>
                    <td colSpan={4} className="px-3 py-6 text-center text-[#8a7f73]">
                      Belum ada pengeluaran.
                    </td>
                  </tr>
                )}
                {baris.map((p) => (
                  <tr key={p.id} className="border-b border-[#e8dfcf] last:border-b-0">
                    <td className={`${td} whitespace-nowrap`}>{waktuJakarta(p.waktu)}</td>
                    <td className={td}>{p.pemegang}</td>
                    <td className={td}>{p.keterangan}</td>
                    <td className={`${td} whitespace-nowrap text-right font-semibold`}>{rupiah(p.jumlah)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </main>
  );
}
