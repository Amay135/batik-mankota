"use client";

import { createPortal } from "react-dom";
import { useCallback, useEffect, useRef, useState } from "react";

import { ApiError, api, pesanGalat } from "@/lib/api";
import { rupiah } from "@/lib/format";
import {
  ambilProdukKasir,
  pesanGalatKasir,
  varianDariKatalog,
  varianDariScan,
  type VarianJual,
} from "@/lib/kasir";
import { ekstrakTokenScan } from "@/lib/pemindai";
import type { DataKategori } from "@/types/katalog";
import type { ProdukKasir, VarianScan } from "@/types/skema";

import { PlusIcon, ScanIcon, SearchIcon } from "./icons";

type Props = {
  onTambah: (varian: VarianJual) => void;
  diKeranjang: Record<number, number>;
  /** Berubah setelah transaksi sukses agar stok dimuat ulang dari server. */
  segarkan: number;
};

const PER_HALAMAN = 24;

export default function PanelProduk({ onTambah, diKeranjang, segarkan }: Props) {
  const [query, setQuery] = useState("");
  const [cari, setCari] = useState("");
  const [kategori, setKategori] = useState("");
  const [daftarKategori, setDaftarKategori] = useState<DataKategori["kategori"]>(
    [],
  );
  const [produk, setProduk] = useState<ProdukKasir[]>([]);
  const [jumlah, setJumlah] = useState(0);
  const [halaman, setHalaman] = useState(1);
  const [totalHalaman, setTotalHalaman] = useState(1);
  const [memuat, setMemuat] = useState(true);
  const [memuatLagi, setMemuatLagi] = useState(false);
  const [galat, setGalat] = useState("");
  const [pesan, setPesan] = useState("");
  const [pilihProduk, setPilihProduk] = useState<ProdukKasir | null>(null);
  const [hasilScan, setHasilScan] = useState<VarianScan | null>(null);
  const [galatScan, setGalatScan] = useState("");
  const [memindai, setMemindai] = useState(false);
  const sedangMemindai = useRef(false);
  const permintaan = useRef(0);
  const inputRef = useRef<HTMLInputElement>(null);

  // Scanner USB/Bluetooth mengetik ke input yang fokus lalu mengirim Enter.
  useEffect(() => {
    inputRef.current?.focus();
  }, []);

  useEffect(() => {
    const timer = setTimeout(() => setCari(query.trim()), 300);
    return () => clearTimeout(timer);
  }, [query]);

  useEffect(() => {
    let aktif = true;
    api<DataKategori>("/katalog/kategori/")
      .then((d) => {
        if (aktif) setDaftarKategori(d.kategori);
      })
      .catch(() => {
        // Filter kategori opsional; kegagalannya tidak menutup katalog.
      });
    return () => {
      aktif = false;
    };
  }, []);

  const muatHalaman = useCallback(
    async (halamanBaru: number, ganti: boolean) => {
      const nomor = ++permintaan.current;
      if (ganti) {
        setMemuat(true);
        setGalat("");
      } else {
        setMemuatLagi(true);
      }
      const params = new URLSearchParams({
        page: String(halamanBaru),
        per_halaman: String(PER_HALAMAN),
      });
      if (cari) params.set("q", cari);
      if (kategori) params.set("kategori", kategori);
      try {
        const data = await ambilProdukKasir(params);
        if (nomor !== permintaan.current) return;
        setProduk((lama) =>
          ganti ? data.results : [...lama, ...data.results],
        );
        setJumlah(data.count);
        setHalaman(halamanBaru);
        setTotalHalaman(Math.max(1, Math.ceil(data.count / PER_HALAMAN)));
      } catch (err) {
        if (nomor !== permintaan.current) return;
        setGalat(pesanGalatKasir(err, "Gagal memuat produk."));
        if (ganti) setProduk([]);
      } finally {
        if (nomor === permintaan.current) {
          setMemuat(false);
          setMemuatLagi(false);
        }
      }
    },
    [cari, kategori],
  );

  useEffect(() => {
    void muatHalaman(1, true);
  }, [muatHalaman, segarkan]);

  function tambah(v: VarianJual): boolean {
    const sudah = diKeranjang[v.varianId] ?? 0;
    if (v.stok <= 0 || sudah >= v.stok) {
      setPesan(
        `Stok ${v.nama} (${v.warnaLabel}/${v.ukuranLabel}) tidak mencukupi. Tersedia ${v.stok}.`,
      );
      return false;
    }
    onTambah(v);
    setPesan(`${v.nama} (${v.sku}) ditambahkan.`);
    return true;
  }

  async function pindai() {
    const token = ekstrakTokenScan(query);
    if (!token) {
      inputRef.current?.focus();
      return;
    }
    if (sedangMemindai.current) return;
    sedangMemindai.current = true;
    setMemindai(true);
    setGalatScan("");
    setPesan("");
    setHasilScan(null);
    try {
      const varian = await api<VarianScan>(
        `/kasir/varian/${encodeURIComponent(token)}/`,
      );
      setHasilScan(varian);
      setQuery("");
    } catch (err) {
      if (err instanceof ApiError) {
        if (err.status === 409) {
          setGalatScan("Varian tidak aktif dan tidak bisa dijual.");
        } else if (err.status === 404) {
          // Bukan barcode: biarkan hasil pencarian katalog tetap tampil bila cocok.
          const teks = query.trim().toLowerCase();
          const cocokKatalog = produk.some(
            (p) =>
              p.nama.toLowerCase().includes(teks) ||
              p.varian.some((v) => v.sku.toLowerCase().includes(teks)),
          );
          if (!cocokKatalog) {
            setGalatScan("Barcode tidak ditemukan.");
          }
        } else {
          setGalatScan(pesanGalat(err.data) || "Gagal memindai barcode.");
        }
      } else {
        setGalatScan("Gagal memindai barcode.");
      }
    } finally {
      sedangMemindai.current = false;
      setMemindai(false);
      inputRef.current?.focus();
    }
  }

  function tambahHasilScan() {
    if (!hasilScan) return;
    const berhasil = tambah(varianDariScan(hasilScan));
    if (berhasil) {
      setHasilScan(null);
      setQuery("");
    }
  }

  function bukaProduk(p: ProdukKasir) {
    const aktif = p.varian.filter((v) => v.stok > 0);
    if (aktif.length === 0) {
      setPesan(`Stok ${p.nama} habis.`);
      return;
    }
    if (p.varian.length === 1) {
      tambah(varianDariKatalog(p, p.varian[0]));
      return;
    }
    setPilihProduk(p);
  }

  const adaFilter = cari !== "" || kategori !== "";

  return (
    <section>
      <form
        className="flex gap-2.5"
        onSubmit={(e) => {
          e.preventDefault();
          void pindai();
        }}
      >
        <label className="flex h-[38px] flex-1 items-center gap-2 rounded-[7px] border border-[#e8dfcf] bg-white px-3 text-[#8a7f73]">
          <SearchIcon size={16} />
          <input
            ref={inputRef}
            aria-label="Cari atau pindai barcode"
            className="flex-1 border-0 bg-transparent text-xs text-[#2b2420] outline-none"
            placeholder="Cari produk, SKU, atau pindai barcode..."
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
        </label>
        <button
          type="submit"
          disabled={memindai}
          className="flex h-[38px] cursor-pointer items-center gap-1.5 rounded-[7px] border border-[#e8dfcf] bg-white px-4 font-semibold text-[#6b2430] disabled:cursor-wait disabled:opacity-60"
        >
          <ScanIcon size={16} /> {memindai ? "Memindai..." : "Pindai"}
        </button>
      </form>

      {memindai && (
        <p role="status" className="mt-2 text-[10.5px] text-[#8a7f73]">
          Mencari varian...
        </p>
      )}
      {galatScan && (
        <p role="alert" className="mt-2 text-[10.5px] font-medium text-[#6b2430]">
          {galatScan}
        </p>
      )}
      {pesan && (
        <p role="status" className="mt-2 text-[10.5px] text-[#8a7f73]">
          {pesan}
        </p>
      )}

      {hasilScan && (
        <div className="mt-3 flex items-center justify-between gap-3 rounded-lg border border-[#6b2430]/30 bg-[#f7efe6] px-3 py-2.5">
          <div className="min-w-0">
            <div className="text-[12px] font-semibold">{hasilScan.nama}</div>
            <div className="text-[10px] text-[#8a7f73]">
              {hasilScan.sku} · {hasilScan.warna} · {hasilScan.ukuran}
            </div>
            <div className="mt-0.5 text-[11px] font-semibold">
              {rupiah(hasilScan.harga)} · stok {hasilScan.stok}
            </div>
          </div>
          <button
            type="button"
            onClick={tambahHasilScan}
            disabled={hasilScan.stok <= 0}
            className="shrink-0 rounded-md border-0 bg-[#6b2430] px-3 py-2 text-[11px] font-semibold text-white disabled:cursor-not-allowed disabled:opacity-50"
          >
            Tambah
          </button>
        </div>
      )}

      <div className="mb-2.5 mt-3.5 flex flex-wrap gap-2">
        <button
          type="button"
          onClick={() => setKategori("")}
          className={`cursor-pointer rounded-md border px-3.5 py-1.5 text-[11px] ${
            kategori === ""
              ? "border-[#6b2430] bg-[#6b2430] text-white"
              : "border-[#e8dfcf] bg-white text-[#2b2420]"
          }`}
        >
          Semua
        </button>
        {daftarKategori.map((k) => (
          <button
            key={k.slug}
            type="button"
            onClick={() => setKategori(k.slug)}
            className={`cursor-pointer rounded-md border px-3.5 py-1.5 text-[11px] ${
              kategori === k.slug
                ? "border-[#6b2430] bg-[#6b2430] text-white"
                : "border-[#e8dfcf] bg-white text-[#2b2420]"
            }`}
          >
            {k.label_pendek || k.nama}
          </button>
        ))}
      </div>

      <div className="mb-2.5 flex justify-between text-[10.5px] text-[#8a7f73]">
        <span>{memuat ? "Memuat produk..." : `${jumlah} produk tersedia`}</span>
        <span>Harga & stok dari server</span>
      </div>

      {galat ? (
        <div
          role="alert"
          className="rounded-lg border border-[#e8dfcf] bg-white p-6 text-center text-[11px] text-[#6b2430]"
        >
          <p className="mb-2">{galat}</p>
          <button
            type="button"
            onClick={() => void muatHalaman(1, true)}
            className="cursor-pointer rounded-md border border-[#e8dfcf] bg-white px-3 py-1.5 font-semibold"
          >
            Coba lagi
          </button>
        </div>
      ) : memuat && produk.length === 0 ? (
        <div
          role="status"
          className="grid grid-cols-3 gap-3"
          aria-label="Memuat produk"
        >
          {[0, 1, 2].map((i) => (
            <div
              key={i}
              className="h-[190px] animate-pulse rounded-lg border border-[#e8dfcf] bg-white"
            />
          ))}
        </div>
      ) : produk.length === 0 ? (
        <p className="rounded-lg border border-[#e8dfcf] bg-white p-8 text-center text-[11px] text-[#8a7f73]">
          {adaFilter
            ? "Tidak ada produk yang cocok dengan pencarian atau kategori ini."
            : "Belum ada produk aktif yang dapat dijual."}
        </p>
      ) : (
        <>
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
            {produk.map((p) => {
              const habis = p.stok_total <= 0;
              return (
                <article
                  key={p.id}
                  className="rounded-lg border border-[#e8dfcf] bg-white px-2 pb-2.5 pt-2"
                >
                  <div
                    className="relative mb-2 aspect-[1/0.82] overflow-hidden rounded-md bg-[#f5efe3]"
                    style={{ background: p.foto_utama ? undefined : "#ede4d4" }}
                  >
                    {p.foto_utama && (
                      // eslint-disable-next-line @next/next/no-img-element
                      <img
                        className="absolute inset-0 size-full object-cover"
                        src={p.foto_utama}
                        alt={p.nama}
                        onError={(e) => (e.currentTarget.style.display = "none")}
                      />
                    )}
                  </div>
                  <div className="text-[9.5px] text-[#8a7f73]">
                    {String(
                      (p.kategori as { nama?: string }).nama ?? "",
                    )}{" "}
                    · {p.varian.length} varian
                  </div>
                  <div className="my-[3px] line-clamp-2 text-[13px] font-bold">
                    {p.nama}
                  </div>
                  <div className="mb-2 text-xs font-semibold">
                    {rupiah(p.harga)}
                  </div>
                  <div className="flex items-center justify-between text-[10px] text-[#8a7f73]">
                    <span>{habis ? "Stok habis" : `Stok ${p.stok_total}`}</span>
                    <button
                      type="button"
                      disabled={habis}
                      className="grid size-6 cursor-pointer place-items-center rounded-md border-0 bg-[#f5efe3] text-[#6b2430] disabled:cursor-not-allowed disabled:opacity-40"
                      onClick={() => bukaProduk(p)}
                      aria-label={`Tambah ${p.nama}`}
                    >
                      <PlusIcon size={14} />
                    </button>
                  </div>
                </article>
              );
            })}
          </div>

          {halaman < totalHalaman && (
            <div className="mt-3 text-center">
              <button
                type="button"
                disabled={memuatLagi}
                onClick={() => void muatHalaman(halaman + 1, false)}
                className="cursor-pointer rounded-md border border-[#e8dfcf] bg-white px-4 py-2 text-[11px] font-semibold text-[#6b2430] disabled:cursor-wait disabled:opacity-60"
              >
                {memuatLagi
                  ? "Memuat..."
                  : `Muat produk lain (${halaman}/${totalHalaman})`}
              </button>
            </div>
          )}
        </>
      )}

      <div className="mt-3.5 flex justify-between px-1 text-[10px] text-[#8a7f73]">
        <span>F2 Cari produk</span>
        <span>F4 Pilih pelanggan</span>
        <span>F8 Bayar transaksi</span>
      </div>

      {pilihProduk &&
        createPortal(
          <div
            className="fixed inset-0 z-50 grid place-items-center bg-black/45 p-4"
            onClick={() => setPilihProduk(null)}
          >
            <div
              role="dialog"
              aria-modal="true"
              aria-label={`Pilih varian ${pilihProduk.nama}`}
              className="max-h-[85vh] w-full max-w-[420px] overflow-y-auto rounded-xl border border-[#e8dfcf] bg-white p-5 text-[#2b2420]"
              onClick={(e) => e.stopPropagation()}
            >
              <div className="mb-1 flex items-start justify-between gap-3">
                <div>
                  <h2 className="text-[14px] font-semibold">{pilihProduk.nama}</h2>
                  <p className="text-[11px] text-[#8a7f73]">
                    {rupiah(pilihProduk.harga)} · pilih warna & ukuran
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => setPilihProduk(null)}
                  aria-label="Tutup pilih varian"
                  className="cursor-pointer border-0 bg-transparent text-lg leading-none text-[#8a7f73]"
                >
                  ×
                </button>
              </div>
              <div className="mt-3 space-y-2">
                {pilihProduk.varian.map((v) => {
                  const di = diKeranjang[v.id] ?? 0;
                  const penuh = v.stok <= 0 || di >= v.stok;
                  return (
                    <button
                      key={v.id}
                      type="button"
                      disabled={penuh}
                      onClick={() => {
                        if (tambah(varianDariKatalog(pilihProduk, v))) {
                          setPilihProduk(null);
                          inputRef.current?.focus();
                        }
                      }}
                      className="flex w-full cursor-pointer items-center justify-between gap-3 rounded-lg border border-[#e8dfcf] bg-white px-3 py-2.5 text-left text-[11px] hover:bg-[#faf6ee] disabled:cursor-not-allowed disabled:opacity-50"
                    >
                      <span>
                        <span className="block font-semibold">
                          {v.warna_label} · {v.ukuran_label}
                        </span>
                        <span className="block text-[10px] text-[#8a7f73]">
                          {v.sku}
                          {di > 0 ? ` · ${di} di keranjang` : ""}
                        </span>
                      </span>
                      <span className="text-right">
                        <span className="block font-semibold">{rupiah(pilihProduk.harga)}</span>
                        <span className="block text-[10px] text-[#8a7f73]">
                          {v.stok <= 0 ? "Habis" : `Stok ${v.stok}`}
                        </span>
                      </span>
                    </button>
                  );
                })}
              </div>
            </div>
          </div>,
          document.body,
        )}
    </section>
  );
}
