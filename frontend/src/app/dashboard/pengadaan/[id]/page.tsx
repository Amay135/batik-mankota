import type { Metadata } from "next";

import { DetailPengadaan } from "@/components/dasbor/detail-pengadaan";

export const metadata: Metadata = { title: "Detail Pengadaan" };

type Props = { params: Promise<{ id: string }> };

export default async function HalamanDetailPengadaan({ params }: Props) {
  const { id } = await params;
  return <DetailPengadaan id={id} />;
}
