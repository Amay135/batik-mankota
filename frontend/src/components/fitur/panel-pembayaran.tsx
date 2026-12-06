"use client";

import { Lock, RefreshCw } from "lucide-react";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";

import { ApiError, api } from "@/lib/api";
import { bukaSnap } from "@/lib/midtrans";
import type { Pesanan } from "@/types/pesanan";
import type { Snap } from "@/types/skema";

/** Tombol "Lanjutkan pembayaran" + "Cek status". Status resmi selalu dari server (webhook/sinkron). */
export function PanelPembayaran({ nomor, bisaDibayar, otomatisCek }: { nomor: string; bisaDibayar: boolean; otomatisCek: boolean }) {
  const router = useRouter();
  const [sibuk, setSibuk] = useState<"" | "bayar" | "cek">("");
  const [pesan, setPesan] = useState("");

  const cek = useCallback(async () => {
    setSibuk("cek"); setPesan("");
    try {
      const p = await api<Pesanan>(`/pembayaran/${nomor}/sinkron/`, { method: "POST" });
      if (p.status === "menunggu_pembayaran") setPesan("Pembayaran belum kami terima.");
      router.refresh();
    } catch (e) {
      setPesan(e instanceof ApiError ? e.message : "Gagal memeriksa status.");
    } finally { setSibuk(""); }
  }, [nomor, router]);

  // Setelah kembali dari jendela Snap, webhook bisa tertunda beberapa detik: cek sekali otomatis.
  const sudah = useRef(false);
  useEffect(() => {
    if (otomatisCek && !sudah.current) { sudah.current = true; void cek(); }
  }, [otomatisCek, cek]);

  async function bayar() {
    setSibuk("bayar"); setPesan("");
    try {
      const snap = await api<Snap>(`/pembayaran/${nomor}/snap/`, { method: "POST" });
      await bukaSnap(snap);
      await cek();
    } catch (e) {
      setPesan(e instanceof ApiError ? e.message : "Gagal membuka jendela pembayaran.");
      setSibuk("");
    }
  }

  return (
    <div className="mt-4 space-y-2">
      {bisaDibayar && (
        <button onClick={bayar} disabled={sibuk !== ""} className="tombol-marun w-full">
          <Lock size={13} /> {sibuk === "bayar" ? "Membuka pembayaran..." : "Lanjutkan Pembayaran"}
        </button>
      )}
      <button onClick={cek} disabled={sibuk !== ""} className="tombol-putih w-full">
        <RefreshCw size={13} /> {sibuk === "cek" ? "Memeriksa..." : "Cek status pembayaran"}
      </button>
      {pesan && <p role="status" className="text-[11px] text-tinta-lembut">{pesan}</p>}
    </div>
  );
}
