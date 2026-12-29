"use client";

import { Bell } from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";

import { api } from "@/lib/api";
import { waktuJakarta } from "@/lib/format";
import type { HalamanNotifikasi, Notifikasi } from "@/types/skema";

/** Lonceng notifikasi internal untuk pengguna yang sudah login (semua role). */
export function LoncengNotifikasi() {
  const [data, setData] = useState<HalamanNotifikasi | null>(null);
  const [buka, setBuka] = useState(false);
  const [galat, setGalat] = useState("");
  const [memuat, setMemuat] = useState(false);
  const ref = useRef<HTMLDivElement>(null);

  const muat = useCallback(async () => {
    setMemuat(true);
    setGalat("");
    try {
      setData(await api<HalamanNotifikasi>("/notifikasi/?per_halaman=20"));
    } catch {
      setGalat("Gagal memuat notifikasi.");
    } finally {
      setMemuat(false);
    }
  }, []);

  useEffect(() => {
    void muat();
    const segar = () => void muat();
    window.addEventListener("focus", segar);
    return () => window.removeEventListener("focus", segar);
  }, [muat]);

  useEffect(() => {
    function tutup(e: MouseEvent) {
      if (!ref.current?.contains(e.target as Node)) setBuka(false);
    }
    function tekan(e: KeyboardEvent) {
      if (e.key === "Escape") setBuka(false);
    }
    document.addEventListener("mousedown", tutup);
    window.addEventListener("keydown", tekan);
    return () => {
      document.removeEventListener("mousedown", tutup);
      window.removeEventListener("keydown", tekan);
    };
  }, []);

  function tandaiLokal(notif: Notifikasi) {
    if (notif.is_read) return;
    setData((d) =>
      d
        ? {
            ...d,
            jumlah_belum_dibaca: Math.max(0, d.jumlah_belum_dibaca - 1),
            results: d.results.map((n) =>
              n.id === notif.id ? { ...n, is_read: true } : n,
            ),
          }
        : d,
    );
  }

  async function tandaiBaca(notif: Notifikasi) {
    if (notif.is_read) return;
    tandaiLokal(notif);
    try {
      await api(`/notifikasi/${notif.id}/baca/`, { method: "POST" });
    } catch {
      void muat();
    }
  }

  async function bacaSemua() {
    if (!data || data.jumlah_belum_dibaca === 0) return;
    const cadangan = data;
    setData((d) =>
      d
        ? {
            ...d,
            jumlah_belum_dibaca: 0,
            results: d.results.map((n) => ({ ...n, is_read: true })),
          }
        : d,
    );
    try {
      await api("/notifikasi/baca-semua/", { method: "POST" });
    } catch {
      setData(cadangan);
      setGalat("Gagal menandai notifikasi.");
    }
  }

  const belum = data?.jumlah_belum_dibaca ?? 0;
  const hasil = data?.results ?? [];

  return (
    <div className="relative" ref={ref}>
      <button
        type="button"
        onClick={() => {
          setBuka((b) => !b);
          if (!buka) void muat();
        }}
        aria-label={
          belum > 0 ? `Notifikasi, ${belum} belum dibaca` : "Notifikasi"
        }
        aria-expanded={buka}
        className="relative inline-flex size-8 cursor-pointer items-center justify-center rounded-full border-0 bg-transparent p-0 text-current hover:bg-black/5"
      >
        <Bell size={17} strokeWidth={1.7} />
        {belum > 0 && (
          <span className="absolute -right-0.5 -top-0.5 grid min-w-[16px] place-items-center rounded-full bg-[#6b2430] px-1 text-[9px] font-semibold leading-4 text-white">
            {belum > 99 ? "99+" : belum}
          </span>
        )}
      </button>

      {buka && (
        <div
          role="dialog"
          aria-label="Daftar notifikasi"
          className="absolute right-0 top-10 z-50 w-[320px] max-w-[calc(100vw-32px)] rounded-lg border border-[#e8dfcf] bg-white text-left text-[#2b2420] shadow-lg"
        >
          <div className="flex items-center justify-between border-b border-[#e8dfcf] px-3 py-2.5">
            <span className="text-[12px] font-semibold">Notifikasi</span>
            <button
              type="button"
              onClick={() => void bacaSemua()}
              disabled={belum === 0}
              className="cursor-pointer border-0 bg-transparent p-0 text-[10.5px] text-[#6b2430] underline disabled:cursor-default disabled:text-[#8a7f73] disabled:no-underline"
            >
              Tandai semua dibaca
            </button>
          </div>

          <div className="max-h-[340px] overflow-y-auto">
            {memuat && hasil.length === 0 ? (
              <p role="status" className="p-4 text-center text-[11px] text-[#8a7f73]">
                Memuat notifikasi...
              </p>
            ) : galat ? (
              <div className="p-4 text-center text-[11px]">
                <p role="alert" className="mb-2 text-[#6b2430]">
                  {galat}
                </p>
                <button
                  type="button"
                  onClick={() => void muat()}
                  className="cursor-pointer rounded-md border border-[#e8dfcf] bg-white px-3 py-1.5 font-semibold text-[#6b2430]"
                >
                  Coba lagi
                </button>
              </div>
            ) : hasil.length === 0 ? (
              <p className="p-4 text-center text-[11px] text-[#8a7f73]">
                Belum ada notifikasi.
              </p>
            ) : (
              hasil.map((n) => {
                const isi = (
                  <>
                    <span className="flex items-start justify-between gap-2">
                      <span
                        className={`text-[11.5px] ${
                          n.is_read ? "font-medium" : "font-semibold"
                        }`}
                      >
                        {!n.is_read && (
                          <span
                            aria-hidden="true"
                            className="mr-1.5 inline-block size-1.5 rounded-full bg-[#6b2430] align-middle"
                          />
                        )}
                        {n.title}
                      </span>
                      {!n.is_read && (
                        <span className="sr-only">Belum dibaca</span>
                      )}
                    </span>
                    {n.message && (
                      <span className="mt-0.5 block text-[10.5px] text-[#6e6159]">
                        {n.message}
                      </span>
                    )}
                    <span className="mt-0.5 block text-[9.5px] text-[#8a7f73]">
                      {n.kind_label} · {waktuJakarta(n.created_at)}
                    </span>
                  </>
                );
                const kelas = `block w-full border-b border-[#e8dfcf] px-3 py-2.5 text-left last:border-b-0 hover:bg-[#faf6ee] ${
                  n.is_read ? "bg-white" : "bg-[#faf6ee]"
                }`;
                return n.link ? (
                  <Link
                    key={n.id}
                    href={n.link}
                    className={kelas}
                    onClick={() => {
                      void tandaiBaca(n);
                      setBuka(false);
                    }}
                  >
                    {isi}
                  </Link>
                ) : (
                  <button
                    key={n.id}
                    type="button"
                    className={`${kelas} cursor-pointer`}
                    onClick={() => void tandaiBaca(n)}
                  >
                    {isi}
                  </button>
                );
              })
            )}
          </div>
        </div>
      )}
    </div>
  );
}
