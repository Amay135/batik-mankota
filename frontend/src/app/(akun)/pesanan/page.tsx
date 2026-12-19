import type { Metadata } from "next";
import Link from "next/link";
import { redirect } from "next/navigation";

import { apiServer, penggunaSaatIni } from "@/lib/api-server";
import { rupiah, tanggalJakarta } from "@/lib/format";
import type { Pesanan } from "@/types/pesanan";

export const metadata: Metadata = { title: "Pesanan Saya" };

export default async function HalamanDaftarPesanan() {
  const pengguna = await penggunaSaatIni();
  if (!pengguna) redirect("/masuk");
  if (pengguna.role !== "user") redirect("/403");
  const daftar = (await apiServer<Pesanan[] | null>("/pesanan/")) ?? [];

  return (
    <div className="wadah pb-20 pt-10">
      <p className="text-[10px] font-medium uppercase tracking-[0.14em] text-tinta-lembut">Akun</p>
      <h1 className="mt-3 text-[42px] leading-[1.05]">Pesanan saya</h1>

      {daftar.length === 0 ? (
        <div className="mt-8 rounded-md border border-garis bg-white p-8 text-center text-[12px]">
          <p className="text-tinta-lembut">Belum ada pesanan.</p>
          <Link href="/koleksi" className="tombol-marun mt-4 inline-flex">Mulai belanja</Link>
        </div>
      ) : (
        <ul className="mt-8 space-y-3">
          {daftar.map((p) => (
            <li key={p.nomor}>
              <Link
                href={`/pesanan/${p.nomor}`}
                className="block rounded-md border border-garis bg-white p-5 text-[12px] transition-colors hover:border-marun"
              >
                <div className="flex items-start justify-between gap-4">
                  <div>
                    <p className="font-mono text-[11px] text-tinta-lembut">{p.nomor} · {tanggalJakarta(p.dibuat)}</p>
                    <p className="mt-1.5 font-semibold">
                      {p.item[0]?.nama}
                      {p.item.length > 1 && <span className="font-normal text-tinta-lembut"> + {p.item.length - 1} produk lainnya</span>}
                    </p>
                  </div>
                  <span className={`shrink-0 text-[11px] font-semibold ${p.status === "dibatalkan" ? "text-tinta-lembut" : "text-marun"}`}>
                    {p.status_label}
                  </span>
                </div>
                <div className="mt-3 flex items-baseline justify-between border-t border-garis pt-3">
                  <span className="text-tinta-lembut">Total</span>
                  <span className="text-[16px] font-semibold">{rupiah(p.total)}</span>
                </div>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
