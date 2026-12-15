"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { ApiError, api, pesanGalat } from "@/lib/api";
import { rupiah } from "@/lib/format";
import { ekstrakTokenScan } from "@/lib/pemindai";
import type { VarianScan } from "@/types/skema";
import { CATEGORIES, PRODUCTS } from "./data";
import { PlusIcon, ScanIcon, SearchIcon } from "./icons";

type Props = {
  onAdd: (id: number) => void;
  onScan: (varian: VarianScan) => void;
};

function pesanPindai(err: unknown): string {
  if (err instanceof ApiError) {
    if (err.status === 409) return "Varian tidak aktif dan tidak bisa dijual.";
    if (err.status === 404) return "Barcode tidak ditemukan.";
    return pesanGalat(err.data) || "Gagal memindai barcode.";
  }
  return "Gagal memindai barcode.";
}

export default function PanelProduk({ onAdd, onScan }: Props) {
  const [category, setCategory] = useState("Semua");
  const [query, setQuery] = useState("");
  const [hasilScan, setHasilScan] = useState<VarianScan | null>(null);
  const [galatScan, setGalatScan] = useState("");
  const [pesan, setPesan] = useState("");
  const [memindai, setMemindai] = useState(false);
  const sedangMemindai = useRef(false);
  const inputRef = useRef<HTMLInputElement>(null);

  // Scanner USB/Bluetooth mengetik ke input yang fokus lalu mengirim Enter.
  useEffect(() => {
    inputRef.current?.focus();
  }, []);

  const products = useMemo(
    () =>
      PRODUCTS.filter(
        (p) =>
          (category === "Semua" || p.cat === category) &&
          p.name.toLowerCase().includes(query.toLowerCase())
      ),
    [category, query]
  );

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
        `/kasir/varian/${encodeURIComponent(token)}/`
      );
      setHasilScan(varian);
      setQuery("");
    } catch (err) {
      setGalatScan(pesanPindai(err));
    } finally {
      sedangMemindai.current = false;
      setMemindai(false);
    }
  }

  function tambahKeKeranjang() {
    if (!hasilScan) return;
    onScan(hasilScan);
    setPesan(`${hasilScan.nama} (${hasilScan.sku}) ditambahkan.`);
    setHasilScan(null);
    setQuery("");
    inputRef.current?.focus();
  }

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
            onClick={tambahKeKeranjang}
            className="shrink-0 rounded-md border-0 bg-[#6b2430] px-3 py-2 text-[11px] font-semibold text-white"
          >
            Tambah
          </button>
        </div>
      )}

      <div className="mb-2.5 mt-3.5 flex gap-2">
        {CATEGORIES.map((c) => (
          <button
            key={c}
            onClick={() => setCategory(c)}
            className={`cursor-pointer rounded-md border px-3.5 py-1.5 text-[11px] ${
              c === category
                ? "border-[#6b2430] bg-[#6b2430] text-white"
                : "border-[#e8dfcf] bg-white text-[#2b2420]"
            }`}
          >
            {c}
          </button>
        ))}
      </div>

      <div className="mb-2.5 flex justify-between text-[10.5px] text-[#8a7f73]">
        <span>{products.length} produk tersedia</span>
        <span>Harga retail · Cabang Laweyan</span>
      </div>

      <div className="grid grid-cols-3 gap-3">
        {products.map((p) => (
          <article key={p.id} className="rounded-lg border border-[#e8dfcf] bg-white px-2 pb-2.5 pt-2">
            <div className="relative mb-2 aspect-[1/0.82] overflow-hidden rounded-md" style={{ background: p.tone }}>
              <img
                className="absolute inset-0 size-full object-cover"
                src={p.img}
                alt={p.name}
                onError={(e) => (e.currentTarget.style.display = "none")}
              />
            </div>
            <div className="text-[9.5px] text-[#8a7f73]">{p.cat} · {p.type}</div>
            <div className="my-[3px] text-[13px] font-bold">{p.name}</div>
            <div className="mb-2 text-xs font-semibold">{rupiah(p.price)}</div>
            <div className="flex items-center justify-between text-[10px] text-[#8a7f73]">
              <span>Stok {p.stock}</span>
              <button
                className="grid size-6 cursor-pointer place-items-center rounded-md border-0 bg-[#f5efe3] text-[#6b2430]"
                onClick={() => onAdd(p.id)}
                aria-label={`Tambah ${p.name}`}
              >
                <PlusIcon size={14} />
              </button>
            </div>
          </article>
        ))}
      </div>

      <div className="mt-3.5 flex justify-between px-1 text-[10px] text-[#8a7f73]">
        <span>F2 Cari produk</span>
        <span>F4 Pilih pelanggan</span>
        <span>F8 Bayar transaksi</span>
      </div>
    </section>
  );
}
