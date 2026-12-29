"use client";

import { useEffect, useState } from "react";
import type { ColumnDef } from "@tanstack/react-table";

import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Skeleton } from "@/components/ui/skeleton";
import { api, pesanAksi } from "@/lib/api";
import { rupiah, waktuJakarta } from "@/lib/format";
import { OPSI_PERIODE, persenDecimal, queryPeriode } from "@/lib/laporan";
import type {
  BarisTransaksiGabungan,
  GrafikPenjualanChannel,
  LaporanPenjualanGabungan,
} from "@/types/skema";

import { DataTable } from "./data-table";
import { EmptyState } from "./keadaan";
import {
  GalatUlang,
  KartuKpi,
  LABEL_FILTER,
  MemuatTabel,
  TombolUnduh,
} from "./laporan-shared";

const PER_HALAMAN = 25;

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

function GrafikPenjualanChannelBatang({
  data,
  granularitas,
}: {
  data: GrafikPenjualanChannel[];
  granularitas: string;
}) {
  const bulanan = granularitas === "bulanan";
  const maks = Math.max(
    ...data.flatMap((b) => [b.omzet_pos, b.omzet_online]),
    1,
  );
  return (
    <div>
      <div className="overflow-x-auto">
        <div
          role="img"
          aria-label="Grafik perbandingan omzet POS dan online per periode"
          className="flex h-48 min-w-[560px] items-end gap-2 border-b border-dash-border pb-1"
        >
          {data.map((b) => (
            <div
              key={b.tanggal}
              className="flex min-w-[14px] flex-1 items-end gap-0.5"
            >
              <span
                title={`POS ${labelTanggal(b.tanggal, bulanan)}: ${rupiah(b.omzet_pos)} (${b.jumlah_transaksi_pos} transaksi)`}
                className="flex-1 rounded-t-sm bg-dash-primary"
                style={{ height: `${Math.round((b.omzet_pos / maks) * 100)}%` }}
              />
              <span
                title={`Online ${labelTanggal(b.tanggal, bulanan)}: ${rupiah(b.omzet_online)} (${b.jumlah_transaksi_online} transaksi)`}
                className="flex-1 rounded-t-sm bg-[#A0602F]"
                style={{
                  height: `${Math.round((b.omzet_online / maks) * 100)}%`,
                }}
              />
            </div>
          ))}
        </div>
      </div>
      <div className="mt-2 flex flex-wrap items-center gap-4 text-[10.5px] text-dash-text-muted">
        <span className="flex items-center gap-1">
          <span className="inline-block h-2 w-2 rounded-sm bg-dash-primary" />{" "}
          POS
        </span>
        <span className="flex items-center gap-1">
          <span className="inline-block h-2 w-2 rounded-sm bg-[#A0602F]" />{" "}
          Online
        </span>
        <span>
          {bulanan ? "agregat bulanan" : "agregat harian"} · WIB ·{" "}
          {data.length > 0 &&
            `${labelTanggal(data[0].tanggal, bulanan)} – ${labelTanggal(data[data.length - 1].tanggal, bulanan)}`}
        </span>
      </div>
    </div>
  );
}

