"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import type { ColumnDef } from "@tanstack/react-table";

import { api, pesanAksi } from "@/lib/api";
import { rupiah, tanggalJakarta } from "@/lib/format";
import { STATUS_PENGADAAN } from "@/lib/pengadaan-keuangan";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import type { HalamanPemasok, HalamanPengadaan, Pengadaan } from "@/types/skema";

import { DataTable } from "./data-table";
import { EmptyState, ErrorState } from "./keadaan";

const PER_HALAMAN = 25;

export function DaftarPengadaan() {
  const [data, setData] = useState<HalamanPengadaan | null>(null);
  const [pemasok, setPemasok] = useState<HalamanPemasok["results"]>([]);
  const [memuat, setMemuat] = useState(true);
  const [galat, setGalat] = useState("");
  const [cari, setCari] = useState("");
  const [q, setQ] = useState("");
  const [status, setStatus] = useState("");
  const [supplier, setSupplier] = useState("");
  const [halaman, setHalaman] = useState(1);

  useEffect(() => {
    const timer = setTimeout(() => {
      setQ(cari.trim());
      setHalaman(1);
    }, 300);
    return () => clearTimeout(timer);
  }, [cari]);

  useEffect(() => {
    api<HalamanPemasok>("/pengadaan/pemasok/?per_halaman=200")
      .then((hasil) => setPemasok(hasil.results))
      .catch(() => setPemasok([]));
  }, []);

  const muat = useCallback(async () => {
    setMemuat(true);
    setGalat("");
    const params = new URLSearchParams({ page: String(halaman) });
    if (q) params.set("q", q);
    if (status) params.set("status", status);
    if (supplier) params.set("supplier", supplier);
    try {
      setData(await api<HalamanPengadaan>(`/pengadaan/pesanan/?${params}`));
    } catch (err) {
      setGalat(pesanAksi(err) || "Gagal memuat pengadaan.");
    } finally {
      setMemuat(false);
    }
  }, [halaman, q, status, supplier]);

  useEffect(() => {
    void muat();
  }, [muat]);

  const kolom: ColumnDef<Pengadaan, unknown>[] = [
    {
      id: "nomor",
      header: "Nomor",
      cell: ({ row }) => (
        <Link
          href={`/dashboard/pengadaan/${row.original.id}`}
          className="font-medium underline-offset-2 hover:underline"
        >
          {row.original.nomor}
        </Link>
      ),
    },
    {
      id: "supplier",
      header: "Pemasok",
      cell: ({ row }) => row.original.supplier_nama,
    },
    {
      id: "tanggal",
      header: "Tanggal",
      cell: ({ row }) => (
        <span className="whitespace-nowrap">{tanggalJakarta(row.original.tanggal)}</span>
      ),
    },
    {
      id: "total",
      header: "Total",
      cell: ({ row }) => <span className="whitespace-nowrap">{rupiah(row.original.total)}</span>,
    },
    {
      id: "diterima",
      header: "Diterima",
      cell: ({ row }) => (
        <span className="whitespace-nowrap">
          {row.original.jumlah_diterima}/{row.original.jumlah_item}
        </span>
      ),
    },
    {
      id: "status",
      header: "Status",
      cell: ({ row }) => row.original.status_label,
    },
    {
      id: "aksi",
      header: "Aksi",
      enableSorting: false,
      cell: ({ row }) => (
        <div className="flex justify-end">
          <Link
            href={`/dashboard/pengadaan/${row.original.id}`}
            className="inline-flex h-8 items-center rounded-md border border-dash-border px-2.5 text-[11.5px] hover:bg-dash-bg-alt"
          >
            Detail
          </Link>
        </div>
      ),
    },
  ];

  const ekspor = new URLSearchParams({ periode: "tahun-ini" });
  if (status) ekspor.set("status", status);
  if (supplier) ekspor.set("supplier", supplier);
  if (q) ekspor.set("q", q);

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl">Pengadaan</h1>
          <p className="mt-1 text-[12px] text-dash-text-muted">
            Pesanan pembelian ke pemasok. Stok baru bertambah setelah penerimaan
            barang dicatat.
          </p>
        </div>
        <div className="flex gap-2">
          <a
            href={`/api/v1/laporan/pengadaan/ekspor/?${ekspor}`}
            download
            className="tombol-sekunder h-9 px-3 text-[11.5px]"
          >
            Unduh CSV
          </a>
          <Link href="/dashboard/pengadaan/tambah" className="tombol-utama h-9 px-3 text-[11.5px]">
            Buat pengadaan
          </Link>
        </div>
      </header>

      <section className="panel-dasbor" aria-labelledby="judul-pengadaan">
        <h2 id="judul-pengadaan" className="font-sans text-[13px] font-semibold">
          Daftar pengadaan
        </h2>
        <div className="mb-3 mt-3 flex flex-wrap gap-2">
          <Input
            type="search"
            value={cari}
            onChange={(e) => setCari(e.target.value)}
            placeholder="Cari nomor atau pemasok..."
            aria-label="Cari pengadaan"
            className="max-w-md"
          />
          <select
            className="input-dasbor max-w-[190px]"
            value={status}
            onChange={(e) => {
              setStatus(e.target.value);
              setHalaman(1);
            }}
            aria-label="Filter status pengadaan"
          >
            <option value="">Semua status</option>
            {STATUS_PENGADAAN.map((s) => (
              <option key={s.nilai} value={s.nilai}>
                {s.label}
              </option>
            ))}
          </select>
          <select
            className="input-dasbor max-w-[220px]"
            value={supplier}
            onChange={(e) => {
              setSupplier(e.target.value);
              setHalaman(1);
            }}
            aria-label="Filter pemasok"
          >
            <option value="">Semua pemasok</option>
            {pemasok.map((p) => (
              <option key={p.id} value={p.id}>
                {p.nama}
              </option>
            ))}
          </select>
        </div>
        {memuat ? (
          <div role="status" aria-label="Memuat pengadaan" className="space-y-2">
            {Array.from({ length: 5 }, (_, i) => (
              <Skeleton key={i} className="h-9 w-full" />
            ))}
          </div>
        ) : galat ? (
          <ErrorState pesan={galat} />
        ) : data ? (
          <DataTable
            kolom={kolom}
            data={data.results}
            total={data.count}
            halaman={halaman}
            perHalaman={PER_HALAMAN}
            onHalaman={setHalaman}
            kosong="Tidak ada pengadaan sesuai filter."
          />
        ) : (
          <EmptyState pesan="Belum ada pengadaan." />
        )}
      </section>
    </div>
  );
}
