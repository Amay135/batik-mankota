"use client";

import { useEffect, useState } from "react";
import type { ColumnDef } from "@tanstack/react-table";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Skeleton } from "@/components/ui/skeleton";
import { api, pesanAksi } from "@/lib/api";
import { rupiah, waktuJakarta } from "@/lib/format";
import { OPSI_PERIODE, queryPeriode } from "@/lib/laporan";
import type {
  DetailRekonsiliasiShift,
  HalamanRekonsiliasiShift,
  RekonsiliasiShift,
} from "@/types/skema";

import { DataTable } from "./data-table";
import { EmptyState } from "./keadaan";
import {
  GalatUlang,
  LABEL_FILTER,
  MemuatTabel,
  TombolUnduh,
} from "./laporan-shared";

const PER_HALAMAN = 25;

function formatSelisih(nilai: number | null) {
  if (nilai === null) return "-";
  const tanda = nilai > 0 ? "+" : nilai < 0 ? "-" : "";
  return `${tanda}${rupiah(Math.abs(nilai))}`;
}

function DetailShift({
  detail,
  memuat,
  galat,
  onUlang,
}: {
  detail: DetailRekonsiliasiShift | null;
  memuat: boolean;
  galat: string;
  onUlang: () => void;
}) {
  if (galat) return <GalatUlang pesan={galat} onUlang={onUlang} />;
  if (memuat || !detail) return <MemuatTabel label="Memuat detail shift" />;

  const baris: [string, string][] = [
    ["Nama kasir", detail.kasir],
    ["Waktu mulai", waktuJakarta(detail.dibuka)],
    ["Waktu selesai", detail.ditutup ? waktuJakarta(detail.ditutup) : "Belum ditutup"],
    ["Status", detail.status_label],
    ["Modal kas awal", rupiah(detail.saldo_awal)],
    ["Total transaksi POS", `${detail.jumlah_transaksi} transaksi`],
    ["Total transaksi tunai", rupiah(detail.total_tunai)],
    ["Total transaksi QRIS", rupiah(detail.total_qris)],
    ["Total transaksi transfer bank", rupiah(detail.total_transfer)],
    ["Total penjualan POS", rupiah(detail.total_penjualan)],
    ["Pengeluaran kas tunai", rupiah(detail.pengeluaran_kas)],
    ["Kas tunai seharusnya", rupiah(detail.kas_seharusnya)],
    [
      "Kas tunai aktual",
      detail.kas_aktual === null ? "Belum dihitung" : rupiah(detail.kas_aktual),
    ],
    ["Selisih kas", formatSelisih(detail.selisih)],
  ];

  return (
    <div className="space-y-4">
      <dl className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
        {baris.map(([label, nilai]) => (
          <div key={label} className="rounded border border-dash-border p-3">
            <dt className="text-[10.5px] uppercase tracking-wide text-dash-text-muted">
              {label}
            </dt>
            <dd className="mt-1 text-[13px] font-medium break-words">{nilai}</dd>
          </div>
        ))}
      </dl>
      <p className="text-[11px] text-dash-text-muted">
        Kas seharusnya = modal awal + penerimaan tunai − pengeluaran kas tunai. QRIS
        dan transfer bank tidak masuk laci kas. Selisih = kas aktual − kas
        seharusnya.
      </p>

      <div>
        <h3 className="font-sans text-[12.5px] font-semibold">
          Transaksi POS pada shift ini
        </h3>
        {detail.transaksi.length === 0 ? (
          <EmptyState pesan="Belum ada transaksi POS pada shift ini." />
        ) : (
          <div className="mt-2 overflow-x-auto">
            <table className="w-full min-w-[480px] text-[12px]">
              <thead>
                <tr className="border-b border-dash-border text-left text-[11px] text-dash-text-muted">
                  <th className="py-2 pr-2">Nomor</th>
                  <th className="py-2 pr-2">Waktu</th>
                  <th className="py-2 pr-2">Metode</th>
                  <th className="py-2 text-right">Total</th>
                </tr>
              </thead>
              <tbody>
                {detail.transaksi.map((t) => (
                  <tr key={t.nomor} className="border-b border-dash-border">
                    <td className="whitespace-nowrap py-2 pr-2">{t.nomor}</td>
                    <td className="whitespace-nowrap py-2 pr-2">
                      {waktuJakarta(t.dibuat)}
                    </td>
                    <td className="py-2 pr-2">{t.metode_label}</td>
                    <td className="whitespace-nowrap py-2 text-right">
                      {rupiah(t.total)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <div>
        <h3 className="font-sans text-[12.5px] font-semibold">
          Pengeluaran kas tunai
        </h3>
        {detail.pengeluaran.length === 0 ? (
          <EmptyState pesan="Tidak ada pengeluaran kas tunai pada shift ini." />
        ) : (
          <div className="mt-2 overflow-x-auto">
            <table className="w-full min-w-[420px] text-[12px]">
              <thead>
                <tr className="border-b border-dash-border text-left text-[11px] text-dash-text-muted">
                  <th className="py-2 pr-2">Waktu</th>
                  <th className="py-2 pr-2">Keterangan</th>
                  <th className="py-2 text-right">Jumlah</th>
                </tr>
              </thead>
              <tbody>
                {detail.pengeluaran.map((e) => (
                  <tr key={e.id} className="border-b border-dash-border">
                    <td className="whitespace-nowrap py-2 pr-2">
                      {waktuJakarta(e.waktu)}
                    </td>
                    <td className="py-2 pr-2">{e.keterangan}</td>
                    <td className="whitespace-nowrap py-2 text-right">
                      {rupiah(e.jumlah)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}

export function RekonsiliasiShiftTab() {
  const [periode, setPeriode] = useState<string>("30-hari");
  const [dari, setDari] = useState("");
  const [sampai, setSampai] = useState("");
  const [status, setStatus] = useState("");
  const [halaman, setHalaman] = useState(1);
  const [data, setData] = useState<HalamanRekonsiliasiShift | null>(null);
  const [memuat, setMemuat] = useState(true);
  const [galat, setGalat] = useState("");
  const [ulang, setUlang] = useState(0);
  const [pilihId, setPilihId] = useState<number | null>(null);
  const [detail, setDetail] = useState<DetailRekonsiliasiShift | null>(null);
  const [memuatDetail, setMemuatDetail] = useState(false);
  const [galatDetail, setGalatDetail] = useState("");
  const [ulangDetail, setUlangDetail] = useState(0);

  useEffect(() => {
    setHalaman(1);
  }, [periode, dari, sampai, status]);

  const queryDasar = queryPeriode(periode, dari, sampai);
  const params = new URLSearchParams(queryDasar ?? "");
  if (status) params.set("status", status);
  params.set("page", String(halaman));
  params.set("per_halaman", String(PER_HALAMAN));
  const query = queryDasar ? params.toString() : null;

  useEffect(() => {
    if (!query) {
      setData(null);
      setMemuat(false);
      return;
    }
    let batal = false;
    setMemuat(true);
    setGalat("");
    api<HalamanRekonsiliasiShift>(`/laporan/shift/?${query}`)
      .then((hasil) => {
        if (!batal) setData(hasil);
      })
      .catch((err) => {
        if (!batal) setGalat(pesanAksi(err) || "Gagal memuat rekonsiliasi shift.");
      })
      .finally(() => {
        if (!batal) setMemuat(false);
      });
    return () => {
      batal = true;
    };
  }, [query, ulang]);

  useEffect(() => {
    if (pilihId === null) {
      setDetail(null);
      return;
    }
    let batal = false;
    setMemuatDetail(true);
    setGalatDetail("");
    api<DetailRekonsiliasiShift>(`/laporan/shift/${pilihId}/`)
      .then((hasil) => {
        if (!batal) setDetail(hasil);
      })
      .catch((err) => {
        if (!batal) {
          setGalatDetail(pesanAksi(err) || "Gagal memuat detail shift.");
        }
      })
      .finally(() => {
        if (!batal) setMemuatDetail(false);
      });
    return () => {
      batal = true;
    };
  }, [pilihId, ulangDetail]);

  const kolom: ColumnDef<RekonsiliasiShift, unknown>[] = [
    {
      id: "kasir",
      header: "Kasir",
      cell: ({ row }) => row.original.kasir,
    },
    {
      id: "dibuka",
      header: "Dibuka",
      cell: ({ row }) => (
        <span className="whitespace-nowrap">
          {waktuJakarta(row.original.dibuka)}
        </span>
      ),
    },
    {
      id: "ditutup",
      header: "Ditutup",
      cell: ({ row }) => (
        <span className="whitespace-nowrap">
          {row.original.ditutup ? waktuJakarta(row.original.ditutup) : "-"}
        </span>
      ),
    },
    {
      id: "status",
      header: "Status",
      cell: ({ row }) => row.original.status_label,
    },
    {
      id: "saldo_awal",
      header: "Modal awal",
      cell: ({ row }) => (
        <span className="whitespace-nowrap">{rupiah(row.original.saldo_awal)}</span>
      ),
    },
    {
      id: "tunai",
      header: "Tunai",
      cell: ({ row }) => (
        <span className="whitespace-nowrap">{rupiah(row.original.total_tunai)}</span>
      ),
    },
    {
      id: "qris",
      header: "QRIS",
      cell: ({ row }) => (
        <span className="whitespace-nowrap">{rupiah(row.original.total_qris)}</span>
      ),
    },
    {
      id: "transfer",
      header: "Transfer",
      cell: ({ row }) => (
        <span className="whitespace-nowrap">
          {rupiah(row.original.total_transfer)}
        </span>
      ),
    },
    {
      id: "penjualan",
      header: "Total penjualan",
      cell: ({ row }) => (
        <span className="whitespace-nowrap">
          {rupiah(row.original.total_penjualan)}
        </span>
      ),
    },
    {
      id: "pengeluaran",
      header: "Pengeluaran",
      cell: ({ row }) => (
        <span className="whitespace-nowrap">
          {rupiah(row.original.pengeluaran_kas)}
        </span>
      ),
    },
    {
      id: "seharusnya",
      header: "Kas seharusnya",
      cell: ({ row }) => (
        <span className="whitespace-nowrap">
          {rupiah(row.original.kas_seharusnya)}
        </span>
      ),
    },
    {
      id: "aktual",
      header: "Kas aktual",
      cell: ({ row }) => (
        <span className="whitespace-nowrap">
          {row.original.kas_aktual === null
            ? "-"
            : rupiah(row.original.kas_aktual)}
        </span>
      ),
    },
    {
      id: "selisih",
      header: "Selisih",
      cell: ({ row }) => (
        <span className="whitespace-nowrap">
          {formatSelisih(row.original.selisih)}
        </span>
      ),
    },
    {
      id: "aksi",
      header: "",
      cell: ({ row }) => (
        <Button
          type="button"
          variant="outline"
          size="sm"
          className="h-8 whitespace-nowrap px-3 text-[11.5px]"
          onClick={() => {
            setUlangDetail((n) => n + 1);
            setPilihId(pilihId === row.original.id ? null : row.original.id);
          }}
        >
          {pilihId === row.original.id ? "Tutup detail" : "Lihat detail"}
        </Button>
      ),
    },
  ];

  return (
    <div className="space-y-4">
      <section className="panel-dasbor" aria-label="Filter rekonsiliasi shift">
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <div>
            <Label htmlFor="shift-periode" className={LABEL_FILTER}>
              Periode
            </Label>
            <select
              id="shift-periode"
              className="input-dasbor"
              value={periode}
              onChange={(e) => setPeriode(e.target.value)}
            >
              {OPSI_PERIODE.map((opsi) => (
                <option key={opsi.nilai} value={opsi.nilai}>
                  {opsi.label}
                </option>
              ))}
            </select>
          </div>
          {periode === "custom" && (
            <>
              <div>
                <Label htmlFor="shift-dari" className={LABEL_FILTER}>
                  Dari tanggal
                </Label>
                <Input
                  id="shift-dari"
                  type="date"
                  value={dari}
                  onChange={(e) => setDari(e.target.value)}
                />
              </div>
              <div>
                <Label htmlFor="shift-sampai" className={LABEL_FILTER}>
                  Sampai tanggal
                </Label>
                <Input
                  id="shift-sampai"
                  type="date"
                  value={sampai}
                  onChange={(e) => setSampai(e.target.value)}
                />
              </div>
            </>
          )}
          <div>
            <Label htmlFor="shift-status" className={LABEL_FILTER}>
              Status shift
            </Label>
            <select
              id="shift-status"
              className="input-dasbor"
              value={status}
              onChange={(e) => setStatus(e.target.value)}
            >
              <option value="">Semua status</option>
              <option value="terbuka">Terbuka</option>
              <option value="tertutup">Ditutup</option>
            </select>
          </div>
        </div>
        <p className="mt-2 text-[11px] text-dash-text-muted">
          Tanggal mengikuti waktu buka shift (Asia/Jakarta). Transaksi online tidak
          masuk rekonsiliasi shift POS.
        </p>
      </section>
      {query && (
        <div className="flex justify-end">
          <TombolUnduh href={`/api/v1/laporan/shift/ekspor/?${query}`} />
        </div>
      )}

      {!query ? (
        <EmptyState pesan="Pilih tanggal awal dan akhir untuk rentang custom." />
      ) : galat ? (
        <GalatUlang pesan={galat} onUlang={() => setUlang((n) => n + 1)} />
      ) : memuat && !data ? (
        <Skeleton className="h-64 w-full" />
      ) : !data ? (
        <EmptyState pesan="Belum ada shift kasir." />
      ) : (
        <>
          <section className="panel-dasbor" aria-labelledby="judul-shift">
            <h2 id="judul-shift" className="font-sans text-[13px] font-semibold">
              Rekonsiliasi shift kasir
            </h2>
            <p className="mt-1 text-[11px] text-dash-text-muted">
              {data.count} shift sesuai filter.
            </p>
            <div className="mt-4">
              {memuat ? (
                <MemuatTabel label="Memuat shift kasir" />
              ) : (
                <DataTable
                  kolom={kolom}
                  data={data.results}
                  total={data.count}
                  halaman={halaman}
                  perHalaman={PER_HALAMAN}
                  onHalaman={setHalaman}
                  kosong="Tidak ada shift kasir pada filter ini."
                />
              )}
            </div>
          </section>

          {pilihId !== null && (
            <section className="panel-dasbor" aria-labelledby="judul-detail-shift">
              <h2
                id="judul-detail-shift"
                className="font-sans text-[13px] font-semibold"
              >
                Detail rekonsiliasi shift
              </h2>
              <div className="mt-4">
                <DetailShift
                  detail={detail}
                  memuat={memuatDetail}
                  galat={galatDetail}
                  onUlang={() => setUlangDetail((n) => n + 1)}
                />
              </div>
            </section>
          )}
        </>
      )}
    </div>
  );
}
