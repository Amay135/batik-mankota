import type { Metadata } from "next";

import { DaftarKaryawan } from "@/components/dasbor/karyawan";

export const metadata: Metadata = { title: "Data Karyawan" };

export default function HalamanKaryawan() {
  return <DaftarKaryawan />;
}
