"use client";

import Link from "next/link";
import { createPortal } from "react-dom";
import { useCallback, useEffect, useState } from "react";

import { rupiah, waktuJakarta } from "@/lib/format";
import { ambilStruk, pesanGalatKasir } from "@/lib/kasir";
import type { Struk } from "@/types/skema";

type Props = {
  nomor: string;
  onTutup: () => void;
  tautanRiwayat?: boolean;
};

function Baris({
  label,
  nilai,
  tebal = false,
}: {
  label: string;
  nilai: string;
  tebal?: boolean;
}) {
  return (
    <div className={`flex justify-between py-0.5 ${tebal ? "font-bold" : ""}`}>
      <span>{label}</span>
      <span>{nilai}</span>
    </div>
  );
}

/** Struk resmi dari `GET /kasir/transaksi/{nomor}/struk/`; bisa dicetak. */
export default function ModalStruk({ nomor, onTutup, tautanRiwayat }: Props) {
  const [struk, setStruk] = useState<Struk | null>(null);
  const [memuat, setMemuat] = useState(true);
  const [galat, setGalat] = useState("");

  const muat = useCallback(async () => {
    setMemuat(true);
    setGalat("");
    try {
      setStruk(await ambilStruk(nomor));
    } catch (err) {
      setGalat(pesanGalatKasir(err, "Gagal memuat struk."));
    } finally {
      setMemuat(false);
    }
  }, [nomor]);

  useEffect(() => {
    void muat();
  }, [muat]);

  useEffect(() => {
    function tekan(e: KeyboardEvent) {
      if (e.key === "Escape") onTutup();
    }
    window.addEventListener("keydown", tekan);
    return () => window.removeEventListener("keydown", tekan);
  }, [onTutup]);

  return createPortal(
    <>
      {/* Saat mencetak, sembunyikan semua elemen halaman kecuali struk. */}
      <style>{`@media print { body > *:not([data-struk-root]) { display: none !important; } }`}</style>

      <div
        data-struk-root
        className="fixed inset-0 z-50 grid place-items-center overflow-y-auto bg-black/45 p-4 print:static print:block print:bg-white print:p-0"
        onClick={onTutup}
      >
        <div
          className="w-full max-w-[340px] rounded-xl border border-[#e8dfcf] bg-white p-5 text-[#2b2420] print:max-w-none print:rounded-none print:border-0 print:p-0"
          onClick={(e) => e.stopPropagation()}
          role="dialog"
          aria-modal="true"
          aria-label={`Struk ${nomor}`}
        >
          {memuat ? (
            <p role="status" className="py-8 text-center text-[11px] text-[#8a7f73]">
              Memuat struk...
            </p>
          ) : galat || !struk ? (
            <div className="py-6 text-center">
              <p role="alert" className="mb-3 text-[11px] text-[#6b2430]">
                {galat || "Struk tidak tersedia."}
              </p>
              <div className="grid grid-cols-2 gap-2">
                <button
                  type="button"
                  onClick={() => void muat()}
                  className="h-9 cursor-pointer rounded-md border border-[#e8dfcf] bg-white text-[11px] font-semibold text-[#6b2430]"
                >
                  Coba lagi
                </button>
                <button
                  type="button"
                  onClick={onTutup}
                  className="h-9 cursor-pointer rounded-md border-0 bg-[#6b2430] text-[11px] font-semibold text-white"
                >
                  Tutup
                </button>
              </div>
            </div>
          ) : (
            <>
              <div className="mb-3 text-center print:hidden">
                <div className="mx-auto mb-2 grid size-11 place-items-center rounded-full bg-[#6b2430] text-xl text-white">
                  ✓
                </div>
                <div className="text-lg font-medium">Transaksi tersimpan</div>
              </div>

              <div className="font-mono text-[11px] leading-[1.45]">
                <div className="text-center">
                  <div className="text-[14px] font-bold">{struk.toko.nama_toko}</div>
                  {struk.toko.alamat && (
                    <div className="text-[9.5px] text-[#6e6159]">{struk.toko.alamat}</div>
                  )}
                  {(struk.toko.kota || struk.toko.telepon) && (
                    <div className="text-[9.5px] text-[#6e6159]">
                      {[struk.toko.kota, struk.toko.telepon].filter(Boolean).join(" · ")}
                    </div>
                  )}
                </div>

                <div className="my-2 border-t border-dashed border-[#c9beab]" />
                <Baris label="No." nilai={struk.nomor} />
                <Baris label="Tanggal" nilai={waktuJakarta(struk.waktu)} />
                <Baris label="Kasir" nilai={struk.kasir} />

                <div className="my-2 border-t border-dashed border-[#c9beab]" />
                {struk.item.map((i, indeks) => (
                  <div key={`${i.sku}-${indeks}`} className="py-0.5">
                    <div>{i.nama}</div>
                    {i.warna || i.ukuran ? (
                      <div className="text-[9.5px] text-[#6e6159]">
                        {[i.warna, i.ukuran].filter(Boolean).join(" · ")}
                      </div>
                    ) : null}
                    <div className="flex justify-between text-[#6e6159]">
                      <span>
                        {i.jumlah} x {rupiah(i.harga)}
                      </span>
                      <span>{rupiah(i.subtotal)}</span>
                    </div>
                  </div>
                ))}

                <div className="my-2 border-t border-dashed border-[#c9beab]" />
                <Baris label="Subtotal" nilai={rupiah(struk.subtotal)} />
                {struk.diskon > 0 && (
                  <Baris label="Diskon" nilai={`-${rupiah(struk.diskon)}`} />
                )}
                <div className="my-1 border-t border-dashed border-[#c9beab]" />
                <Baris label="TOTAL" nilai={rupiah(struk.total)} tebal />

                <div className="my-2 border-t border-dashed border-[#c9beab]" />
                <Baris label="Metode" nilai={struk.metode_label} />
                {struk.uang_diterima !== null && (
                  <>
                    <Baris label="Uang diterima" nilai={rupiah(struk.uang_diterima)} />
                    <Baris
                      label="Kembalian"
                      nilai={rupiah(struk.kembalian ?? 0)}
                      tebal
                    />
                  </>
                )}

                <div className="my-2 border-t border-dashed border-[#c9beab]" />
                <div className="text-center">Terima kasih telah berbelanja</div>
              </div>

              <div className="mt-4 grid grid-cols-2 gap-2 print:hidden">
                <button
                  type="button"
                  className="h-10 cursor-pointer rounded-md border border-[#e8dfcf] bg-white text-[12px] font-semibold text-[#6b2430]"
                  onClick={() => window.print()}
                >
                  Cetak struk
                </button>
                <button
                  type="button"
                  className="h-10 cursor-pointer rounded-md bg-[#6b2430] text-[12px] font-semibold text-white hover:bg-[#5a1d28]"
                  onClick={onTutup}
                >
                  Selesai
                </button>
              </div>
              {tautanRiwayat && (
                <Link
                  href="/kasir/riwayat"
                  onClick={onTutup}
                  className="mt-2 block text-center text-[10.5px] text-[#6b2430] underline print:hidden"
                >
                  Lihat riwayat transaksi
                </Link>
              )}
            </>
          )}
        </div>
      </div>
    </>,
    document.body,
  );
}
