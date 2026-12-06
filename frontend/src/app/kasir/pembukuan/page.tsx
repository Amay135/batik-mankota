"use client";

import Link from "next/link";
import { Fragment, useState } from "react";

import { useRiwayat } from "@/components/kasir/riwayat-context";
import { rupiah, waktuJakarta } from "@/lib/format";
import { hitungPembukuan, usePembukuan } from "@/lib/pembukuan";

const th = "whitespace-nowrap px-3 py-2.5 font-semibold";
const td = "whitespace-nowrap px-3 py-3";
const angka = "text-right tabular-nums";

export default function PembukuanPage() {
  const { daftar: transaksi, siap: riwayatSiap } = useRiwayat();
  const { daftar: shifts, siap: shiftSiap, galat } = usePembukuan();
  const baris = hitungPembukuan(shifts, transaksi);
  const [terbuka, setTerbuka] = useState<string | null>(null);

  return (
    <main className="flex-1 px-8 pb-3 pt-6">
      <h1 className="mb-1 text-[26px] font-normal">Pembukuan</h1>
      <p className="mb-4 text-[#8a7f73]">
        Rekap kas per shift. Saldo akhir sistem = saldo awal + penjualan tunai − pengeluaran. Selisih = uang aktual −
        saldo akhir sistem.
      </p>

      {galat && (
        <div role="alert" className="mb-3 text-[11px] text-[#6b2430]">
          {galat}
        </div>
      )}

      {!riwayatSiap || !shiftSiap ? null : baris.length === 0 ? (
        <div className="rounded-lg border border-[#e8dfcf] bg-white p-8 text-center text-[#8a7f73]">
          <p className="mb-3">Belum ada shift.</p>
          <Link href="/kasir" className="font-medium text-[#6b2430]">
            Buka shift di halaman Kasir →
          </Link>
        </div>
      ) : (
        <div className="overflow-x-auto rounded-lg border border-[#e8dfcf] bg-white">
          <table className="w-full border-collapse text-left text-[11px]">
            <thead className="border-b border-[#e8dfcf] text-[10px] uppercase tracking-wide text-[#8a7f73]">
              <tr>
                <th className={th}>Waktu shift</th>
                <th className={th}>Kasir</th>
                <th className={`${th} ${angka}`}>Saldo awal</th>
                <th className={`${th} ${angka}`}>Penjualan tunai</th>
                <th className={`${th} ${angka}`}>QRIS</th>
                <th className={`${th} ${angka}`}>Debit</th>
                <th className={`${th} ${angka}`}>Total penjualan</th>
                <th className={`${th} ${angka}`}>Pengeluaran</th>
                <th className={`${th} ${angka}`}>Saldo akhir sistem</th>
                <th className={`${th} ${angka}`}>Uang aktual</th>
                <th className={`${th} ${angka}`}>Selisih</th>
                <th className={th}>Status</th>
                <th className={th}>Aksi</th>
              </tr>
            </thead>
            <tbody>
              {baris.map((b) => (
                <Fragment key={b.id}>
                  <tr className="border-b border-[#e8dfcf]">
                    <td className={td}>
                      {waktuJakarta(b.dibuka)}
                      <div className="text-[10px] text-[#8a7f73]">
                        {b.ditutup ? `Ditutup ${waktuJakarta(b.ditutup)}` : "Belum ditutup"}
                      </div>
                    </td>
                    <td className={td}>{b.pemegang}</td>
                    <td className={`${td} ${angka}`}>{rupiah(b.saldoAwal)}</td>
                    <td className={`${td} ${angka}`}>{rupiah(b.tunai)}</td>
                    <td className={`${td} ${angka}`}>{rupiah(b.qris)}</td>
                    <td className={`${td} ${angka}`}>{rupiah(b.debit)}</td>
                    <td className={`${td} ${angka} font-semibold`}>{rupiah(b.totalPenjualan)}</td>
                    <td className={`${td} ${angka}`}>{rupiah(b.totalPengeluaran)}</td>
                    <td className={`${td} ${angka} font-semibold`}>{rupiah(b.saldoSistem)}</td>
                    <td className={`${td} ${angka}`}>{b.uangAktual === undefined ? "-" : rupiah(b.uangAktual)}</td>
                    <td className={`${td} ${angka} ${b.selisih ? "font-semibold text-[#6b2430]" : ""}`}>
                      {b.selisih === null ? "-" : `${b.selisih > 0 ? "+" : b.selisih < 0 ? "−" : ""}${rupiah(Math.abs(b.selisih))}`}
                    </td>
                    <td className={td}>{b.status}</td>
                    <td className={td}>
                      <button
                        type="button"
                        aria-expanded={terbuka === b.id}
                        className="cursor-pointer rounded-md border border-[#e8dfcf] bg-white px-2.5 py-1 font-semibold text-[#6b2430]"
                        onClick={() => setTerbuka(terbuka === b.id ? null : b.id)}
                      >
                        {terbuka === b.id ? "Tutup" : "Detail"}
                      </button>
                    </td>
                  </tr>
                  {terbuka === b.id && (
                    <tr className="border-b border-[#e8dfcf] bg-[#faf6ee]">
                      <td colSpan={13} className="px-3 py-3">
                        <div className="grid max-w-[720px] gap-4 md:grid-cols-2">
                          <div>
                            <div className="mb-1 font-semibold">Transaksi ({b.transaksi.length})</div>
                            {b.transaksi.length === 0 && <div className="text-[#8a7f73]">Belum ada transaksi.</div>}
                            {b.transaksi.map((t) => (
                              <div key={t.nomor + t.waktu} className="flex justify-between gap-3 py-0.5">
                                <span>
                                  {t.nomor} · {t.metode}
                                </span>
                                <span>{rupiah(t.total)}</span>
                              </div>
                            ))}
                          </div>
                          <div>
                            <div className="mb-1 font-semibold">Pengeluaran</div>
                            {!b.pengeluaran?.length && <div className="text-[#8a7f73]">Tidak ada pengeluaran.</div>}
                            {b.pengeluaran?.map((p) => (
                              <div key={p.id} className="flex justify-between gap-3 py-0.5">
                                <span>{p.keterangan}</span>
                                <span>{rupiah(p.jumlah)}</span>
                              </div>
                            ))}
                          </div>
                        </div>
                      </td>
                    </tr>
                  )}
                </Fragment>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </main>
  );
}
