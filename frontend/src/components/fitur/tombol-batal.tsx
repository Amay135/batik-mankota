"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

import { ApiError, api, pesanGalat } from "@/lib/api";

/** Pembeli membatalkan pesanan yang belum dibayar. Dua langkah agar tidak terpencet tanpa sengaja. */
export function TombolBatal({ nomor }: { nomor: string }) {
  const router = useRouter();
  const [konfirmasi, setKonfirmasi] = useState(false);
  const [proses, setProses] = useState(false);
  const [galat, setGalat] = useState("");

  async function batalkan() {
    setProses(true);
    setGalat("");
    try {
      await api(`/pesanan/${nomor}/batalkan/`, { method: "POST" });
      router.refresh();
    } catch (err) {
      setGalat(err instanceof ApiError ? pesanGalat(err.data) || "Pesanan belum bisa dibatalkan." : "Terjadi kesalahan. Coba lagi.");
      setKonfirmasi(false);
      // Status bisa sudah berubah (mis. keburu dibayar); muat ulang agar halaman jujur.
      if (err instanceof ApiError && err.status === 409) router.refresh();
    } finally {
      setProses(false);
    }
  }

  return (
    <div className="mt-3 border-t border-garis pt-3 text-[11.5px]">
      {!konfirmasi ? (
        <button type="button" onClick={() => setKonfirmasi(true)} className="text-tinta-lembut underline-offset-2 hover:text-marun hover:underline">
          Batalkan pesanan
        </button>
      ) : (
        <div role="alertdialog" aria-label="Konfirmasi pembatalan pesanan">
          <p className="text-tinta">Batalkan pesanan ini? Pesanan yang dibatalkan tidak bisa dibayar lagi dan stok produk dikembalikan.</p>
          <div className="mt-2 flex gap-2">
            <button type="button" onClick={batalkan} disabled={proses} className="tombol-marun h-9 text-[12px]">
              {proses ? "Membatalkan…" : "Ya, batalkan"}
            </button>
            <button type="button" onClick={() => setKonfirmasi(false)} disabled={proses} className="tombol-putih h-9 text-[12px]">Tidak</button>
          </div>
        </div>
      )}
      {galat && <p role="alert" className="mt-2 text-red-700">{galat}</p>}
    </div>
  );
}
