"use client";

import { useEffect, useState } from "react";

import { api, pesanAksi } from "@/lib/api";
import { rupiah } from "@/lib/format";
import { OPSI_PERIODE, persenDecimal, queryPeriode } from "@/lib/laporan";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Skeleton } from "@/components/ui/skeleton";
import type { GrafikKeuangan, RingkasanKeuangan } from "@/types/skema";

import { EmptyState, ErrorState } from "./keadaan";
import { GalatUlang, KartuKpi, LABEL_FILTER, TombolUnduh } from "./laporan-shared";

const PECAHAN = [
  { nilai: "auto", label: "Otomatis" },
  { nilai: "harian", label: "Harian" },
  { nilai: "mingguan", label: "Mingguan" },
  { nilai: "bulanan", label: "Bulanan" },
  { nilai: "tahunan", label: "Tahunan" },
] as const;

const LABEL_TANGGAL = new Intl.DateTimeFormat("id-ID", {
  day: "numeric",
  month: "short",
  year: "numeric",
  timeZone: "Asia/Jakarta",
});

function labelTanggal(iso: string) {
  return LABEL_TANGGAL.format(new Date(`${iso}T00:00:00+07:00`));
}

function GrafikKeuanganBatang({ data }: { data: GrafikKeuangan[] }) {
  const maks = Math.max(
    ...data.flatMap((b) => [
      b.penjualan,
      b.pembelian_diterima,
      b.pengeluaran,
    ]),
    1,
  );
  return (
    <div>
      <div className="overflow-x-auto">
        <div
          role="img"
          aria-label="Grafik penjualan, pembelian diterima, dan pengeluaran per periode"
          className="flex h-48 min-w-[560px] items-end gap-2 border-b border-dash-border pb-1"
        >
          {data.map((b) => (
            <div key={b.tanggal} className="flex min-w-[14px] flex-1 items-end gap-0.5">
              <span
                title={`Penjualan ${labelTanggal(b.tanggal)}: ${rupiah(b.penjualan)}`}
                className="flex-1 rounded-t-sm bg-dash-primary"
                style={{ height: `${Math.round((b.penjualan / maks) * 100)}%` }}
              />
              <span
                title={`Pembelian diterima ${labelTanggal(b.tanggal)}: ${rupiah(b.pembelian_diterima)}`}
                className="flex-1 rounded-t-sm bg-[#A0602F]"
                style={{ height: `${Math.round((b.pembelian_diterima / maks) * 100)}%` }}
              />
              <span
                title={`Pengeluaran ${labelTanggal(b.tanggal)}: ${rupiah(b.pengeluaran)}`}
                className="flex-1 rounded-t-sm bg-[#6B7280]"
                style={{ height: `${Math.round((b.pengeluaran / maks) * 100)}%` }}
              />
            </div>
          ))}
        </div>
      </div>
      <div className="mt-2 flex flex-wrap items-center gap-4 text-[10.5px] text-dash-text-muted">
        <span className="flex items-center gap-1">
          <span className="inline-block h-2 w-2 rounded-sm bg-dash-primary" /> Penjualan
        </span>
        <span className="flex items-center gap-1">
          <span className="inline-block h-2 w-2 rounded-sm bg-[#A0602F]" /> Pembelian
          diterima
        </span>
        <span className="flex items-center gap-1">
          <span className="inline-block h-2 w-2 rounded-sm bg-[#6B7280]" /> Pengeluaran
        </span>
      </div>
    </div>
  );
}

