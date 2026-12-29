import type { Metadata } from "next";

import { DaftarPesanan } from "@/components/dasbor/pesanan";

export const metadata: Metadata = { title: "Pesanan" };

export default function HalamanPesanan() {
  return <DaftarPesanan />;
}
