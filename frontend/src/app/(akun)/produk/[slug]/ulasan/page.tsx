
import Link from "next/link";
import { notFound, redirect } from "next/navigation";

import { apiServer, penggunaSaatIni } from "@/lib/api-server";
import type { ProdukDetail } from "@/types/katalog";

type UlasanProduk = {
  id: number;
  nama: string;
  rating: number;
  teks: string;
  dibuat: string;
};

type ProdukDenganUlasan = ProdukDetail & {
  ulasan: UlasanProduk[];
};

type Props = {
  params: Promise<{ slug: string }>;
};

export default async function HalamanUlasan({ params }: Props) {
  const { slug } = await params;

  if (!(await penggunaSaatIni())) {
    redirect(`/masuk?next=${encodeURIComponent(`/produk/${slug}/ulasan`)}`);
  }

  const produk = await apiServer<ProdukDenganUlasan | null>(
    `/katalog/produk/${slug}/`
  );

  if (!produk) notFound();

  return (
    <main className="wadah min-h-screen pb-16 pt-8">
      <Link
        href={`/produk/${slug}`}
        className="text-sm text-marun hover:underline"
      >
         Kembali ke Detail Produk
      </Link>

      <div className="mt-6 border-b border-garis pb-6">
        <p className="text-sm text-tinta-lembut">{produk.nama}</p>
        <h1 className="mt-2 font-serif text-3xl">
          Semua Ulasan Pelanggan
        </h1>

        <div className="mt-3 flex items-center gap-2">
          <span className="text-xl font-semibold">{produk.rating}</span>
          <span className="text-sm text-tinta-lembut">
            ({produk.jumlah_ulasan} ulasan)
          </span>
        </div>
      </div>

      <div className="mt-6 space-y-6">
        {produk.ulasan?.length ? (
          produk.ulasan.map((u) => (
            <article
              key={u.id}
              className="border-b border-garis pb-5"
            >
              <p className="text-sm font-semibold">{u.nama}</p>

              <div className="mt-1 flex items-center gap-3">
                <div className="flex text-emas">
                  {"★".repeat(u.rating)}
                  <span className="text-garis">
                    {"★".repeat(5 - u.rating)}
                  </span>
                </div>

                <span className="text-xs text-tinta-lembut">
                  {new Date(u.dibuat).toLocaleDateString("id-ID")}
                </span>
              </div>

              {u.teks && (
                <p className="mt-3 text-sm leading-relaxed text-tinta-lembut">
                  {u.teks}
                </p>
              )}
            </article>
          ))
        ) : (
          <p className="text-sm text-tinta-lembut">
            Belum ada ulasan untuk produk ini.
          </p>
        )}
      </div>
    </main>
  );
}
