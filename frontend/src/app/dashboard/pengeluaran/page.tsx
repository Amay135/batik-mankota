import type { Metadata } from "next";

import { DaftarPengeluaran } from "@/components/dasbor/pengeluaran";

export const metadata: Metadata = { title: "Pengeluaran" };

export default function HalamanPengeluaran() {
  return <DaftarPengeluaran />;
}
