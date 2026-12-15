"use client";

import { useEffect, useState } from "react";

import { api, pesanAksi } from "@/lib/api";
import { rupiah } from "@/lib/format";
import type { LaporanPenjualan } from "@/types/skema";

import { EmptyState } from "./keadaan";
import { GalatUlang, KartuKpi, TombolUnduh } from "./laporan-shared";
import { Skeleton } from "@/components/ui/skeleton";

const TANGGAL_PENDEK = new Intl.DateTimeFormat("id-ID", {
  day: "numeric",
  month: "short",
  timeZone: "Asia/Jakarta",
});
const BULAN_PENDEK = new Intl.DateTimeFormat("id-ID", {
  month: "short",
  year: "numeric",
  timeZone: "Asia/Jakarta",
});

function labelTanggal(iso: string, bulanan: boolean) {
  const tanggal = new Date(`${iso}T00:00:00+07:00`);
  return (bulanan ? BULAN_PENDEK : TANGGAL_PENDEK).format(tanggal);
}

function GrafikPenjualan({ data }: { data: LaporanPenjualan }) {
  const bulanan = data.granularitas === "bulanan";
  const maks = Math.max(...data.grafik.map((b) => b.omzet), 1);

  return (
    <div>
      <div className="overflow-x-auto">
        <div
          role="img"
          aria-label={`Grafik omzet penjualan ${data.dari} sampai ${data.sampai}`}
          className="flex h-44 min-w-[560px] items-end gap-1 border-b border-dash-border pb-1"
        >
          {data.grafik.map((b) => (
            <div
              key={b.tanggal}
              aria-hidden="true"
              title={`${labelTanggal(b.tanggal, bulanan)}: ${rupiah(b.omzet)} (${b.jumlah_transaksi} transaksi)`}
              className="min-w-[2px] flex-1 rounded-t-sm bg-dash-primary"
              style={{ height: `${Math.round((b.omzet / maks) * 100)}%` }}
            />
          ))}
        </div>
      </div>
      <div className="mt-2 flex justify-between text-[10.5px] text-dash-text-muted">
        <span>{labelTanggal(data.grafik[0].tanggal, bulanan)}</span>
        <span>{bulanan ? "per bulan" : "per hari"} · WIB</span>
        <span>{labelTanggal(data.grafik[data.grafik.length - 1].tanggal, bulanan)}</span>
      </div>
    </div>
  );
}

export function LaporanPenjualanTab({ query }: { query: string }) {
  const [data, setData] = useState<LaporanPenjualan | null>(null);
  const [galat, setGalat] = useState("");
  const [ulang, setUlang] = useState(0);

  useEffect(() => {
    let batal = false;
    setData(null);
    setGalat("");
    api<LaporanPenjualan>(`/laporan/penjualan/?${query}`)
      .then((hasil) => {
        if (!batal) setData(hasil);
      })
      .catch((err) => {
        if (!batal) setGalat(pesanAksi(err) || "Gagal memuat laporan penjualan.");
      });
    return () => {
      batal = true;
    };
  }, [query, ulang]);

  if (galat) return <GalatUlang pesan={galat} onUlang={() => setUlang((n) => n + 1)} />;
  if (!data) return <Skeleton className="h-64 w-full" />;

  const belumAda = data.jumlah_transaksi === 0;

  return (
    <div className="space-y-4">
      <section aria-label="Ringkasan penjualan" className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <KartuKpi label="Total omzet" nilai={rupiah(data.omzet)} />
        <KartuKpi label="Jumlah transaksi" nilai={String(data.jumlah_transaksi)} />
        <KartuKpi
          label="Rata-rata transaksi"
          nilai={rupiah(data.rata_rata_transaksi)}
        />
        <KartuKpi label="Total item terjual" nilai={String(data.total_item)} />
      </section>

      <section className="panel-dasbor" aria-labelledby="judul-grafik-penjualan">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div>
            <h2 id="judul-grafik-penjualan" className="font-sans text-[13px] font-semibold">
              Grafik penjualan
            </h2>
            <p className="mt-1 text-[11px] text-dash-text-muted">
              {labelTanggal(data.dari, false)} – {labelTanggal(data.sampai, false)} ·{" "}
              {data.granularitas === "bulanan" ? "agregat bulanan" : "agregat harian"}
            </p>
          </div>
          <TombolUnduh href={`/api/v1/laporan/penjualan/ekspor/?${query}`} />
        </div>
        <div className="mt-4">
          {belumAda ? (
            <EmptyState pesan="Belum ada penjualan pada periode ini. Coba pilih periode lain." />
          ) : (
            <GrafikPenjualan data={data} />
          )}
        </div>
      </section>

      <p className="text-[11px] text-dash-text-muted">
        Omzet dihitung dari total pesanan berstatus dibayar, diproses, dikirim, atau
        selesai. Pesanan menunggu pembayaran dan dibatalkan tidak dihitung. Tanggal
        memakai zona waktu Asia/Jakarta.
      </p>
    </div>
  );
}
