"use client";

import { createPortal } from "react-dom";
import { useEffect } from "react";

import { rupiah } from "@/lib/format";

type Props = {
  metodeLabel: string;
  tunai: boolean;
  total: number;
  uangDiterima: number | null;
  kembalian: number | null;
  pelangganNama: string;
  sibuk: boolean;
  galat: string;
  onKonfirmasi: () => void;
  onBatal: () => void;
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

/** Konfirmasi sebelum transaksi dikirim ke backend; transaksi tersimpan setelah sukses. */
export default function ModalPembayaran({
  metodeLabel,
  tunai,
  total,
  uangDiterima,
  kembalian,
  pelangganNama,
  sibuk,
  galat,
  onKonfirmasi,
  onBatal,
}: Props) {
  useEffect(() => {
    function tekan(e: KeyboardEvent) {
      if (e.key === "Escape" && !sibuk) onBatal();
    }
    window.addEventListener("keydown", tekan);
    return () => window.removeEventListener("keydown", tekan);
  }, [onBatal, sibuk]);

  return createPortal(
    <div
      className="fixed inset-0 z-50 grid place-items-center overflow-y-auto bg-black/45 p-4"
      onClick={() => !sibuk && onBatal()}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-label="Konfirmasi pembayaran"
        className="w-full max-w-[340px] rounded-xl border border-[#e8dfcf] bg-white p-5 text-[#2b2420]"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="mb-2 text-center">
          <div className="text-lg font-medium">Pembayaran {metodeLabel}</div>
          <p className="mt-1 text-[11px] text-[#8a7f73]">
            {tunai
              ? "Terima uang dari pelanggan, lalu konfirmasi untuk menyimpan transaksi."
              : `Pastikan dana ${metodeLabel} sudah diterima di perangkat/akun toko. Transaksi dicatat lunas setelah Anda menekan konfirmasi; verifikasi otomatis gateway belum tersedia untuk POS.`}
          </p>
        </div>

        <div className="mb-4 text-center text-[22px] font-bold">{rupiah(total)}</div>

        <div className="mb-4 rounded-lg border border-[#e8dfcf] bg-[#faf6ee] px-3 py-2 text-[11px]">
          <Baris label="Pelanggan" nilai={pelangganNama} />
          <Baris label="Metode" nilai={metodeLabel} />
          {tunai && (
            <>
              <Baris
                label="Uang diterima"
                nilai={rupiah(uangDiterima ?? 0)}
              />
              <Baris
                label="Kembalian"
                nilai={rupiah(Math.max(0, kembalian ?? 0))}
                tebal
              />
            </>
          )}
        </div>

        {galat && (
          <p role="alert" className="mb-3 text-[11px] font-medium text-[#6b2430]">
            {galat}
          </p>
        )}

        <button
          type="button"
          disabled={sibuk}
          onClick={onKonfirmasi}
          className="mb-2 h-10 w-full cursor-pointer rounded-md border-0 bg-[#6b2430] text-[12.5px] font-semibold text-white hover:bg-[#5a1d28] disabled:cursor-wait disabled:opacity-60"
        >
          {sibuk ? "Menyimpan transaksi..." : "Konfirmasi & simpan transaksi"}
        </button>
        <button
          type="button"
          disabled={sibuk}
          onClick={onBatal}
          className="h-9 w-full cursor-pointer rounded-md border border-[#e8dfcf] bg-white text-[11px] disabled:cursor-not-allowed disabled:opacity-60"
        >
          Batal
        </button>
      </div>
    </div>,
    document.body,
  );
}
