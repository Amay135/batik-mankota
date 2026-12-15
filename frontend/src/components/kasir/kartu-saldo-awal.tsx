"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";

import {
  angkaRupiah,
  bukaShift,
  tutupShift,
  ubahSaldoAwal,
  usePembukuan,
} from "@/lib/pembukuan";
import { rupiah } from "@/lib/format";
import { useKaryawan } from "@/lib/karyawan";

const SALDO_BAWAAN = 500000;

const inputCls = "h-7 w-[130px] rounded-md border border-garis bg-white px-2 text-[11px] text-tinta";
const tombolCls =
  "h-7 cursor-pointer rounded-md border-0 bg-marun px-3 text-[11px] font-semibold text-white disabled:cursor-not-allowed disabled:opacity-60";

export default function KartuSaldoAwal() {
  const karyawan = useKaryawan();
  const [pemegang, setPemegang] = useState("");
  const { daftar, aktif, siap, sibuk, galat } = usePembukuan();
  const [panel, setPanel] = useState(false) // form tutup shift;
  // Disimpan sebagai angka atau null, agar kolom kosong tidak dianggap Rp0.
  const [nominal, setNominal] = useState<number | null>(null);
  // null = tidak sedang diketik
  const [isian, setIsian] = useState<number | null>(null);

  // Saat buka shift, isian awal mengikuti saldo awal shift sebelumnya.
  const saldoBaru = isian ?? daftar[0]?.saldoAwal ?? SALDO_BAWAAN;

  async function buka(e: FormEvent) {
    e.preventDefault();
    if (!pemegang) return;
    if (!(await bukaShift(Number(pemegang), saldoBaru))) return;
    setPemegang(""); // shift berikutnya harus memilih lagi
    setIsian(null);
  }

  async function simpanSaldo(e: FormEvent) {
    e.preventDefault();
    if (isian === null) return;
    if (await ubahSaldoAwal(isian)) setIsian(null);
  }

  function bukaPanel(buka: boolean) {
    setPanel(buka);
    setNominal(null);
    setIsian(null);
  }

  async function simpanPanel(e: FormEvent) {
    e.preventDefault();
    if (nominal === null) return;
    if (await tutupShift(nominal)) bukaPanel(false);
  }

  return (
    <div className="mb-[18px] flex min-h-[44px] flex-wrap items-center justify-between gap-2 border-y border-garis px-1 py-2 text-[11px] text-tinta-lembut">
      {!siap ? (
        <span>{galat ? "Data shift gagal dimuat." : "Memuat shift..."}</span>
      ) : !aktif ? (
        <form onSubmit={buka} className="flex flex-wrap items-center gap-2">
          <span>Belum ada shift aktif.</span>
          <label htmlFor="pemegang-shift">Pemegang shift</label>
          <select
            id="pemegang-shift"
            className={inputCls}
            value={pemegang}
            onChange={(e) => setPemegang(e.target.value)}
          >
            <option value="">Pilih karyawan</option>
            {karyawan.map((k) => (
              <option key={k.id} value={k.id}>
                {k.nama}
              </option>
            ))}
          </select>
          <label htmlFor="saldo-awal">Saldo awal (uang kembalian)</label>
          <input
            id="saldo-awal"
            inputMode="numeric"
            className={inputCls}
            value={rupiah(saldoBaru)}
            onChange={(e) => setIsian(angkaRupiah(e.target.value))}
          />
          <button type="submit" className={tombolCls} disabled={!pemegang || sibuk}>
            Buka shift
          </button>
        </form>
      ) : (
        <div className="flex flex-wrap items-center gap-2">
          <span>Shift aktif</span>
          <b className="font-medium text-tinta">
            Pemegang: {aktif.pemegang} · Dibuka{" "}
            {new Date(aktif.dibuka).toLocaleTimeString("id-ID", {
              hour: "2-digit",
              minute: "2-digit",
              timeZone: "Asia/Jakarta",
            })}{" "}
            WIB ·
          </b>
          {isian === null ? (
            <>
              <b className="font-medium text-tinta">Saldo awal {rupiah(aktif.saldoAwal)}</b>
              <button
                type="button"
                className="cursor-pointer border-0 bg-transparent p-0 font-medium text-marun underline"
                onClick={() => setIsian(aktif.saldoAwal)}
              >
                Ubah
              </button>
            </>
          ) : (
            <form onSubmit={simpanSaldo} className="flex items-center gap-2">
              <input
                aria-label="Saldo awal"
                inputMode="numeric"
                autoFocus
                className={inputCls}
                value={rupiah(isian)}
                onChange={(e) => setIsian(angkaRupiah(e.target.value))}
              />
              <button type="submit" className={tombolCls} disabled={sibuk}>
                Simpan
              </button>
              <button type="button" className="cursor-pointer border-0 bg-transparent p-0" onClick={() => setIsian(null)}>
                Batal
              </button>
            </form>
          )}
        </div>
      )}

      <span className="flex gap-[22px] text-tinta">
        <Link href="/kasir/riwayat">Riwayat transaksi</Link>
        <Link href="/kasir/pembukuan">Pembukuan</Link>
        {aktif && (
          <>
            <Link href="/kasir/pengeluaran">Pengeluaran</Link>
            <button type="button" className="cursor-pointer border-0 bg-transparent p-0 font-medium text-marun" onClick={() => bukaPanel(true)}>
              Tutup shift →
            </button>
          </>
        )}
      </span>

      {aktif && panel && (
        <form onSubmit={simpanPanel} className="flex w-full flex-wrap items-center gap-2 border-t border-garis pt-2">
          <label htmlFor="nominal">Uang aktual di laci (hitung fisik)</label>
          <input
            id="nominal"
            inputMode="numeric"
            autoFocus
            className={inputCls}
            value={nominal === null ? "" : rupiah(nominal)}
            onChange={(e) => setNominal(/\d/.test(e.target.value) ? angkaRupiah(e.target.value) : null)}
          />
          <button type="submit" className={tombolCls} disabled={nominal === null || sibuk}>
            Tutup shift
          </button>
          <button type="button" className="cursor-pointer border-0 bg-transparent p-0" onClick={() => bukaPanel(false)}>
            Batal
          </button>
        </form>
      )}
      {galat && (
        <div role="alert" className="w-full text-marun">
          {galat}
        </div>
      )}
    </div>
  );
}
