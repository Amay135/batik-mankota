"use client";

import { useCallback, useEffect, useState } from "react";

import { api } from "@/lib/api";
import { waktuJakarta } from "@/lib/format";
import { labelStatusKirim, urutkanRiwayat } from "@/lib/pengiriman";
import type { components } from "@/types/api";

type Lacak = components["schemas"]["Lacak"];

/** Perjalanan paket dari kurir (Biteship). Dimuat di browser agar halaman pesanan tidak menunggu kurir. */
export function RiwayatPengiriman({ nomor }: { nomor: string }) {
  const [data, setData] = useState<Lacak | null>(null);
  const [galat, setGalat] = useState(false);
  const [memuat, setMemuat] = useState(true);

  const muat = useCallback(() => {
    setMemuat(true);
    setGalat(false);
    api<Lacak>(`/pesanan/${nomor}/lacak/`)
      .then(setData)
      .catch(() => setGalat(true))
      .finally(() => setMemuat(false));
  }, [nomor]);

  useEffect(() => {
    muat();
  }, [muat]);

  return (
    <section className="rounded-md border border-garis bg-white p-5">
      <div className="flex items-center justify-between">
        <h2 className="font-sans text-[13px] font-semibold">Perjalanan paket</h2>
        <button type="button" onClick={muat} disabled={memuat} className="text-[11px] text-marun hover:underline disabled:opacity-60">
          {memuat ? "Memuat…" : "Perbarui"}
        </button>
      </div>

      {galat && <p role="alert" className="mt-3 text-[12px] text-tinta-lembut">Riwayat pengiriman belum bisa dimuat. Coba perbarui sebentar lagi.</p>}

      {data && (
        <>
          <p className="mt-3 text-[12px]">
            Status: <b>{labelStatusKirim(data.status)}</b>
          </p>
          {data.riwayat.length === 0 ? (
            <p className="mt-2 text-[12px] text-tinta-lembut">Belum ada pembaruan dari kurir. Riwayat akan muncul setelah paket dijemput.</p>
          ) : (
            <ol className="mt-4 space-y-4 border-l border-garis pl-4">
              {urutkanRiwayat(data.riwayat).map((r, i) => (
                <li key={`${r.waktu}-${r.status}-${i}`} className="relative text-[12px]">
                  <span aria-hidden className={`absolute -left-[21px] top-1 h-2.5 w-2.5 rounded-full ${i === 0 ? "bg-marun" : "bg-[#C9BEAB]"}`} />
                  <p className={i === 0 ? "font-semibold" : ""}>{labelStatusKirim(r.status)}</p>
                  {r.keterangan && <p className="text-tinta-lembut">{r.keterangan}</p>}
                  {r.waktu && !Number.isNaN(Date.parse(r.waktu)) && <p className="text-[10.5px] text-tinta-lembut">{waktuJakarta(r.waktu)} WIB</p>}
                </li>
              ))}
            </ol>
          )}
        </>
      )}
    </section>
  );
}
