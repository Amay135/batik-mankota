"use client";

import { Heart, Minus, Plus, RefreshCw, ShieldCheck, ShoppingBag, Star, Truck } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useMemo, useState } from "react";

import { Ornamen } from "@/components/ui/ornamen";
import { SeniProduk } from "@/components/ui/seni-produk";
import { ApiError } from "@/lib/api";
import { NAMA_WARNA, rupiah, WARNA_HEX } from "@/lib/format";
import { batasJumlah } from "@/lib/stok";
import type { ProdukDetail, ProdukTamuDetail, Ukuran, Varian } from "@/types/katalog";

import { useKeranjang } from "./keranjang-konteks";

const URUTAN_UKURAN: Ukuran[] = ["S", "M", "L", "XL", "XXL", "ALL"];

type Props = {
  p: ProdukDetail | ProdukTamuDetail;
  role: "admin" | "kasir" | "user" | "tamu";
};

export function DetailProduk({ p, role }: Props) {
  const router = useRouter();
  const { tambah } = useKeranjang();

  // Respons tamu tidak memuat varian/terkait/rating; `lengkap` menandai data khusus pengguna login.
  const lengkap = "varian" in p ? p : null;
  const tamu = role === "tamu";
  const bolehBeli = role === "user";
  const tersedia = (v: Varian) => (v.stok !== undefined ? v.stok > 0 : v.status_stok !== "Habis");

  const daftarVarian = lengkap?.varian ?? [];
  const warnaList = useMemo(() => [...new Set(daftarVarian.map((v) => v.warna))], [daftarVarian]);
  const [warna, setWarna] = useState(p.warna_utama);
  const ukuranWarna = useMemo(
    () => daftarVarian.filter((v) => v.warna === warna).sort((a, b) => URUTAN_UKURAN.indexOf(a.ukuran) - URUTAN_UKURAN.indexOf(b.ukuran)),
    [daftarVarian, warna],
  );
  const awal = ukuranWarna.find((v) => v.ukuran === "L" && tersedia(v)) ?? ukuranWarna.find(tersedia) ?? ukuranWarna[0];
  const [ukuran, setUkuran] = useState<Ukuran>(awal?.ukuran ?? "ALL");
  const [jumlah, setJumlah] = useState(1);
  const [foto, setFoto] = useState(0);
  const [suka, setSuka] = useState(false);
  const [proses, setProses] = useState<"" | "tambah" | "beli">("");
  const [pesan, setPesan] = useState<{ jenis: "ok" | "galat"; teks: string } | null>(null);

  const varian = ukuranWarna.find((v) => v.ukuran === ukuran) ?? ukuranWarna[0];
  const satuUkuran = ukuranWarna.length === 1 && ukuranWarna[0].ukuran === "ALL";
  const habis = !varian || !tersedia(varian);

  function gantiWarna(w: typeof warna) {
    setWarna(w);
    const daftar = daftarVarian.filter((v) => v.warna === w);
    const sama = daftar.find((v) => v.ukuran === ukuran && tersedia(v)) ?? daftar.find(tersedia) ?? daftar[0];
    setUkuran(sama?.ukuran ?? "ALL");
    setJumlah(1);
    setPesan(null);
  }

  async function simpan(mode: "tambah" | "beli") {
    if (!varian) return;
    setProses(mode); setPesan(null);
    try {
      await tambah(varian.id, jumlah);
      if (mode === "beli") router.push("/checkout");
      else setPesan({ jenis: "ok", teks: "Ditambahkan ke keranjang." });
    } catch (e) {
      setPesan({ jenis: "galat", teks: e instanceof ApiError ? e.message : "Gagal menambahkan ke keranjang." });
    } finally {
      setProses("");
    }
  }

  const rating = lengkap ? Number(lengkap.rating) : 0;
  const kunciLogin = `/masuk?next=${encodeURIComponent(`/produk/${p.slug}`)}`;

  return (
    <div className="grid grid-cols-1 gap-8 lg:grid-cols-[1.12fr_1fr] lg:gap-12">
      {/* Galeri */}
      <div>
        <div className="relative aspect-[1/1.02] overflow-hidden rounded-[4px] bg-krem-gelap">
          <SeniProduk motif={p.motif} bentuk={p.bentuk} warna={warna} jenis={p.foto[foto]?.jenis ?? "depan"} foto={p.foto[foto]?.url} />
          {bolehBeli && (
            <button onClick={() => setSuka((s) => !s)} aria-label="Simpan ke favorit" aria-pressed={suka}
              className="absolute right-3 top-3 flex h-8 w-8 items-center justify-center rounded-full bg-white shadow-sm">
              <Heart size={15} className={suka ? "fill-marun text-marun" : "text-tinta"} />
            </button>
          )}
        </div>
        <div className="mt-2.5 grid grid-cols-4 gap-2.5">
          {p.foto.map((f, i) => (
            <button key={i} onClick={() => setFoto(i)} aria-label={`Foto ${f.jenis}`}
              className={`aspect-[1/0.82] overflow-hidden rounded-[3px] border-2 ${i === foto ? "border-marun" : "border-transparent"}`}>
              <SeniProduk motif={p.motif} bentuk={p.bentuk} warna={warna} jenis={f.jenis} foto={f.url} />
            </button>
          ))}
        </div>
        {lengkap && (
          <div className="mt-6 flex gap-3">
            <Ornamen size={18} className="mt-1 shrink-0" />
            <div>
              <p className="font-serif text-[19px] leading-tight">{lengkap.cerita_judul}</p>
              <p className="mt-1 max-w-[460px] text-[11px] leading-relaxed text-tinta-lembut">{lengkap.cerita_isi}</p>
            </div>
          </div>
        )}
      </div>

      {/* Info */}
      <div>
        <div className="flex items-center justify-between text-[10px] font-medium uppercase tracking-[0.1em] text-tinta-lembut">
          <span>
            {tamu
              ? `${p.kategori.nama}${p.teknik_label ? ` · ${p.teknik_label}` : ""}`
              : `${p.kategori.nama} · Koleksi ${lengkap?.koleksi}`}
          </span>
          {lengkap && (
            <span className={lengkap.tersedia ? "text-[#4D6B3F]" : "text-marun"}>{lengkap.tersedia ? "Tersedia" : "Habis"}</span>
          )}
        </div>
        <h1 className="mt-3 text-[30px] leading-[1.08] tracking-tight sm:text-[38px]">{p.nama}</h1>
        {lengkap && (
          <div className="mt-3 flex items-center gap-2 text-[11px] text-tinta-lembut">
            <span className="flex" aria-label={`Rating ${lengkap.rating} dari 5`}>
              {[1, 2, 3, 4, 5].map((i) => (
                <Star key={i} size={11} className={i <= Math.round(rating) ? "fill-emas text-emas" : "text-garis"} />
              ))}
            </span>
            <span>{lengkap.rating} ({lengkap.jumlah_ulasan} ulasan) · {lengkap.terjual} terjual</span>
          </div>
        )}
        <p className="mt-4 text-[26px] font-semibold tracking-tight">{rupiah(p.harga)}</p>
        <p className="mt-3 max-w-[440px] text-[12px] leading-relaxed text-tinta-lembut">{p.deskripsi}</p>

        {tamu && (
          <dl className="mt-5 grid grid-cols-2 gap-x-4 gap-y-2 border-t border-garis pt-4 text-[11.5px]">
            <div><dt className="text-tinta-lembut">Kategori</dt><dd className="font-semibold">{p.kategori.nama}</dd></div>
            <div><dt className="text-tinta-lembut">Motif</dt><dd className="font-semibold">{p.motif ?? "—"}</dd></div>
            <div><dt className="text-tinta-lembut">Teknik</dt><dd className="font-semibold">{p.teknik_label}</dd></div>
            <div><dt className="text-tinta-lembut">Bentuk</dt><dd className="font-semibold">{p.bentuk}</dd></div>
            <div><dt className="text-tinta-lembut">Warna utama</dt><dd className="font-semibold">{NAMA_WARNA[p.warna_utama] ?? p.warna_utama}</dd></div>
          </dl>
        )}

        {lengkap && (
          <>
            <div className="mt-5 border-t border-garis pt-4">
              <p className="mb-2 text-[11.5px]"><span className="text-tinta-lembut">Warna:</span> <span className="font-semibold">{NAMA_WARNA[warna] ?? warna}</span></p>
              <div className="flex gap-2.5">
                {warnaList.map((w) => (
                  <button key={w} onClick={() => gantiWarna(w)} aria-label={NAMA_WARNA[w]} aria-pressed={w === warna}
                    className={`h-[22px] w-[22px] rounded-full border border-black/10 ring-offset-2 ring-offset-krem ${w === warna ? "ring-2 ring-marun" : ""}`}
                    style={{ background: WARNA_HEX[w] }} />
                ))}
              </div>
            </div>

            {!satuUkuran && (
              <div className="mt-5">
                <div className="mb-2 flex items-center justify-between text-[11.5px]">
                  <p><span className="text-tinta-lembut">Pilih Ukuran:</span> <span className="font-semibold">{ukuran}</span></p>
                  <a href="#" className="text-[10.5px] text-tinta-lembut underline underline-offset-2 hover:text-marun">Panduan ukuran</a>
                </div>
                <div className="flex gap-2">
                  {ukuranWarna.map((v) => (
                    <button key={v.id} disabled={!tersedia(v)} onClick={() => { setUkuran(v.ukuran); setJumlah(1); setPesan(null); }}
                      aria-pressed={v.ukuran === ukuran}
                      className={`h-9 w-[52px] rounded border text-[12px] transition-colors ${
                        v.ukuran === ukuran ? "border-marun bg-marun text-krem"
                        : !tersedia(v) ? "cursor-not-allowed border-garis bg-transparent text-tinta-lembut/40 line-through"
                        : "border-garis bg-white hover:border-marun"}`}>
                      {v.ukuran}
                    </button>
                  ))}
                </div>
              </div>
            )}
            {varian && (
              <p className="mt-3 flex items-center gap-1.5 text-[10.5px] text-tinta-lembut">
                <span className={`h-1.5 w-1.5 rounded-full ${habis ? "bg-marun" : "bg-[#4D8A3F]"}`} />
                {habis ? "Stok habis" : varian.stok !== undefined ? `Tersedia ${varian.stok} pcs${satuUkuran ? "" : ` untuk ukuran ${varian.ukuran}`}` : varian.status_stok} · SKU {varian.sku}
              </p>
            )}
          </>
        )}

        <div className="mt-5 flex flex-wrap gap-3">
          {bolehBeli && (
            <div className="flex h-10 w-[104px] items-center justify-between rounded-md border border-garis bg-white px-2">
              <button aria-label="Kurangi" disabled={jumlah <= 1} onClick={() => setJumlah((j) => j - 1)} className="p-1 disabled:opacity-30"><Minus size={13} /></button>
              <span className="text-[12px]" aria-live="polite">{jumlah}</span>
              <button aria-label="Tambah" disabled={!varian || jumlah >= batasJumlah(varian)} onClick={() => setJumlah((j) => j + 1)} className="p-1 disabled:opacity-30"><Plus size={13} /></button>
            </div>
          )}
          {bolehBeli && (
            <button className="tombol-marun flex-1" disabled={habis || !!proses} onClick={() => simpan("tambah")}>
              <ShoppingBag size={14} /> {proses === "tambah" ? "Menambahkan..." : "Tambah ke Keranjang"}
            </button>
          )}
        </div>
        {bolehBeli && (
          <button className="tombol-putih mt-2.5 w-full" disabled={habis || !!proses} onClick={() => simpan("beli")}>Beli Sekarang</button>
        )}
        {tamu && (
          <Link href={kunciLogin} className="tombol-marun mt-5 flex w-full items-center justify-center gap-2">
            <ShoppingBag size={14} /> Masuk untuk membeli
          </Link>
        )}
        {pesan && (
          <p role="status" className={`mt-2.5 text-[11.5px] ${pesan.jenis === "ok" ? "text-[#4D6B3F]" : "text-marun"}`}>{pesan.teks}</p>
        )}

        <ul className="mt-5 space-y-2 text-[11px] text-tinta-lembut">
          <li className="flex items-center gap-2.5"><Truck size={13} /> Dikirim dalam 1–2 hari kerja dari Surakarta</li>
          <li className="flex items-center gap-2.5"><RefreshCw size={13} /> Tukar ukuran tersedia 7 hari setelah diterima</li>
          <li className="flex items-center gap-2.5"><ShieldCheck size={13} /> Produk autentik · Pembayaran aman</li>
        </ul>

        {lengkap && (
          <div className="mt-5">
            {[["Bahan & Detail", lengkap.bahan_detail], ["Cara Perawatan", lengkap.perawatan]].map(([judul, isi]) => (
              <details key={judul} open className="border-t border-garis py-3">
                <summary className="cursor-pointer list-none text-[12px] font-semibold">{judul}</summary>
                <p className="mt-2 text-[11px] leading-relaxed text-tinta-lembut">{isi}</p>
              </details>
            ))}
          </div>
        )}
      </div>

      {lengkap && (
        <section className="mt-8 border-t border-garis pt-8 lg:col-span-2">
          <div className="flex items-center justify-between">
            <h2 className="font-serif text-2xl">Ulasan Pelanggan</h2>
            {lengkap.jumlah_ulasan > 3 && (
              <Link
                href={`/produk/${lengkap.slug}/ulasan`}
                className="text-sm text-marun hover:underline"
              >
                Lihat Semua Ulasan
              </Link>
            )}
          </div>

          <div className="mt-4 flex items-center gap-2">
            <span className="text-xl font-semibold">{lengkap.rating}</span>
            <div className="flex">
              {[1, 2, 3, 4, 5].map((i) => (
                <Star
                  key={i}
                  size={15}
                  className={i <= Math.round(rating) ? "fill-emas text-emas" : "text-garis"}
                />
              ))}
            </div>
            <span className="text-sm text-tinta-lembut">
              ({lengkap.jumlah_ulasan} ulasan)
            </span>
          </div>

          <div className="mt-6 space-y-5">
            {lengkap.ulasan?.length ? (
              lengkap.ulasan.slice(0, 3).map((u) => (
                <article key={u.id} className="border-b border-garis pb-5">
                  <p className="font-semibold text-sm">{u.nama}</p>
                  <div className="mt-1 flex items-center gap-2">
                    <div className="flex">
                      {[1, 2, 3, 4, 5].map((i) => (
                        <Star
                          key={i}
                          size={13}
                          className={i <= u.rating ? "fill-emas text-emas" : "text-garis"}
                        />
                      ))}
                    </div>
                    <span className="text-xs text-tinta-lembut">
                      {new Date(u.dibuat).toLocaleDateString("id-ID")}
                    </span>
                  </div>
                  {u.teks && (
                    <p className="mt-2 text-sm leading-relaxed text-tinta-lembut">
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

          {lengkap.jumlah_ulasan > 3 && (
            <Link
              href={`/produk/${lengkap.slug}/ulasan`}
              className="mt-5 inline-block text-sm font-semibold text-marun hover:underline"
            >
              Lihat Semua {lengkap.jumlah_ulasan} Ulasan
            </Link>
          )}
        </section>
      )}
    </div>
  );
}
