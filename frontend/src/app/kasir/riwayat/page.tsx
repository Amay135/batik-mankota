"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import ModalStruk from "@/components/kasir/modal-struk";
import { ApiError } from "@/lib/api";
import { rupiah, waktuJakarta } from "@/lib/format";
import {
  METODE_BAYAR,
  ambilTransaksiPos,
  pesanGalatKasir,
} from "@/lib/kasir";
import type { HalamanTransaksiPos } from "@/types/skema";

const KOLOM =
  "grid grid-cols-[1.1fr_1.4fr_1fr_0.9fr_0.7fr_0.7fr_0.9fr_0.5fr] gap-2";
const PER_HALAMAN = 25;

export default function RiwayatPage() {
  const [data, setData] = useState<HalamanTransaksiPos | null>(null);
  const [memuat, setMemuat] = useState(true);
  const [galat, setGalat] = useState("");
  const [halaman, setHalaman] = useState(1);
  const [cari, setCari] = useState("");
  const [q, setQ] = useState("");
  const [metode, setMetode] = useState("");
  const [terbuka, setTerbuka] = useState<string | null>(null);
  const [nomorStruk, setNomorStruk] = useState<string | null>(null);
  const [ulang, setUlang] = useState(0);

  useEffect(() => {
    const timer = setTimeout(() => {
      setQ(cari.trim());
      setHalaman(1);
    }, 300);
    return () => clearTimeout(timer);
  }, [cari]);

  useEffect(() => {
    setHalaman(1);
  }, [metode]);

  const muat = useCallback(async () => {
    setMemuat(true);
    setGalat("");
    const params = new URLSearchParams({
      page: String(halaman),
      per_halaman: String(PER_HALAMAN),
    });
    if (q) params.set("q", q);
    if (metode) params.set("metode_bayar", metode);
    try {
      setData(await ambilTransaksiPos(params));
    } catch (err) {
      if (err instanceof ApiError && err.status === 403) {
        setGalat("Anda tidak memiliki akses ke riwayat transaksi ini.");
      } else {
        setGalat(pesanGalatKasir(err, "Gagal memuat riwayat transaksi."));
      }
    } finally {
      setMemuat(false);
    }
  }, [halaman, q, metode, ulang]);

  useEffect(() => {
    void muat();
  }, [muat]);

  const totalHalaman = data
    ? Math.max(1, Math.ceil(data.count / PER_HALAMAN))
    : 1;
  const adaFilter = q !== "" || metode !== "";

  return (
    <main className="flex-1 px-8 pb-3 pt-6">
      <h1 className="mb-1 text-[26px] font-normal">Riwayat Transaksi</h1>
      <p className="mb-4 text-[#8a7f73]">
        Daftar transaksi POS yang tersimpan di server.
      </p>

      <div className="mb-3 flex flex-wrap items-center gap-2.5">
        <input
          aria-label="Cari nomor transaksi"
          className="h-9 w-[220px] rounded-md border border-[#e8dfcf] bg-white px-3 text-[11px] text-[#2b2420] outline-none focus:border-[#6b2430]"
          placeholder="Cari nomor transaksi..."
          value={cari}
          onChange={(e) => setCari(e.target.value)}
        />
        <select
          aria-label="Filter metode bayar"
          className="h-9 rounded-md border border-[#e8dfcf] bg-white px-2 text-[11px] text-[#2b2420]"
          value={metode}
          onChange={(e) => setMetode(e.target.value)}
        >
          <option value="">Semua metode</option>
          {METODE_BAYAR.map((m) => (
            <option key={m.nilai} value={m.nilai}>
              {m.label}
            </option>
          ))}
        </select>
        {data && (
          <span className="ml-auto text-[11px] text-[#8a7f73]">
            Jumlah transaksi{" "}
            <b className="ml-1 font-semibold text-[#2b2420]">{data.count}</b>
          </span>
        )}
      </div>

      {galat ? (
        <div
          role="alert"
          className="rounded-lg border border-[#e8dfcf] bg-white p-6 text-center text-[11px] text-[#6b2430]"
        >
          <p className="mb-2">{galat}</p>
          <button
            type="button"
            className="cursor-pointer rounded-md border border-[#e8dfcf] bg-white px-3 py-1.5 font-semibold"
            onClick={() => setUlang((n) => n + 1)}
          >
            Coba lagi
          </button>
        </div>
      ) : memuat && !data ? (
        <p role="status" className="text-[11px] text-[#8a7f73]">
          Memuat riwayat transaksi...
        </p>
      ) : !data || data.results.length === 0 ? (
        <div className="rounded-lg border border-[#e8dfcf] bg-white p-8 text-center text-[#8a7f73]">
          <p className="mb-3">
            {adaFilter
              ? "Tidak ada transaksi yang cocok dengan filter."
              : "Belum ada transaksi."}
          </p>
          {!adaFilter && (
            <Link href="/kasir" className="font-medium text-[#6b2430]">
              Mulai transaksi →
            </Link>
          )}
        </div>
      ) : (
        <>
          <div className="overflow-x-auto rounded-lg border border-[#e8dfcf] bg-white">
            <div
              className={`${KOLOM} min-w-[760px] border-b border-[#e8dfcf] px-4 py-2.5 text-[10px] font-semibold uppercase tracking-wide text-[#8a7f73]`}
            >
              <span>No.</span>
              <span>Waktu</span>
              <span>Kasir</span>
              <span>Pelanggan</span>
              <span>Metode</span>
              <span>Item</span>
              <span className="text-right">Total</span>
              <span className="text-right">Aksi</span>
            </div>

            {data.results.map((t) => {
              const buka = terbuka === t.nomor;
              return (
                <div key={t.nomor} className="border-b border-[#e8dfcf] last:border-b-0">
                  <div
                    className={`${KOLOM} min-w-[760px] items-center px-4 py-3 text-[11px] hover:bg-[#faf6ee]`}
                  >
                    <button
                      type="button"
                      onClick={() => setTerbuka(buka ? null : t.nomor)}
                      aria-expanded={buka}
                      className="cursor-pointer border-0 bg-transparent p-0 text-left font-semibold text-[#6b2430]"
                    >
                      {t.nomor}
                    </button>
                    <span>{waktuJakarta(t.dibayar_pada ?? t.dibuat)}</span>
                    <span className="truncate">{t.kasir?.nama ?? "—"}</span>
                    <span className="truncate">{t.pelanggan?.nama ?? "Umum"}</span>
                    <span>{t.metode_label}</span>
                    <span>{t.item.reduce((a, i) => a + i.jumlah, 0)} pcs</span>
                    <span className="text-right font-semibold">
                      {rupiah(t.total)}
                    </span>
                    <span className="text-right">
                      <button
                        type="button"
                        onClick={() => setNomorStruk(t.nomor)}
                        className="cursor-pointer rounded-md border border-[#e8dfcf] bg-white px-2 py-1 text-[10px] font-semibold text-[#6b2430]"
                      >
                        Struk
                      </button>
                    </span>
                  </div>

                  {buka && (
                    <div className="min-w-[760px] border-t border-dashed border-[#e8dfcf] bg-[#faf6ee] px-4 py-3 text-[11px]">
                      {t.item.map((i, indeks) => (
                        <div
                          key={`${t.nomor}-${i.sku}-${indeks}`}
                          className="flex justify-between gap-3 py-0.5"
                        >
                          <span>
                            {i.nama}{" "}
                            <span className="text-[#8a7f73]">
                              ({[i.warna, i.ukuran, i.sku].filter(Boolean).join(" · ")})
                            </span>
                          </span>
                          <span className="whitespace-nowrap">
                            {i.jumlah} x {rupiah(i.harga)} = {rupiah(i.subtotal)}
                          </span>
                        </div>
                      ))}
                      <div className="mt-2 flex flex-col items-end gap-0.5 border-t border-[#e8dfcf] pt-2">
                        <span>Subtotal {rupiah(t.subtotal)}</span>
                        {(t.diskon ?? 0) > 0 && <span>Diskon −{rupiah(t.diskon ?? 0)}</span>}
                        <span>Total {rupiah(t.total)}</span>
                        {t.uang_diterima !== null && (
                          <>
                            <span>Uang diterima {rupiah(t.uang_diterima)}</span>
                            <span>Kembalian {rupiah(t.kembalian ?? 0)}</span>
                          </>
                        )}
                        <span className="text-[#8a7f73]">Status: {t.status_label}</span>
                      </div>
                    </div>
                  )}
                </div>
              );
            })}
          </div>

          <div className="mt-3 flex items-center justify-between text-[11px] text-[#8a7f73]">
            <span>
              Halaman {halaman} dari {totalHalaman} · {data.results.length} transaksi
              ditampilkan
            </span>
            <div className="flex gap-2">
              <button
                type="button"
                disabled={halaman <= 1 || memuat}
                onClick={() => setHalaman((h) => Math.max(1, h - 1))}
                className="cursor-pointer rounded-md border border-[#e8dfcf] bg-white px-3 py-1.5 font-semibold text-[#6b2430] disabled:cursor-not-allowed disabled:opacity-40"
              >
                Sebelumnya
              </button>
              <button
                type="button"
                disabled={halaman >= totalHalaman || memuat}
                onClick={() => setHalaman((h) => h + 1)}
                className="cursor-pointer rounded-md border border-[#e8dfcf] bg-white px-3 py-1.5 font-semibold text-[#6b2430] disabled:cursor-not-allowed disabled:opacity-40"
              >
                Berikutnya
              </button>
            </div>
          </div>
        </>
      )}

      {nomorStruk && (
        <ModalStruk nomor={nomorStruk} onTutup={() => setNomorStruk(null)} />
      )}
    </main>
  );
}
