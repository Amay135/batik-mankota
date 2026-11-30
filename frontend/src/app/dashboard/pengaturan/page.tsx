import type { Metadata } from "next";

import { PengaturanToko } from "@/components/dasbor/pengaturan-toko";

export const metadata: Metadata = { title: "Pengaturan Toko" };

export default function HalamanPengaturan() {
  return <PengaturanToko />;
}
