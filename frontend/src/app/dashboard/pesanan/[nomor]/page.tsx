import type { Metadata } from "next";

import { DetailPesanan } from "@/components/dasbor/detail-pesanan";

export const metadata: Metadata = { title: "Detail Pesanan" };

type Props = { params: Promise<{ nomor: string }> };

export default async function HalamanDetailPesanan({ params }: Props) {
  const { nomor } = await params;
  return <DetailPesanan nomor={nomor} />;
}
