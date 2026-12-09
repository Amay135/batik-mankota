import type { Metadata } from "next";

import { RingkasanKeuanganDasbor } from "@/components/dasbor/keuangan";

export const metadata: Metadata = { title: "Keuangan" };

export default function HalamanKeuangan() {
  return <RingkasanKeuanganDasbor />;
}
