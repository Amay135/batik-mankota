"use client";

import Link from "next/link";
import { Fragment, useState } from "react";

import { rupiah, waktuJakarta } from "@/lib/format";
import { barisPembukuan, usePembukuan } from "@/lib/pembukuan";

const th = "whitespace-nowrap px-3 py-2.5 font-semibold";
const td = "whitespace-nowrap px-3 py-3";
const angka = "text-right tabular-nums";

function tampilSelisih(nilai: number | null) {
  if (nilai === null) return "-";
  const tanda = nilai > 0 ? "+" : nilai < 0 ? "−" : "";
  return `${tanda}${rupiah(Math.abs(nilai))}`;
}

export default function PembukuanPage() {
  const { daftar: shifts, siap: shiftSiap, galat } = usePembukuan();
  // Semua total dihitung backend; halaman ini hanya menampilkan.
  const baris = barisPembukuan(shifts);
  const [terbuka, setTerbuka] = useState<string | null>(null);

  return (
    <main className="flex-1 px-8 pb-3 pt-6">
      <h1 className="mb-1 text-[26px] font-normal">Pembukuan</h1>
      <p className="mb-4 text-[#8a7f73]">
        Rekap kas per shift dari server. Kas seharusnya = kas awal + penjualan tunai − pengeluaran. Selisih = uang
        aktual − kas seharusnya.
      </p>

      {galat && (
        <div role="alert" className="mb-3 text-[11px] text-[#6b2430]">
          {galat}
        </div>
      )}

      {!shiftSiap ? (
        <div role="status" className="text-[11px] text-[#8a7f73]">
          Memuat rekap shift...
        </div>
      ) : baris.length === 0 ? (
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
                <th className={`${th} ${angka}`}>Transfer</th>
                <th className={`${th} ${angka}`}>Jumlah transaksi</th>
                <th className={`${th} ${angka}`}>Total penjualan</th>
                <th className={`${th} ${angka}`}>Pengeluaran</th>
                <th className={`${th} ${angka}`}>Kas seharusnya</th>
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
                    <td className={`${td} ${angka}`}>{rupiah(b.transfer)}</td>
                    <td className={`${td} ${angka}`}>{b.jumlahTransaksi}</td>
                    <td className={`${td} ${angka} font-semibold`}>{rupiah(b.totalPenjualan)}</td>
                    <td className={`${td} ${angka}`}>{rupiah(b.totalPengeluaran)}</td>
                    <td className={`${td} ${angka} font-semibold`}>{rupiah(b.kasSeharusnya)}</td>
                    <td className={`${td} ${angka}`}>{b.uangAktual === undefined ? "-" : rupiah(b.uangAktual)}</td>
                    <td className={`${td} ${angka} ${b.selisih ? "font-semibold text-[#6b2430]" : ""}`}>
                      {tampilSelisih(b.selisih)}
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
                      <td colSpan={14} className="px-3 py-3">
                        <div className="max-w-[720px]">
                          <div className="mb-1 font-semibold">Pengeluaran</div>
                          {!b.pengeluaran.length && <div className="text-[#8a7f73]">Tidak ada pengeluaran.</div>}
                          {b.pengeluaran.map((p) => (
                            <div key={p.id} className="flex justify-between gap-3 py-0.5">
                              <span>{p.keterangan}</span>
                              <span>{rupiah(p.jumlah)}</span>
                            </div>
                          ))}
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
