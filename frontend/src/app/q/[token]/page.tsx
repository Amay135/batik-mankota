import { notFound, redirect } from "next/navigation";

import { apiServer } from "@/lib/api-server";

type Props = { params: Promise<{ token: string }> };

export default async function HalamanQr({ params }: Props) {
  const { token } = await params;
  const hasil = await apiServer<{ slug: string } | null>(
    `/katalog/qr/${encodeURIComponent(token)}/`,
  );
  const slug = hasil?.slug;
  // Slug dari API hanya boleh satu segmen path internal (huruf, angka, - atau _).
  if (!slug || !/^[A-Za-z0-9_-]+$/.test(slug)) notFound();
  redirect(`/produk/${slug}`);
}