export function LaporanGabunganTab() {
  const [periode, setPeriode] = useState<string>("30-hari");
  const [dari, setDari] = useState("");
  const [sampai, setSampai] = useState("");
  const [channel, setChannel] = useState("");
  const [metode, setMetode] = useState("");
  const [statusBayar, setStatusBayar] = useState("");
  const [cari, setCari] = useState("");
  const [q, setQ] = useState("");
  const [halaman, setHalaman] = useState(1);
  const [data, setData] = useState<LaporanPenjualanGabungan | null>(null);
  const [memuat, setMemuat] = useState(true);
  const [galat, setGalat] = useState("");
  const [ulang, setUlang] = useState(0);

  useEffect(() => {
    const timer = setTimeout(() => setQ(cari.trim()), 300);
    return () => clearTimeout(timer);
  }, [cari]);

  useEffect(() => {
    setHalaman(1);
  }, [periode, dari, sampai, channel, metode, statusBayar, q]);

  const queryDasar = queryPeriode(periode, dari, sampai);
  const params = new URLSearchParams(queryDasar ?? "");
  if (channel) params.set("channel", channel);
  if (metode) params.set("metode_bayar", metode);
  if (statusBayar) params.set("status_bayar", statusBayar);
  if (q) params.set("q", q);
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
    api<LaporanPenjualanGabungan>(`/laporan/penjualan-gabungan/?${query}`)
      .then((hasil) => {
        if (!batal) setData(hasil);
      })
      .catch((err) => {
        if (!batal) setGalat(pesanAksi(err) || "Gagal memuat laporan penjualan.");
      })
      .finally(() => {
        if (!batal) setMemuat(false);
      });
    return () => {
      batal = true;
    };
  }, [query, ulang]);

  const kolomTransaksi: ColumnDef<BarisTransaksiGabungan, unknown>[] = [
    {
      id: "nomor",
      header: "Nomor",
      cell: ({ row }) => (
        <span className="whitespace-nowrap font-medium">
          {row.original.nomor}
        </span>
      ),
    },
    {
      id: "waktu",
      header: "Waktu",
      cell: ({ row }) => (
        <span className="whitespace-nowrap">
          {waktuJakarta(row.original.dibuat)}
        </span>
      ),
    },
    {
      id: "channel",
      header: "Channel",
      cell: ({ row }) => row.original.channel_label,
    },
    {
      id: "status",
      header: "Status",
      cell: ({ row }) => (
        <span className="whitespace-nowrap">
          {row.original.status_bayar_label}
          <span className="block text-[10.5px] text-dash-text-muted">
            {row.original.status_label}
          </span>
        </span>
      ),
    },
    {
      id: "metode",
      header: "Metode",
      cell: ({ row }) => row.original.metode_label,
    },
    {
      id: "total",
      header: "Total",
      cell: ({ row }) => (
        <span className="whitespace-nowrap">{rupiah(row.original.total)}</span>
      ),
    },
    {
      id: "item",
      header: "Item",
      cell: ({ row }) => (
        <span className="whitespace-nowrap">{row.original.jumlah_item}</span>
      ),
    },
    {
      id: "hpp",
      header: "HPP",
      cell: ({ row }) => (
        <span className="whitespace-nowrap">
          {row.original.hpp_lengkap ? "Lengkap" : "Belum lengkap"}
        </span>
      ),
    },
  ];

  return (
    <div className="space-y-4">
      <section className="panel-dasbor" aria-label="Filter laporan gabungan">
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <div>
            <Label htmlFor="gabungan-periode" className={LABEL_FILTER}>
              Periode
            </Label>
            <select
              id="gabungan-periode"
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
                <Label htmlFor="gabungan-dari" className={LABEL_FILTER}>
                  Dari tanggal
                </Label>
                <Input
                  id="gabungan-dari"
                  type="date"
                  value={dari}
                  onChange={(e) => setDari(e.target.value)}
                />
              </div>
              <div>
                <Label htmlFor="gabungan-sampai" className={LABEL_FILTER}>
                  Sampai tanggal
                </Label>
                <Input
                  id="gabungan-sampai"
                  type="date"
                  value={sampai}
                  onChange={(e) => setSampai(e.target.value)}
                />
              </div>
            </>
          )}
          <div>
            <Label htmlFor="gabungan-channel" className={LABEL_FILTER}>
              Channel
            </Label>
            <select
              id="gabungan-channel"
              className="input-dasbor"
              value={channel}
              onChange={(e) => setChannel(e.target.value)}
            >
              <option value="">Semua channel</option>
              <option value="POS">POS / Kasir</option>
              <option value="ONLINE">Online</option>
            </select>
          </div>
          <div>
            <Label htmlFor="gabungan-metode" className={LABEL_FILTER}>
              Metode pembayaran
            </Label>
            <select
              id="gabungan-metode"
              className="input-dasbor"
              value={metode}
              onChange={(e) => setMetode(e.target.value)}
            >
              <option value="">Semua metode</option>
              <option value="tunai">Tunai POS</option>
              <option value="qris">QRIS POS</option>
              <option value="transfer_bank">Transfer Bank POS</option>
              <option value="midtrans">Online (Midtrans)</option>
            </select>
          </div>
          <div>
            <Label htmlFor="gabungan-status" className={LABEL_FILTER}>
              Status pembayaran
            </Label>
            <select
              id="gabungan-status"
              className="input-dasbor"
              value={statusBayar}
              onChange={(e) => setStatusBayar(e.target.value)}
            >
              <option value="">Semua status</option>
              <option value="lunas">Lunas</option>
              <option value="menunggu">Belum dibayar</option>
              <option value="batal">Dibatalkan</option>
            </select>
          </div>
          <div className="sm:col-span-2">
            <Label htmlFor="gabungan-q" className={LABEL_FILTER}>
              Cari nomor pesanan
            </Label>
            <Input
              id="gabungan-q"
              type="search"
              placeholder="mis. POS-261225-00001"
              value={cari}
              onChange={(e) => setCari(e.target.value)}
            />
          </div>
        </div>
      </section>

      {query && (
        <div className="flex justify-end">
          <TombolUnduh href={`/api/v1/laporan/penjualan-gabungan/ekspor/?${query}`} />
        </div>
      )}

      {!query ? (
        <EmptyState pesan="Pilih tanggal awal dan akhir untuk rentang custom." />
      ) : galat ? (
        <GalatUlang pesan={galat} onUlang={() => setUlang((n) => n + 1)} />
      ) : memuat && !data ? (
        <Skeleton className="h-64 w-full" />
      ) : !data ? (
        <EmptyState pesan="Belum ada data penjualan." />
      ) : (
        <>
          <section
            aria-label="Ringkasan penjualan gabungan"
            className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3"
          >
            <KartuKpi
              label="Total transaksi"
              nilai={String(data.ringkasan.total_transaksi)}
              catatan={`${data.ringkasan.jumlah_transaksi_pos} POS · ${data.ringkasan.jumlah_transaksi_online} online`}
            />
            <KartuKpi
              label="Omzet dibayar"
              nilai={rupiah(data.ringkasan.omzet)}
              catatan={`POS ${rupiah(data.ringkasan.omzet_pos)} · Online ${rupiah(data.ringkasan.omzet_online)}`}
            />
            <KartuKpi
              label="Transaksi belum dibayar"
              nilai={String(data.ringkasan.jumlah_belum_dibayar)}
              catatan="Tidak dihitung sebagai omzet"
            />
            <KartuKpi
              label="Transaksi dibatalkan"
              nilai={String(data.ringkasan.jumlah_dibatalkan)}
              catatan="Tidak dihitung sebagai omzet"
            />
            <KartuKpi
              label="Transaksi POS"
              nilai={String(data.ringkasan.jumlah_transaksi_pos)}
              catatan={`Omzet ${rupiah(data.ringkasan.omzet_pos)}`}
            />
            <KartuKpi
              label="Transaksi online"
              nilai={String(data.ringkasan.jumlah_transaksi_online)}
              catatan={`Omzet ${rupiah(data.ringkasan.omzet_online)}`}
            />
          </section>

          <section className="panel-dasbor" aria-labelledby="judul-hpp-gabungan">
            <h2 id="judul-hpp-gabungan" className="font-sans text-[13px] font-semibold">
              HPP dan laba kotor
            </h2>
            <p className="mt-1 text-[11px] text-dash-text-muted">
              Hanya transaksi lunas; memakai snapshot harga jual dan HPP item pesanan.
            </p>
            <div className="mt-3 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
              <KartuKpi
                label="Penjualan item"
                nilai={rupiah(data.ringkasan.omzet_produk)}
                catatan={`${data.ringkasan.total_item} item terjual`}
              />
              <KartuKpi
                label="Total HPP"
                nilai={rupiah(data.ringkasan.total_hpp)}
                catatan="Snapshot unit_cost × jumlah"
              />
              <KartuKpi
                label="Laba kotor"
                nilai={rupiah(data.ringkasan.laba_kotor)}
                catatan="Penjualan item − HPP"
              />
              <KartuKpi
                label="Margin laba kotor"
                nilai={persenDecimal(data.ringkasan.margin_persen)}
                catatan="Laba kotor ÷ penjualan item"
              />
            </div>
            {!data.ringkasan.hpp_lengkap && (
              <p role="status" className="galat-dasbor mt-3">
                HPP belum lengkap: {data.ringkasan.item_tanpa_hpp} item dari{" "}
                {data.ringkasan.transaksi_tanpa_hpp} transaksi belum memiliki snapshot
                HPP (Rp0). Nilai tersebut tidak ditebak memakai harga modal saat ini.
              </p>
            )}
            <p className="mt-3 text-[11px] text-dash-text-muted">
              Diskon {rupiah(data.ringkasan.total_diskon)} · Ongkir bersih{" "}
              {rupiah(data.ringkasan.ongkir_bersih)} (ongkir{" "}
              {rupiah(data.ringkasan.total_ongkir)}, promo{" "}
              {rupiah(data.ringkasan.total_promo_ongkir)}). Ongkir tidak dihitung
              sebagai pendapatan produk.
            </p>
          </section>

          <section className="panel-dasbor" aria-labelledby="judul-grafik-gabungan">
            <h2 id="judul-grafik-gabungan" className="font-sans text-[13px] font-semibold">
              Tren penjualan POS dan online
            </h2>
            <div className="mt-4">
              {data.ringkasan.omzet === 0 ? (
                <EmptyState pesan="Belum ada transaksi lunas pada filter ini." />
              ) : (
                <GrafikPenjualanChannelBatang
                  data={data.grafik}
                  granularitas={data.granularitas}
                />
              )}
            </div>
          </section>

          <section className="panel-dasbor" aria-labelledby="judul-metode-gabungan">
            <h2 id="judul-metode-gabungan" className="font-sans text-[13px] font-semibold">
              Ringkasan metode pembayaran
            </h2>
            <div className="mt-3 overflow-x-auto">
              <table className="w-full min-w-[640px] text-[12px]">
                <thead>
                  <tr className="border-b border-dash-border text-left text-[11px] text-dash-text-muted">
                    <th className="py-2 pr-2">Metode</th>
                    <th className="py-2 pr-2">Channel</th>
                    <th className="py-2 pr-2 text-right">Berhasil</th>
                    <th className="py-2 pr-2 text-right">Total nominal</th>
                    <th className="py-2 pr-2 text-right">Belum dibayar</th>
                    <th className="py-2 text-right">Dibatalkan</th>
                  </tr>
                </thead>
                <tbody>
                  {data.metode_pembayaran.map((m) => (
                    <tr
                      key={`${m.channel}-${m.metode_bayar}`}
                      className="border-b border-dash-border"
                    >
                      <td className="py-2 pr-2">{m.label}</td>
                      <td className="py-2 pr-2">{m.channel}</td>
                      <td className="whitespace-nowrap py-2 pr-2 text-right">
                        {m.jumlah_berhasil}
                      </td>
                      <td className="whitespace-nowrap py-2 pr-2 text-right">
                        {rupiah(m.total_nominal)}
                      </td>
                      <td className="whitespace-nowrap py-2 pr-2 text-right">
                        {m.jumlah_belum_dibayar}
                      </td>
                      <td className="whitespace-nowrap py-2 text-right">
                        {m.jumlah_dibatalkan}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p className="mt-2 text-[11px] text-dash-text-muted">
              Nominal hanya menjumlahkan transaksi berhasil/lunas. Pembayaran online
              Midtrans dipisahkan dari tunai, QRIS, dan transfer bank POS.
            </p>
          </section>

          <section className="panel-dasbor" aria-labelledby="judul-tabel-gabungan">
            <h2 id="judul-tabel-gabungan" className="font-sans text-[13px] font-semibold">
              Transaksi gabungan
            </h2>
            <p className="mt-1 text-[11px] text-dash-text-muted">
              {data.count} transaksi sesuai filter. Data pribadi pembeli tidak
              ditampilkan.
            </p>
            <div className="mt-4">
              {memuat ? (
                <MemuatTabel label="Memuat transaksi gabungan" />
              ) : (
                <DataTable
                  kolom={kolomTransaksi}
                  data={data.results}
                  total={data.count}
                  halaman={halaman}
                  perHalaman={PER_HALAMAN}
                  onHalaman={setHalaman}
                  kosong="Tidak ada transaksi sesuai filter."
                />
              )}
            </div>
          </section>

          <p className="text-[11px] text-dash-text-muted">
            Omzet = total transaksi lunas (dibayar, diproses, dikirim, selesai) dan
            memuat ongkir bersih. Pesanan belum dibayar dan dibatalkan tidak dihitung.
            Laba kotor = penjualan item snapshot − HPP snapshot. Tanggal memakai zona
            waktu Asia/Jakarta.
          </p>
        </>
      )}
    </div>
  );
}
