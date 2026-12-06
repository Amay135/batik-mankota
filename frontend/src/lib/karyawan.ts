"use client";

import { useEffect, useState } from "react";

import { api } from "@/lib/api";
import type { Karyawan } from "@/types/skema";

/** Karyawan aktif dari backend. Kosong selama memuat atau bila gagal. */
export function useKaryawan(): Karyawan[] {
  const [daftar, setDaftar] = useState<Karyawan[]>([]);

  useEffect(() => {
    let batal = false;
    api<Karyawan[]>("/kasir/karyawan/")
      .then((d) => {
        if (!batal) setDaftar(d);
      })
      .catch(() => {});
    return () => {
      batal = true;
    };
  }, []);

  return daftar;
}
