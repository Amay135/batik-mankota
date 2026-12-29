"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import type { ColumnDef } from "@tanstack/react-table";

import { api, pesanAksi } from "@/lib/api";
import { rupiah, tanggalJakarta } from "@/lib/format";
import {
  FILTER_PESANAN_KOSONG,
  STATUS_BAYAR,
  STATUS_PESANAN,
  STATUS_REFUND,
  kelasStatusPesanan,
  paramsPesananAdmin,
  type FilterPesananAdmin,
} from "@/lib/pesanan-admin";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import type {
  HalamanPesananAdmin,
  PesananAdmin,
  RingkasanPesananAdmin,
} from "@/types/skema";

import { DataTable } from "./data-table";
import { EmptyState, ErrorState } from "./keadaan";

// Sama dengan AdminPesananPagination.page_size di backend.
const PER_HALAMAN = 25;
const LABEL = "mb-1.5 block text-[11px] text-dash-text-muted";

function KartuStatistik({ label, nilai }: { label: string; nilai: string }) {
  return (
    <div className="panel-dasbor">
      <p className="text-[11px] uppercase tracking-wide text-dash-text-muted">{label}</p>
      <p className="mt-1 break-words font-serif text-[22px] leading-tight">{nilai}</p>
    </div>
  );
}

function MemuatTabel() {
  return (
    <div role="status" aria-label="Memuat pesanan" className="space-y-2">
      {Array.from({ length: 5 }, (_, i) => (
        <Skeleton key={i} className="h-9 w-full" />
      ))}
    </div>
  );
}

