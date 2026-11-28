import type { Metadata } from "next";

import { LaporanDasbor } from "@/components/dasbor/laporan";

export const metadata: Metadata = { title: "Laporan" };

export default function HalamanLaporan() {
  return <LaporanDasbor />;
}
