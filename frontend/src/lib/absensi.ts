"use client";

import { useCallback, useEffect, useState } from "react";

import { api, ApiError } from "@/lib/api";
import type { Absensi } from "@/types/skema";

/** Tanggal kalender di Jakarta, mis. "2026-12-05". */
export const tanggalAbsen = (waktu: Date) => waktu.toLocaleDateString("en-CA", { timeZone: "Asia/Jakarta" });

const pesan = (e: unknown) => (e instanceof ApiError ? e.message : "Tidak dapat terhubung ke server.");

export function useAbsensi(tanggal: string) {
  const [daftar, setDaftar] = useState<Absensi[]>([]);
  const [siap, setSiap] = useState(false);
  const [sibuk, setSibuk] = useState(false);
  const [galat, setGalat] = useState("");
  const [versi, setVersi] = useState(0); // naik = muat ulang

  useEffect(() => {
    let batal = false;
    setSiap(false);
    api<Absensi[]>(`/kasir/absensi/?tanggal=${tanggal}`)
      .then((d) => {
        if (batal) return;
        setDaftar(d);
        setSiap(true);
      })
      .catch((e) => {
        if (!batal) setGalat(pesan(e));
      });
    return () => {
      batal = true;
    };
  }, [tanggal, versi]);

  const catat = useCallback(async (aksi: "masuk" | "pulang", karyawanId: number) => {
    setSibuk(true);
    setGalat("");
    try {
      await api(`/kasir/absensi/${aksi}/`, { method: "POST", body: { karyawan_id: karyawanId } });
    } catch (e) {
      setGalat(pesan(e));
    }
    setVersi((v) => v + 1);
    setSibuk(false);
  }, []);

  return { daftar, siap, sibuk, galat, catat };
}
