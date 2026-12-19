"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

import { ApiError, api, pesanGalat } from "@/lib/api";

const MAKS_TEKS = 1000;

/** Ulasan satu produk dari pesanan yang sudah selesai. Backend menjaga aturan (pembeli, satu ulasan). */
export function FormUlasan({ produkSlug, sudahDiulas }: { produkSlug: string; sudahDiulas: boolean }) {
  const router = useRouter();
  const [buka, setBuka] = useState(false);
  const [rating, setRating] = useState(0);
  const [teks, setTeks] = useState("");
  const [kirim, setKirim] = useState(false);
  const [galat, setGalat] = useState("");
  const [selesai, setSelesai] = useState(sudahDiulas);

  if (selesai) return <p className="mt-2 text-[11px] text-tinta-lembut">Terima kasih, ulasan Anda untuk produk ini sudah tampil.</p>;

  if (!buka) {
    return (
      <button type="button" onClick={() => setBuka(true)} className="mt-2 text-[11.5px] font-medium text-marun hover:underline">
        Tulis ulasan
      </button>
    );
  }

  async function simpan(e: React.MouseEvent) {
    e.preventDefault();
    if (rating < 1 || kirim) return;
    setKirim(true);
    setGalat("");
    try {
      await api(`/katalog/produk/${produkSlug}/ulasan/`, { method: "POST", body: { rating, teks: teks.trim() } });
      setSelesai(true);
      router.refresh();
    } catch (err) {
      if (err instanceof ApiError && err.data?.code === "ULASAN_SUDAH_ADA") {
        setSelesai(true);
      } else {
        setGalat(err instanceof ApiError ? pesanGalat(err.data) || "Ulasan belum bisa dikirim." : "Terjadi kesalahan. Coba lagi.");
      }
    } finally {
      setKirim(false);
    }
  }

  return (
    <div className="mt-3 rounded-md border border-garis bg-[#FBF8F2] p-3">
      <p className="text-[11px] text-tinta-lembut" id={`rating-${produkSlug}`}>Beri penilaian</p>
      <div role="radiogroup" aria-labelledby={`rating-${produkSlug}`} className="mt-1 flex gap-1">
        {[1, 2, 3, 4, 5].map((n) => (
          <button
            key={n}
            type="button"
            role="radio"
            aria-checked={rating === n}
            aria-label={`${n} dari 5`}
            onClick={() => setRating(n)}
            className={`text-[22px] leading-none transition-colors ${n <= rating ? "text-marun" : "text-[#C9BEAB] hover:text-marun/60"}`}
          >
            ★
          </button>
        ))}
      </div>
      <label className="label-mk mt-3" htmlFor={`teks-${produkSlug}`}>Ulasan (opsional)</label>
      <textarea
        id={`teks-${produkSlug}`}
        value={teks}
        onChange={(e) => setTeks(e.target.value.slice(0, MAKS_TEKS))}
        rows={3}
        placeholder="Ceritakan bahan, jahitan, atau ukurannya."
        className="input-mk h-auto py-2"
      />
      <p className="mt-1 text-right text-[10px] text-tinta-lembut">{teks.length}/{MAKS_TEKS}</p>
      {galat && <p role="alert" className="mt-1 text-[11px] text-red-700">{galat}</p>}
      <div className="mt-2 flex gap-2">
        <button type="button" onClick={simpan} disabled={rating < 1 || kirim} className="tombol-marun h-9 text-[12px]">
          {kirim ? "Mengirim…" : "Kirim ulasan"}
        </button>
        <button type="button" onClick={() => setBuka(false)} disabled={kirim} className="tombol-putih h-9 text-[12px]">Batal</button>
      </div>
    </div>
  );
}
