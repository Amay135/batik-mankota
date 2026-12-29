import type { Metadata } from "next";

import { RekapAbsensi } from "@/components/dasbor/rekap-absensi";

export const metadata: Metadata = { title: "Rekap Absensi" };

export default function HalamanRekapAbsensi() {
  return <RekapAbsensi />;
}