export function RingkasanKeuanganDasbor() {
  const [data, setData] = useState<RingkasanKeuangan | null>(null);
  const [galat, setGalat] = useState("");
  const [periode, setPeriode] = useState<string>("bulan-ini");
  const [dari, setDari] = useState("");
  const [sampai, setSampai] = useState("");
  const [pecahan, setPecahan] = useState<string>("auto");
  const [ulang, setUlang] = useState(0);

  const queryPeriodeString = queryPeriode(periode, dari, sampai);
  const query = queryPeriodeString
    ? `${queryPeriodeString}&pecahan=${pecahan}`
    : null;

  useEffect(() => {
    if (!query) {
      setData(null);
      return;
    }
    let batal = false;
    setGalat("");
    setData(null);
    api<RingkasanKeuangan>(`/laporan/keuangan/?${query}`)
      .then((hasil) => {
        if (!batal) setData(hasil);
      })
      .catch((err) => {
        if (!batal) setGalat(pesanAksi(err) || "Gagal memuat ringkasan keuangan.");
      });
    return () => {
      batal = true;
    };
  }, [query, ulang]);

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl">Keuangan</h1>
          <p className="mt-1 text-[12px] text-dash-text-muted">
            Ringkasan dari transaksi yang benar-benar tercatat. Angka yang belum
            tersedia tidak ditaksir.
          </p>
        </div>
        {query && (
          <TombolUnduh href={`/api/v1/laporan/keuangan/ekspor/?${query}`} />
        )}
      </header>

      <section className="panel-dasbor" aria-label="Filter keuangan">
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <div>
            <Label htmlFor="keuangan-periode" className={LABEL_FILTER}>
              Periode
            </Label>
            <select
              id="keuangan-periode"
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
          <div>
            <Label htmlFor="keuangan-pecahan" className={LABEL_FILTER}>
              Rekap
            </Label>
            <select
              id="keuangan-pecahan"
              className="input-dasbor"
              value={pecahan}
              onChange={(e) => setPecahan(e.target.value)}
            >
              {PECAHAN.map((opsi) => (
                <option key={opsi.nilai} value={opsi.nilai}>
                  {opsi.label}
                </option>
              ))}
            </select>
          </div>
          {periode === "custom" && (
            <>
              <div>
                <Label htmlFor="keuangan-dari" className={LABEL_FILTER}>
                  Dari tanggal
                </Label>
                <Input
                  id="keuangan-dari"
                  type="date"
                  value={dari}
                  onChange={(e) => setDari(e.target.value)}
                />
              </div>
              <div>
                <Label htmlFor="keuangan-sampai" className={LABEL_FILTER}>
                  Sampai tanggal
                </Label>
                <Input
                  id="keuangan-sampai"
                  type="date"
                  value={sampai}
                  onChange={(e) => setSampai(e.target.value)}
                />
              </div>
            </>
          )}
        </div>
      </section>

      {!query ? (
        <EmptyState pesan="Pilih tanggal awal dan akhir untuk rentang custom." />
      ) : galat ? (
        <GalatUlang pesan={galat} onUlang={() => setUlang((n) => n + 1)} />
      ) : !data ? (
        <Skeleton className="h-64 w-full" />
      ) : (
        <>
          <section aria-label="Ringkasan keuangan" className="space-y-2">
            <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
              <KartuKpi
                label="Total penjualan"
                nilai={rupiah(data.penjualan)}
                catatan={`POS ${rupiah(data.penjualan_pos)} · Online ${rupiah(data.penjualan_online)}`}
              />
              <KartuKpi
                label="Nilai PO"
                nilai={rupiah(data.nilai_po)}
                catatan="Seluruh item yang diajukan"
              />
              <KartuKpi
                label="Pembelian diterima"
                nilai={rupiah(data.pembelian_diterima)}
                catatan="Qty diterima × harga beli"
              />
              <KartuKpi
                label="Pengeluaran operasional"
                nilai={rupiah(data.pengeluaran_operasional)}
                catatan="Hanya yang dikonfirmasi"
              />
            </div>
            <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
              <KartuKpi
                label="Belum diterima"
                nilai={rupiah(data.pembelian_belum_diterima)}
                catatan="Sisa PO yang masih berjalan"
              />
              <KartuKpi
                label="Sisa dibatalkan"
                nilai={rupiah(data.pembelian_dibatalkan)}
                catatan="PO yang ditutup sebagian"
              />
              <KartuKpi
                label="Pemasukan tercatat"
                nilai={rupiah(data.pemasukan_tercatat)}
              />
              <KartuKpi
                label="Laba kotor"
                nilai={rupiah(data.laba_kotor)}
                catatan={`HPP ${rupiah(data.total_hpp)} · margin ${persenDecimal(data.margin_persen)}`}
              />
            </div>
            {!data.hpp_lengkap && (
              <p role="status" className="galat-dasbor mt-2">
                HPP belum lengkap: {data.item_tanpa_hpp} item dari{" "}
                {data.transaksi_tanpa_hpp} transaksi belum memiliki snapshot HPP (Rp0)
                dan tidak diganti harga modal saat ini.
              </p>
            )}
          </section>

          <section className="panel-dasbor" aria-labelledby="judul-grafik-keuangan">
            <h2 id="judul-grafik-keuangan" className="font-sans text-[13px] font-semibold">
              Grafik keuangan
            </h2>
            <p className="mt-1 text-[11px] text-dash-text-muted">
              {labelTanggal(data.dari)} – {labelTanggal(data.sampai)} · rekap{" "}
              {data.pecahan}
            </p>
            <div className="mt-4">
              <GrafikKeuanganBatang data={data.grafik} />
            </div>
          </section>

          <section className="panel-dasbor" aria-labelledby="judul-rekap-keuangan">
            <h2 id="judul-rekap-keuangan" className="font-sans text-[13px] font-semibold">
              Rekap {data.pecahan}
            </h2>
            <div className="mt-3 max-h-[420px] overflow-auto">
              <table className="w-full min-w-[720px] text-[12px]">
                <thead className="sticky top-0 bg-dash-surface">
                  <tr className="border-b border-dash-border text-left text-[11px] text-dash-text-muted">
                    <th className="py-2 pr-2">Tanggal</th>
                    <th className="py-2 pr-2 text-right">Penjualan</th>
                    <th className="py-2 pr-2 text-right">Nilai PO</th>
                    <th className="py-2 pr-2 text-right">Diterima</th>
                    <th className="py-2 pr-2 text-right">Belum diterima</th>
                    <th className="py-2 pr-2 text-right">Dibatalkan</th>
                    <th className="py-2 text-right">Pengeluaran</th>
                  </tr>
                </thead>
                <tbody>
                  {data.grafik.map((b) => (
                    <tr key={b.tanggal} className="border-b border-dash-border">
                      <td className="whitespace-nowrap py-2 pr-2">{labelTanggal(b.tanggal)}</td>
                      <td className="whitespace-nowrap py-2 pr-2 text-right">
                        {rupiah(b.penjualan)}
                      </td>
                      <td className="whitespace-nowrap py-2 pr-2 text-right">
                        {rupiah(b.nilai_po)}
                      </td>
                      <td className="whitespace-nowrap py-2 pr-2 text-right">
                        {rupiah(b.pembelian_diterima)}
                      </td>
                      <td className="whitespace-nowrap py-2 pr-2 text-right">
                        {rupiah(b.pembelian_belum_diterima)}
                      </td>
                      <td className="whitespace-nowrap py-2 pr-2 text-right">
                        {rupiah(b.pembelian_dibatalkan)}
                      </td>
                      <td className="whitespace-nowrap py-2 text-right">
                        {rupiah(b.pengeluaran)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>

          <section className="panel-dasbor" aria-labelledby="judul-catatan-keuangan">
            <h2 id="judul-catatan-keuangan" className="font-sans text-[13px] font-semibold">
              Catatan sumber data
            </h2>
            <ul className="mt-2 list-disc space-y-1 pl-5 text-[11.5px] text-dash-text-muted">
              {data.catatan.map((c) => (
                <li key={c}>{c}</li>
              ))}
            </ul>
          </section>
        </>
      )}
    </div>
  );
}
