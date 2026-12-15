import type { Metadata } from "next";

import { DaftarPengadaan } from "@/components/dasbor/pengadaan";

export const metadata: Metadata = { title: "Pengadaan" };

export default function HalamanPengadaan() {
  return <DaftarPengadaan />;
}
