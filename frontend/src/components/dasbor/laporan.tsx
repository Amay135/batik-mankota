"use client";

import { useState } from "react";

import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { OPSI_PERIODE, queryPeriode } from "@/lib/laporan";

import { EmptyState } from "./keadaan";
import { LaporanGabunganTab } from "./laporan-gabungan";
import { LABEL_FILTER } from "./laporan-shared";
import { LaporanPenjualanTab } from "./laporan-penjualan";
import { NilaiStokTab, ProdukTerlarisTab, StokMenipisTab } from "./laporan-tabel";
import { RekonsiliasiShiftTab } from "./rekonsiliasi-shift";

const LAPORAN_TABS = [
  { nilai: "penjualan", label: "Penjualan" },
  { nilai: "penjualan-gabungan", label: "POS & Online" },
  { nilai: "shift", label: "Rekonsiliasi Shift" },
  { nilai: "produk-terlaris", label: "Produk Terlaris" },
  { nilai: "nilai-stok", label: "Nilai Stok" },
  { nilai: "stok-menipis", label: "Stok Menipis" },
] as const;

export function LaporanDasbor() {
  const [tab, setTab] = useState<string>("penjualan");
  const [periode, setPeriode] = useState<string>("30-hari");
  const [dari, setDari] = useState("");
  const [sampai, setSampai] = useState("");

  const pakaiPeriode = tab === "penjualan" || tab === "produk-terlaris";
  const query = queryPeriode(periode, dari, sampai);

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-2xl">Laporan</h1>
        <p className="mt-1 text-[12px] text-dash-text-muted">
          Pantau performa penjualan POS dan online, HPP, metode pembayaran,
          rekonsiliasi shift, produk terlaris, dan kondisi persediaan Batik Mankota.
        </p>
      </header>

      <Tabs value={tab} onValueChange={setTab}>
        <TabsList className="flex h-auto w-full flex-wrap justify-start gap-1 bg-dash-bg-alt p-1 text-dash-text">
          {LAPORAN_TABS.map((item) => (
            <TabsTrigger
              key={item.nilai}
              value={item.nilai}
              className="data-[state=active]:bg-dash-surface data-[state=active]:text-dash-text"
            >
              {item.label}
            </TabsTrigger>
          ))}
        </TabsList>

        {pakaiPeriode ? (
          <section className="panel-dasbor mt-4" aria-label="Filter periode laporan">
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              <div>
                <Label htmlFor="laporan-periode" className={LABEL_FILTER}>
                  Periode
                </Label>
                <select
                  id="laporan-periode"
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
                    <Label htmlFor="laporan-dari" className={LABEL_FILTER}>
                      Dari tanggal
                    </Label>
                    <Input
                      id="laporan-dari"
                      type="date"
                      value={dari}
                      onChange={(e) => setDari(e.target.value)}
                    />
                  </div>
                  <div>
                    <Label htmlFor="laporan-sampai" className={LABEL_FILTER}>
                      Sampai tanggal
                    </Label>
                    <Input
                      id="laporan-sampai"
                      type="date"
                      value={sampai}
                      onChange={(e) => setSampai(e.target.value)}
                    />
                  </div>
                </>
              )}
            </div>
            <p className="mt-2 text-[11px] text-dash-text-muted">
              Filter periode berlaku untuk laporan penjualan dan produk terlaris.
              Tanggal memakai zona waktu Asia/Jakarta.
            </p>
          </section>
        ) : (
          <p className="mt-4 text-[11px] text-dash-text-muted">
            Laporan stok menampilkan kondisi persediaan saat ini, bukan periode
            penjualan.
          </p>
        )}

        <TabsContent value="penjualan" className="mt-4">
          {query ? (
            <LaporanPenjualanTab query={query} />
          ) : (
            <EmptyState pesan="Pilih tanggal awal dan akhir untuk rentang custom." />
          )}
        </TabsContent>

        <TabsContent value="penjualan-gabungan" className="mt-4">
          <LaporanGabunganTab />
        </TabsContent>

        <TabsContent value="shift" className="mt-4">
          <RekonsiliasiShiftTab />
        </TabsContent>

        <TabsContent value="produk-terlaris" className="mt-4">
          {query ? (
            <ProdukTerlarisTab key={query} query={query} />
          ) : (
            <EmptyState pesan="Pilih tanggal awal dan akhir untuk rentang custom." />
          )}
        </TabsContent>

        <TabsContent value="nilai-stok" className="mt-4">
          <NilaiStokTab />
        </TabsContent>

        <TabsContent value="stok-menipis" className="mt-4">
          <StokMenipisTab />
        </TabsContent>
      </Tabs>
    </div>
  );
}
