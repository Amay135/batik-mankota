"use client";

import { useCallback, useEffect, useState } from "react";

import { tanggalAbsen } from "@/lib/absensi";
import { rentangRekap, type PeriodeRekap } from "@/lib/absensi-admin";
import { api, pesanAksi } from "@/lib/api";
import { tanggalJakarta } from "@/lib/format";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import type {
  HalamanKaryawanKelola,
  KaryawanKelola,
  RekapAbsensi as BarisRekap,
} from "@/types/skema";

import { EmptyState, ErrorState } from "./keadaan";
import { KartuKpi, LABEL_FILTER, TombolUnduh } from "./laporan-shared";

const OPSI_PERIODE: { nilai: PeriodeRekap; label: string }[] = [
  { nilai: "harian", label: "Harian" },
  { nilai: "mingguan", label: "Mingguan" },
  { nilai: "bulanan", label: "Bulanan" },
  { nilai: "rentang", label: "Rentang tanggal" },
];

export function RekapAbsensi() {
  const hariIni = tanggalAbsen(new Date());
  const [periode, setPeriode] = useState<PeriodeRekap>("bulanan");
  const [tanggal, setTanggal] = useState(hariIni);
  const [bulan, setBulan] = useState(hariIni.slice(0, 7));
  const [dari, setDari] = useState("");
  const [sampai, setSampai] = useState("");
  const [karyawanId, setKaryawanId] = useState("");
  const [karyawan, setKaryawan] = useState<KaryawanKelola[]>([]);
  const [rows, setRows] = useState<BarisRekap[] | null>(null);
  const [memuat, setMemuat] = useState(false);
  const [galat, setGalat] = useState("");

  useEffect(() => {
    api<HalamanKaryawanKelola>("/kasir/kelola/karyawan/?per_halaman=200")
      .then((d) => setKaryawan(d.results))
      .catch(() => {});
  }, []);

  const rentang = rentangRekap(periode, { tanggal, bulan, dari, sampai });
  const adaRentang = Boolean(rentang);
  const params = new URLSearchParams();
  if (rentang) {
    params.set("dari", rentang.dari);
    params.set("sampai", rentang.sampai);
  }
  if (karyawanId) params.set("karyawan_id", karyawanId);
  const query = params.toString();

  const muat = useCallback(async () => {
    if (!adaRentang) {
      setRows(null);
      return;
    }
    setMemuat(true);
    setGalat("");
    try {
      setRows(await api<BarisRekap[]>(`/kasir/kelola/absensi/rekap/?${query}`));
    } catch (err) {
      setGalat(pesanAksi(err) || "Gagal memuat rekap absensi.");
    } finally {
      setMemuat(false);
    }
  }, [adaRentang, query]);

  useEffect(() => {
    void muat();
  }, [muat]);

  const total = (rows ?? []).reduce(
    (acc, r) => ({
      hadir: acc.hadir + r.hadir,
      terlambat: acc.terlambat + r.terlambat,
      izin: acc.izin + r.izin,
      sakit: acc.sakit + r.sakit,
      hari: acc.hari + r.total_hari,
    }),
    { hadir: 0, terlambat: 0, izin: 0, sakit: 0, hari: 0 },
  );

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl">Rekap Absensi</h1>
          <p className="mt-1 text-[12px] text-dash-text-muted">
            Ringkasan kehadiran karyawan per periode.
          </p>
        </div>
        {rentang && <TombolUnduh href={`/api/v1/laporan/absensi/ekspor/?${query}`} />}
      </header>

      <section className="panel-dasbor" aria-label="Filter rekap absensi">
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <div>
            <Label htmlFor="rekap-periode" className={LABEL_FILTER}>
              Periode
            </Label>
            <select
              id="rekap-periode"
              className="input-dasbor"
              value={periode}
              onChange={(e) => setPeriode(e.target.value as PeriodeRekap)}
            >
              {OPSI_PERIODE.map((p) => (
                <option key={p.nilai} value={p.nilai}>
                  {p.label}
                </option>
              ))}
            </select>
          </div>
          {(periode === "harian" || periode === "mingguan") && (
            <div>
              <Label htmlFor="rekap-tanggal" className={LABEL_FILTER}>
                Tanggal acuan
              </Label>
              <Input
                id="rekap-tanggal"
                type="date"
                value={tanggal}
                onChange={(e) => setTanggal(e.target.value)}
              />
            </div>
          )}
          {periode === "bulanan" && (
            <div>
              <Label htmlFor="rekap-bulan" className={LABEL_FILTER}>
                Bulan
              </Label>
              <Input
                id="rekap-bulan"
                type="month"
                value={bulan}
                onChange={(e) => setBulan(e.target.value)}
              />
            </div>
          )}
          {periode === "rentang" && (
            <>
              <div>
                <Label htmlFor="rekap-dari" className={LABEL_FILTER}>
                  Dari tanggal
                </Label>
                <Input
                  id="rekap-dari"
                  type="date"
                  value={dari}
                  onChange={(e) => setDari(e.target.value)}
                />
              </div>
              <div>
                <Label htmlFor="rekap-sampai" className={LABEL_FILTER}>
                  Sampai tanggal
                </Label>
                <Input
                  id="rekap-sampai"
                  type="date"
                  value={sampai}
                  onChange={(e) => setSampai(e.target.value)}
                />
              </div>
            </>
          )}
          <div>
            <Label htmlFor="rekap-karyawan" className={LABEL_FILTER}>
              Karyawan
            </Label>
            <select
              id="rekap-karyawan"
              className="input-dasbor"
              value={karyawanId}
              onChange={(e) => setKaryawanId(e.target.value)}
            >
              <option value="">Semua karyawan</option>
              {karyawan.map((k) => (
                <option key={k.id} value={k.id}>
                  {k.nama}
                  {k.aktif ? "" : " (nonaktif)"}
                </option>
              ))}
            </select>
          </div>
        </div>
        {periode === "rentang" && (!dari || !sampai || dari > sampai) && (
          <p className="mt-2 text-[11px] text-dash-text-muted">
            Isi rentang tanggal yang lengkap dan valid.
          </p>
        )}
      </section>

      {rows && (
        <section aria-label="Ringkasan rekap" className="grid gap-3 sm:grid-cols-2 xl:grid-cols-5">
          <KartuKpi label="Hadir" nilai={String(total.hadir)} />
          <KartuKpi label="Terlambat" nilai={String(total.terlambat)} />
          <KartuKpi label="Izin" nilai={String(total.izin)} />
          <KartuKpi label="Sakit" nilai={String(total.sakit)} />
          <KartuKpi label="Total hari tercatat" nilai={String(total.hari)} />
        </section>
      )}

      <section className="panel-dasbor" aria-labelledby="judul-rekap">
        <h2 id="judul-rekap" className="font-sans text-[13px] font-semibold">
          Rekap per karyawan
          {rentang && (
            <span className="ml-2 text-[11px] font-normal text-dash-text-muted">
              {tanggalJakarta(`${rentang.dari}T00:00:00+07:00`)} s.d.{" "}
              {tanggalJakarta(`${rentang.sampai}T00:00:00+07:00`)}
            </span>
          )}
        </h2>
        <div className="mt-3">
          {!rentang ? (
            <EmptyState pesan="Pilih periode dan lengkapi tanggal untuk melihat rekap." />
          ) : memuat ? (
            <p role="status" className="py-6 text-[12px] text-dash-text-muted">
              Memuat rekap absensi...
            </p>
          ) : galat ? (
            <ErrorState pesan={galat} />
          ) : !rows || rows.length === 0 ? (
            <EmptyState pesan="Belum ada data karyawan untuk rekap ini." />
          ) : (
            <Table>
              <TableHeader>
                <TableRow className="hover:bg-transparent">
                  <TableHead className="whitespace-nowrap">Nama karyawan</TableHead>
                  <TableHead className="whitespace-nowrap">Jabatan</TableHead>
                  <TableHead className="whitespace-nowrap">Hadir</TableHead>
                  <TableHead className="whitespace-nowrap">Terlambat</TableHead>
                  <TableHead className="whitespace-nowrap">Izin</TableHead>
                  <TableHead className="whitespace-nowrap">Sakit</TableHead>
                  <TableHead className="whitespace-nowrap">Total hari tercatat</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {rows.map((r) => (
                  <TableRow key={r.karyawan_id}>
                    <TableCell className="whitespace-nowrap font-medium">{r.nama}</TableCell>
                    <TableCell className="whitespace-nowrap">{r.jabatan || "—"}</TableCell>
                    <TableCell>{r.hadir}</TableCell>
                    <TableCell>{r.terlambat}</TableCell>
                    <TableCell>{r.izin}</TableCell>
                    <TableCell>{r.sakit}</TableCell>
                    <TableCell>{r.total_hari}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          )}
        </div>
      </section>
    </div>
  );
}