export function DaftarPesanan() {
  const [data, setData] = useState<HalamanPesananAdmin | null>(null);
  const [ringkasan, setRingkasan] = useState<RingkasanPesananAdmin | null>(null);
  const [memuat, setMemuat] = useState(true);
  const [galat, setGalat] = useState("");
  const [galatRingkasan, setGalatRingkasan] = useState("");
  const [halaman, setHalaman] = useState(1);
  const [cari, setCari] = useState("");
  const [filter, setFilter] = useState<FilterPesananAdmin>(FILTER_PESANAN_KOSONG);

  // Ketik cepat tidak membanjiri API; pencarian tetap di server.
  useEffect(() => {
    const timer = setTimeout(() => {
      const q = cari.trim();
      setFilter((f) => (f.q === q ? f : { ...f, q }));
    }, 300);
    return () => clearTimeout(timer);
  }, [cari]);

  useEffect(() => {
    setHalaman(1);
  }, [filter]);

  const muatRingkasan = useCallback(async () => {
    try {
      setRingkasan(await api<RingkasanPesananAdmin>("/admin/pesanan/ringkasan/"));
      setGalatRingkasan("");
    } catch (err) {
      setGalatRingkasan(pesanAksi(err) || "Gagal memuat ringkasan pesanan.");
    }
  }, []);

  const muat = useCallback(async () => {
    setMemuat(true);
    setGalat("");
    try {
      setData(
        await api<HalamanPesananAdmin>(
          `/admin/pesanan/?${paramsPesananAdmin(filter, halaman)}`,
        ),
      );
    } catch (err) {
      setGalat(pesanAksi(err) || "Gagal memuat pesanan.");
    } finally {
      setMemuat(false);
    }
  }, [filter, halaman]);

  useEffect(() => {
    void muat();
  }, [muat]);

  useEffect(() => {
    void muatRingkasan();
  }, [muatRingkasan]);

  function ubahFilter(kunci: keyof FilterPesananAdmin, nilai: string) {
    setFilter((f) => ({ ...f, [kunci]: nilai }));
  }

  const kolom: ColumnDef<PesananAdmin, unknown>[] = [
    {
      id: "nomor",
      header: "Nomor pesanan",
      cell: ({ row }) => (
        <Link
          href={`/dashboard/pesanan/${row.original.nomor}`}
          className="whitespace-nowrap font-medium hover:underline"
        >
          {row.original.nomor}
        </Link>
      ),
    },
    {
      id: "tanggal",
      header: "Tanggal",
      cell: ({ row }) => (
        <span className="whitespace-nowrap">{tanggalJakarta(row.original.dibuat)}</span>
      ),
    },
    {
      id: "pembeli",
      header: "Pembeli",
      cell: ({ row }) => row.original.nama_lengkap || "—",
    },
    {
      id: "total",
      header: "Total",
      cell: ({ row }) => (
        <span className="whitespace-nowrap">{rupiah(row.original.total)}</span>
      ),
    },
    {
      id: "pembayaran",
      header: "Pembayaran",
      cell: ({ row }) => (
        <>
          {row.original.status_bayar_label}
          {row.original.metode_label && (
            <span className="block text-[10.5px] text-dash-text-muted">
              {row.original.metode_label}
            </span>
          )}
          {row.original.perlu_refund && !row.original.refund_selesai_pada && (
            <span className="block text-[10.5px] font-medium text-marun">
              Perlu refund manual
            </span>
          )}
          {row.original.perlu_refund && row.original.refund_selesai_pada && (
            <span className="block text-[10.5px] text-dash-text-muted">
              Refund manual selesai
            </span>
          )}
        </>
      ),
    },
    {
      id: "status",
      header: "Status pesanan",
      cell: ({ row }) => (
        <span
          className={`inline-flex whitespace-nowrap rounded-full border px-2 py-0.5 text-[10.5px] ${
            kelasStatusPesanan(row.original.status ?? "")
          }`}
        >
          {row.original.status_label}
        </span>
      ),
    },
    {
      id: "pengiriman",
      header: "Status pengiriman",
      cell: ({ row }) => (
        <>
          {row.original.status_pengiriman_label || "Belum dikirim"}
          {row.original.resi && (
            <span className="block whitespace-nowrap text-[10.5px] text-dash-text-muted">
              Resi {row.original.resi}
            </span>
          )}
        </>
      ),
    },
    {
      id: "aksi",
      header: "Aksi",
      enableSorting: false,
      cell: ({ row }) => (
        <div className="flex justify-end">
          <Link
            href={`/dashboard/pesanan/${row.original.nomor}`}
            className="inline-flex h-8 items-center rounded-md border border-dash-border px-2.5 text-[11.5px] hover:bg-dash-bg-alt"
          >
            Detail
          </Link>
        </div>
      ),
    },
  ];

  const kosong = filter.q
    ? "Tidak ada pesanan yang cocok dengan pencarian."
    : "Belum ada pesanan online.";

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-2xl">Pesanan</h1>
        <p className="mt-1 text-[12px] text-dash-text-muted">
          Pesanan marketplace online. Transaksi kasir (POS) tidak ditampilkan di sini.
        </p>
      </header>

      {ringkasan && (
        <section aria-label="Ringkasan pesanan" className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
          <KartuStatistik label="Total pesanan" nilai={String(ringkasan.total)} />
          <KartuStatistik
            label="Menunggu pembayaran"
            nilai={String(ringkasan.menunggu_pembayaran)}
          />
          <KartuStatistik
            label="Perlu diproses"
            nilai={String(ringkasan.perlu_diproses)}
          />
          <KartuStatistik
            label="Dalam pengiriman"
            nilai={String(ringkasan.dalam_pengiriman)}
          />
          <KartuStatistik label="Selesai" nilai={String(ringkasan.selesai)} />
        </section>
      )}
      {galatRingkasan && <ErrorState pesan={galatRingkasan} />}

      <section className="panel-dasbor" aria-labelledby="judul-pesanan">
        <h2 id="judul-pesanan" className="font-sans text-[13px] font-semibold">
          Daftar pesanan
        </h2>
        <div className="mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
          <div className="sm:col-span-2">
            <label htmlFor="cari-pesanan" className={LABEL}>
              Cari nomor pesanan atau pembeli
            </label>
            <Input
              id="cari-pesanan"
              type="search"
              value={cari}
              onChange={(e) => setCari(e.target.value)}
              placeholder="Nomor pesanan atau nama pembeli..."
            />
          </div>
          <div>
            <label htmlFor="filter-status-pesanan" className={LABEL}>
              Status pesanan
            </label>
            <select
              id="filter-status-pesanan"
              className="input-dasbor"
              value={filter.status}
              onChange={(e) => ubahFilter("status", e.target.value)}
            >
              <option value="">Semua status</option>
              {STATUS_PESANAN.map((s) => (
                <option key={s.nilai} value={s.nilai}>
                  {s.label}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label htmlFor="filter-status-bayar" className={LABEL}>
              Status pembayaran
            </label>
            <select
              id="filter-status-bayar"
              className="input-dasbor"
              value={filter.status_bayar}
              onChange={(e) => ubahFilter("status_bayar", e.target.value)}
            >
              <option value="">Semua</option>
              {STATUS_BAYAR.map((s) => (
                <option key={s.nilai} value={s.nilai}>
                  {s.label}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label htmlFor="filter-status-refund" className={LABEL}>
              Status refund
            </label>
            <select
              id="filter-status-refund"
              className="input-dasbor"
              value={filter.status_refund}
              onChange={(e) => ubahFilter("status_refund", e.target.value)}
            >
              <option value="">Semua</option>
              {STATUS_REFUND.map((s) => (
                <option key={s.nilai} value={s.nilai}>
                  {s.label}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label htmlFor="filter-dari" className={LABEL}>
              Dari tanggal
            </label>
            <Input
              id="filter-dari"
              type="date"
              value={filter.dari}
              onChange={(e) => ubahFilter("dari", e.target.value)}
            />
          </div>
          <div>
            <label htmlFor="filter-sampai" className={LABEL}>
              Sampai tanggal
            </label>
            <Input
              id="filter-sampai"
              type="date"
              value={filter.sampai}
              onChange={(e) => ubahFilter("sampai", e.target.value)}
            />
          </div>
        </div>

        <div className="mt-4">
          {memuat ? (
            <MemuatTabel />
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
              kosong={kosong}
            />
          ) : (
            <EmptyState pesan={kosong} />
          )}
        </div>
      </section>
    </div>
  );
}
