import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { cache } from "react";

import { DetailProduk } from "@/components/fitur/detail-produk";
import { KartuProduk } from "@/components/fitur/kartu-produk";
import { apiServer, penggunaSaatIni } from "@/lib/api-server";
import type { ProdukDetail, ProdukTamuDetail } from "@/types/katalog";

type Props = { params: Promise<{ slug: string }> };

// generateMetadata dan halaman memakai fetch yang sama; cache() mencegah dua request API.
const ambilProduk = cache((slug: string) =>
  apiServer<ProdukDetail | ProdukTamuDetail | null>(`/katalog/produk/${slug}/`),
);

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { slug } = await params;
  const p = await ambilProduk(slug);
  if (!p) return { title: "Produk" };
  const description = p.deskripsi_singkat || undefined;
  const situs = process.env.NEXT_PUBLIC_SITE_URL?.replace(/\/$/, "");
  const url = situs ? `${situs}/produk/${p.slug}` : undefined;
  return {
    title: p.nama,
    description,
    ...(url ? { alternates: { canonical: url } } : {}),
    openGraph: { title: p.nama, description, type: "website", ...(url ? { url } : {}) },
  };
}

export default async function HalamanProduk({ params }: Props) {
  const { slug } = await params;
  const [p, pengguna] = await Promise.all([
    ambilProduk(slug),
    penggunaSaatIni(),
  ]);
  if (!p) notFound();

  const lengkap = "varian" in p ? p : null;

  return (
    <>
      <div className="wadah pb-14 pt-5">
        <nav className="mb-4 text-[10.5px] text-tinta-lembut" aria-label="Breadcrumb">
          <Link href="/koleksi" className="hover:text-marun">Beranda</Link>
          <span className="mx-1.5">/</span>
          <Link href="/koleksi" className="hover:text-marun">Koleksi</Link>
          <span className="mx-1.5">/</span>
          <span>{p.nama}</span>
        </nav>
        <DetailProduk key={p.slug} p={p} role={pengguna?.role ?? "tamu"} />
      </div>

      {lengkap && lengkap.terkait.length > 0 && (
        <section className="bg-white py-12">
          <div className="wadah">
            <div className="mb-6 flex flex-wrap items-end justify-between gap-3">
              <h2 className="text-[26px] sm:text-[32px]">Lengkapi cerita Anda.</h2>
              <Link href="/koleksi" className="text-[11px] text-tinta hover:text-marun">Lihat koleksi lainnya →</Link>
            </div>
            <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
              {lengkap.terkait.map((t) => <KartuProduk key={t.id} p={t} />)}
            </div>
          </div>
        </section>
      )}
    </>
  );
}
