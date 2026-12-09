import type { Metadata } from "next";

import { DaftarPemasok } from "@/components/dasbor/supplier";

export const metadata: Metadata = { title: "Pemasok" };

export default function HalamanPemasok() {
  return <DaftarPemasok />;
}
