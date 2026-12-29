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
import type { Shift } from "@/types/pembukuan";

const SALDO_BAWAAN = 500000;

const inputCls = "h-7 w-[130px] rounded-md border border-garis bg-white px-2 text-[11px] text-tinta";
const tombolCls =
  "h-7 cursor-pointer rounded-md border-0 bg-marun px-3 text-[11px] font-semibold text-white disabled:cursor-not-allowed disabled:opacity-60";

function tampilSelisih(nilai: number | null) {
  if (nilai === null) return "-";
  const tanda = nilai > 0 ? "+" : nilai < 0 ? "−" : "";
  return `${tanda}${rupiah(Math.abs(nilai))}`;
}

export default function KartuSaldoAwal() {
  const karyawan = useKaryawan();
  const [pemegang, setPemegang] = useState("");
  const { daftar, aktif, siap, sibuk, galat, muatUlang } = usePembukuan();
  const [panel, setPanel] = useState(false); // form tutup shift
  // Disimpan sebagai angka atau null, agar kolom kosong tidak dianggap Rp0.
  const [nominal, setNominal] = useState<number | null>(null);
  // null = tidak sedang diketik
  const [isian, setIsian] = useState<number | null>(null);
  const [konfirmasi, setKonfirmasi] = useState(false);
  const [hasilTutup, setHasilTutup] = useState<Shift | null>(null);

  // Saat buka shift, isian awal mengikuti saldo awal shift sebelumnya.
  const saldoBaru = isian ?? daftar[0]?.saldoAwal ?? SALDO_BAWAAN;

  async function buka(e: FormEvent) {
    e.preventDefault();
    if (!pemegang) return;
    if (!(await bukaShift(Number(pemegang), saldoBaru))) return;
    setPemegang(""); // shift berikutnya harus memilih lagi
    setIsian(null);
    setHasilTutup(null);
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
    setKonfirmasi(false);
  }

  function mintaKonfirmasi(e: FormEvent) {
    e.preventDefault();
    if (nominal === null) return;
    setKonfirmasi(true);
  }

  async function tutup() {
    if (nominal === null) return;
    const hasil = await tutupShift(nominal);
    if (!hasil) return; // galat tampil; shift belum dianggap tertutup
    setHasilTutup(hasil);
    bukaPanel(false);
  }

  return (
    <div className="mb-[18px] flex min-h-[44px] flex-wrap items-center justify-between gap-2 border-y border-garis px-1 py-2 text-[11px] text-tinta-lembut">
      {!siap ? (
        <span role="status">
          {galat ? (
            <>
              Data shift gagal dimuat.{" "}
              <button
                type="button"
                className="cursor-pointer border-0 bg-transparent p-0 font-medium text-marun underline"
                onClick={() => void muatUlang()}
              >
                Coba lagi
              </button>
            </>
          ) : (
            "Memuat shift..."
          )}
        </span>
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

      {aktif && (
        <dl className="grid w-full grid-cols-2 gap-x-4 gap-y-1 border-t border-garis pt-2 text-[10.5px] sm:grid-cols-4 lg:grid-cols-7">
          {[
            ["Kas awal", rupiah(aktif.saldoAwal)],
            ["Tunai", rupiah(aktif.tunai)],
            ["QRIS", rupiah(aktif.qris)],
            ["Transfer", rupiah(aktif.transfer)],
            ["Jumlah transaksi", String(aktif.jumlahTransaksi)],
            ["Pengeluaran kas", rupiah(aktif.totalPengeluaran)],
            ["Kas seharusnya", rupiah(aktif.kasSeharusnya)],
          ].map(([label, nilai]) => (
            <div key={label}>
              <dt>{label}</dt>
              <dd className="font-medium text-tinta">{nilai}</dd>
            </div>
          ))}
        </dl>
      )}

      {aktif && panel && (
        <form onSubmit={mintaKonfirmasi} className="flex w-full flex-wrap items-center gap-2 border-t border-garis pt-2">
          <label htmlFor="nominal">Uang aktual di laci (hitung fisik)</label>
          <input
            id="nominal"
            inputMode="numeric"
            autoFocus
            className={inputCls}
            value={nominal === null ? "" : rupiah(nominal)}
            onChange={(e) => setNominal(/\d/.test(e.target.value) ? angkaRupiah(e.target.value) : null)}
          />
          <span className="text-[10.5px] text-tinta-lembut">Kas seharusnya (server): {rupiah(aktif.kasSeharusnya)}</span>
          <button type="submit" className={tombolCls} disabled={nominal === null || sibuk}>
            Tutup shift
          </button>
          <button type="button" className="cursor-pointer border-0 bg-transparent p-0" onClick={() => bukaPanel(false)}>
            Batal
          </button>
        </form>
      )}

      {aktif && panel && konfirmasi && (
        <div role="alertdialog" aria-label="Konfirmasi tutup shift" className="w-full border-t border-garis pt-2">
          <p>
            Tutup shift {aktif.pemegang} dengan uang aktual {rupiah(nominal ?? 0)}? Setelah ditutup, shift tidak dapat
            diubah atau menerima transaksi baru.
          </p>
          <div className="mt-2 flex items-center gap-2">
            <button type="button" className={tombolCls} disabled={sibuk} onClick={() => void tutup()}>
              {sibuk ? "Menutup..." : "Ya, tutup shift"}
            </button>
            <button
              type="button"
              className="cursor-pointer border-0 bg-transparent p-0"
              disabled={sibuk}
              onClick={() => setKonfirmasi(false)}
            >
              Batal
            </button>
          </div>
        </div>
      )}

      {hasilTutup && (
        <div role="status" className="w-full border-t border-garis pt-2 text-[10.5px] text-tinta">
          Shift {hasilTutup.pemegang} ditutup. Kas aktual {rupiah(hasilTutup.uangAktual ?? 0)}, kas seharusnya{" "}
          {rupiah(hasilTutup.kasSeharusnya)}, selisih {tampilSelisih(hasilTutup.selisih)}.
        </div>
      )}
      {galat && (
        <div role="alert" className="w-full text-marun">
          {galat}
        </div>
      )}
    </div>
  );
}
