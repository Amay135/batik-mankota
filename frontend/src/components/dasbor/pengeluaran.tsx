"use client";

import { useCallback, useEffect, useState } from "react";
import type { ColumnDef } from "@tanstack/react-table";
import { toast } from "sonner";

import { api, galatPerField, pesanAksi } from "@/lib/api";
import { rupiah, tanggalJakarta } from "@/lib/format";
import {
  KATEGORI_PENGELUARAN,
  METODE_PENGELUARAN,
  STATUS_PENGELUARAN,
} from "@/lib/pengadaan-keuangan";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Skeleton } from "@/components/ui/skeleton";
import { Textarea } from "@/components/ui/textarea";
import type {
  BuatPengeluaran,
  HalamanPengeluaran,
  Pengeluaran,
} from "@/types/skema";

import { DataTable } from "./data-table";
import { DialogKonfirmasi } from "./dialog-konfirmasi";
import { EmptyState, ErrorState } from "./keadaan";
import { ModalDasbor } from "./modal-dasbor";

const PER_HALAMAN = 25;
const LABEL = "mb-1.5 block text-[11px] text-dash-text-muted";

type Isian = {
  tanggal: string;
  kategori: string;
  deskripsi: string;
  nominal: string;
  metode: string;
  catatan: string;
};

function FormPengeluaran({
  pengeluaran,
  onTutup,
  onBerhasil,
}: {
  pengeluaran: Pengeluaran | null;
  onTutup: () => void;
  onBerhasil: (pesan: string) => Promise<void>;
}) {
  const [form, setForm] = useState<Isian>(() => ({
    tanggal: pengeluaran?.tanggal ?? "",
    kategori: pengeluaran?.kategori ?? "operasional",
    deskripsi: pengeluaran?.deskripsi ?? "",
    nominal: pengeluaran ? String(pengeluaran.nominal) : "",
    metode: pengeluaran?.metode ?? "tunai",
    catatan: pengeluaran?.catatan ?? "",
  }));
  const [galatField, setGalatField] = useState<Record<string, string>>({});
  const [galatUmum, setGalatUmum] = useState("");
  const [proses, setProses] = useState(false);

  function ubah(kunci: keyof Isian, nilai: string) {
    setForm((f) => ({ ...f, [kunci]: nilai }));
  }

  async function simpan(e: React.FormEvent) {
    e.preventDefault();
    setGalatField({});
    setGalatUmum("");
    const nominal = Math.trunc(Number(form.nominal) || 0);
    if (!form.deskripsi.trim()) {
      setGalatField({ deskripsi: "Deskripsi wajib diisi." });
      return;
    }
    if (nominal <= 0) {
      setGalatField({ nominal: "Nominal harus lebih dari 0." });
      return;
    }
    setProses(true);
    const body: BuatPengeluaran = {
      kategori: form.kategori as BuatPengeluaran["kategori"],
      deskripsi: form.deskripsi.trim(),
      nominal,
      metode: form.metode as BuatPengeluaran["metode"],
    };
    if (form.tanggal) body.tanggal = form.tanggal;
    if (form.catatan.trim()) body.catatan = form.catatan.trim();
    try {
      if (pengeluaran) {
        await api(`/keuangan/pengeluaran/${pengeluaran.id}/`, {
          method: "PATCH",
          body,
        });
      } else {
        await api("/keuangan/pengeluaran/", { method: "POST", body });
      }
      await onBerhasil(pengeluaran ? "Pengeluaran diperbarui." : "Pengeluaran ditambahkan.");
    } catch (err) {
      const perField = galatPerField(err);
      setGalatField(perField);
      if (Object.keys(perField).length === 0) {
        setGalatUmum(pesanAksi(err) || "Gagal menyimpan pengeluaran.");
      }
    } finally {
      setProses(false);
    }
  }

  return (
    <ModalDasbor
      terbuka
      judul={pengeluaran ? "Ubah pengeluaran" : "Tambah pengeluaran"}
      onTutup={onTutup}
    >
      <form onSubmit={simpan} className="space-y-4">
        <div className="grid gap-3 sm:grid-cols-2">
          <div>
            <Label htmlFor="pengeluaran-tanggal" className={LABEL}>
              Tanggal
            </Label>
            <Input
              id="pengeluaran-tanggal"
              type="date"
              value={form.tanggal}
              onChange={(e) => ubah("tanggal", e.target.value)}
            />
            <p className="mt-1 text-[10.5px] text-dash-text-muted">
              Kosongkan untuk tanggal hari ini (WIB).
            </p>
          </div>
          <div>
            <Label htmlFor="pengeluaran-kategori" className={LABEL}>
              Kategori
            </Label>
            <select
              id="pengeluaran-kategori"
              className="input-dasbor"
              value={form.kategori}
              onChange={(e) => ubah("kategori", e.target.value)}
              required
            >
              {KATEGORI_PENGELUARAN.map((k) => (
                <option key={k.nilai} value={k.nilai}>
                  {k.label}
                </option>
              ))}
            </select>
          </div>
        </div>
        <div>
          <Label htmlFor="pengeluaran-deskripsi" className={LABEL}>
            Deskripsi
          </Label>
          <Input
            id="pengeluaran-deskripsi"
            value={form.deskripsi}
            onChange={(e) => ubah("deskripsi", e.target.value)}
            required
          />
        </div>
        <div className="grid gap-3 sm:grid-cols-2">
          <div>
            <Label htmlFor="pengeluaran-nominal" className={LABEL}>
              Nominal
            </Label>
            <Input
              id="pengeluaran-nominal"
              type="number"
              min={1}
              value={form.nominal}
              onChange={(e) => ubah("nominal", e.target.value)}
              required
            />
          </div>
          <div>
            <Label htmlFor="pengeluaran-metode" className={LABEL}>
              Metode pembayaran
            </Label>
            <select
              id="pengeluaran-metode"
              className="input-dasbor"
              value={form.metode}
              onChange={(e) => ubah("metode", e.target.value)}
              required
            >
              {METODE_PENGELUARAN.map((m) => (
                <option key={m.nilai} value={m.nilai}>
                  {m.label}
                </option>
              ))}
            </select>
          </div>
        </div>
        <div>
          <Label htmlFor="pengeluaran-catatan" className={LABEL}>
            Catatan
          </Label>
          <Textarea
            id="pengeluaran-catatan"
            value={form.catatan}
            onChange={(e) => ubah("catatan", e.target.value)}
            rows={2}
          />
        </div>

        {galatUmum && <ErrorState pesan={galatUmum} />}
        {Object.entries(galatField).map(([k, v]) => (
          <p key={k} role="alert" className="galat-dasbor">
            {k}: {v}
          </p>
        ))}

        <div className="flex justify-end gap-2 border-t border-dash-border pt-3">
          <Button type="button" variant="outline" onClick={onTutup} disabled={proses}>
            Batal
          </Button>
          <Button type="submit" disabled={proses}>
            {proses ? "Menyimpan..." : "Simpan pengeluaran"}
          </Button>
        </div>
      </form>
    </ModalDasbor>
  );
}

export function DaftarPengeluaran() {
  const [data, setData] = useState<HalamanPengeluaran | null>(null);
  const [memuat, setMemuat] = useState(true);
  const [galat, setGalat] = useState("");
  const [cari, setCari] = useState("");
  const [q, setQ] = useState("");
  const [kategori, setKategori] = useState("");
  const [status, setStatus] = useState("");
  const [dari, setDari] = useState("");
  const [sampai, setSampai] = useState("");
  const [halaman, setHalaman] = useState(1);
  const [form, setForm] = useState<{ terbuka: boolean; pengeluaran: Pengeluaran | null }>({
    terbuka: false,
    pengeluaran: null,
  });
  const [aksi, setAksi] = useState<{ jenis: "konfirmasi" | "hapus"; data: Pengeluaran } | null>(
    null,
  );
  const [proses, setProses] = useState(false);

  useEffect(() => {
    const timer = setTimeout(() => {
      setQ(cari.trim());
      setHalaman(1);
    }, 300);
    return () => clearTimeout(timer);
  }, [cari]);

  const muat = useCallback(async () => {
    setMemuat(true);
    setGalat("");
    const params = new URLSearchParams({ page: String(halaman) });
    if (q) params.set("q", q);
    if (kategori) params.set("kategori", kategori);
    if (status) params.set("status", status);
    if (dari) params.set("dari", dari);
    if (sampai) params.set("sampai", sampai);
    try {
      setData(await api<HalamanPengeluaran>(`/keuangan/pengeluaran/?${params}`));
    } catch (err) {
      setGalat(pesanAksi(err) || "Gagal memuat pengeluaran.");
    } finally {
      setMemuat(false);
    }
  }, [halaman, q, kategori, status, dari, sampai]);

  useEffect(() => {
    void muat();
  }, [muat]);

  async function jalankanAksi() {
    if (!aksi) return;
    setProses(true);
    try {
      if (aksi.jenis === "konfirmasi") {
        await api(`/keuangan/pengeluaran/${aksi.data.id}/konfirmasi/`, {
          method: "POST",
        });
        toast.success("Pengeluaran dikonfirmasi.");
      } else {
        await api(`/keuangan/pengeluaran/${aksi.data.id}/`, { method: "DELETE" });
        toast.success("Pengeluaran draf dihapus.");
      }
      setAksi(null);
      await muat();
    } catch (err) {
      toast.error(pesanAksi(err) || "Aksi gagal.");
    } finally {
      setProses(false);
    }
  }

  const kolom: ColumnDef<Pengeluaran, unknown>[] = [
    {
      id: "nomor",
      header: "Nomor / Tanggal",
      cell: ({ row }) => (
        <>
          {row.original.nomor}
          <span className="block text-[10.5px] text-dash-text-muted">
            {tanggalJakarta(row.original.tanggal)}
          </span>
        </>
      ),
    },
    { id: "kategori", header: "Kategori", cell: ({ row }) => row.original.kategori_label },
    { id: "deskripsi", header: "Deskripsi", cell: ({ row }) => row.original.deskripsi },
    {
      id: "nominal",
      header: "Nominal",
      cell: ({ row }) => (
        <span className="whitespace-nowrap">{rupiah(row.original.nominal)}</span>
      ),
    },
    { id: "metode", header: "Metode", cell: ({ row }) => row.original.metode_label },
    {
      id: "status",
      header: "Status",
      cell: ({ row }) => (
        <span
          className={`inline-flex rounded-full border px-2 py-0.5 text-[10.5px] ${
            row.original.status === "dikonfirmasi"
              ? "border-dash-primary text-dash-primary"
              : "border-dash-border text-dash-text-muted"
          }`}
        >
          {row.original.status_label}
        </span>
      ),
    },
    {
      id: "aksi",
      header: "Aksi",
      enableSorting: false,
      cell: ({ row }) =>
        row.original.status === "draft" ? (
          <div className="flex flex-wrap justify-end gap-2">
            <Button
              type="button"
              variant="outline"
              size="sm"
              className="h-8 px-2.5 text-[11.5px]"
              onClick={() => setForm({ terbuka: true, pengeluaran: row.original })}
            >
              Ubah
            </Button>
            <Button
              type="button"
              size="sm"
              className="h-8 px-2.5 text-[11.5px]"
              onClick={() => setAksi({ jenis: "konfirmasi", data: row.original })}
            >
              Konfirmasi
            </Button>
            <Button
              type="button"
              variant="outline"
              size="sm"
              className="h-8 px-2.5 text-[11.5px]"
              onClick={() => setAksi({ jenis: "hapus", data: row.original })}
            >
              Hapus
            </Button>
          </div>
        ) : (
          <span className="block text-right text-[11px] text-dash-text-muted">—</span>
        ),
    },
  ];

  const ekspor = new URLSearchParams({ periode: "tahun-ini" });
  if (kategori) ekspor.set("kategori", kategori);
  if (q) ekspor.set("q", q);

  const kosong = q ? "Tidak ada pengeluaran yang cocok." : "Belum ada pengeluaran.";

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl">Pengeluaran</h1>
          <p className="mt-1 text-[12px] text-dash-text-muted">
            Pengeluaran operasional di luar pembelian barang. Konfirmasi sebelum
            dihitung di laporan keuangan.
          </p>
        </div>
        <div className="flex gap-2">
          <a
            href={`/api/v1/laporan/pengeluaran/ekspor/?${ekspor}`}
            download
            className="tombol-sekunder h-9 px-3 text-[11.5px]"
          >
            Unduh CSV
          </a>
          <Button type="button" onClick={() => setForm({ terbuka: true, pengeluaran: null })}>
            Tambah pengeluaran
          </Button>
        </div>
      </header>

      {data && (
        <section className="panel-dasbor" aria-label="Ringkasan pengeluaran">
          <p className="text-[11px] uppercase tracking-wide text-dash-text-muted">
            Total nominal sesuai filter
          </p>
          <p className="mt-1 font-serif text-[22px]">{rupiah(data.ringkasan.total_nominal)}</p>
        </section>
      )}

      <section className="panel-dasbor" aria-labelledby="judul-pengeluaran">
        <h2 id="judul-pengeluaran" className="font-sans text-[13px] font-semibold">
          Daftar pengeluaran
        </h2>
        <div className="mb-3 mt-3 flex flex-wrap gap-2">
          <Input
            type="search"
            value={cari}
            onChange={(e) => setCari(e.target.value)}
            placeholder="Cari nomor atau deskripsi..."
            aria-label="Cari pengeluaran"
            className="max-w-sm"
          />
          <select
            className="input-dasbor max-w-[190px]"
            value={kategori}
            onChange={(e) => {
              setKategori(e.target.value);
              setHalaman(1);
            }}
            aria-label="Filter kategori"
          >
            <option value="">Semua kategori</option>
            {KATEGORI_PENGELUARAN.map((k) => (
              <option key={k.nilai} value={k.nilai}>
                {k.label}
              </option>
            ))}
          </select>
          <select
            className="input-dasbor max-w-[150px]"
            value={status}
            onChange={(e) => {
              setStatus(e.target.value);
              setHalaman(1);
            }}
            aria-label="Filter status"
          >
            <option value="">Semua status</option>
            {STATUS_PENGELUARAN.map((s) => (
              <option key={s.nilai} value={s.nilai}>
                {s.label}
              </option>
            ))}
          </select>
          <Input
            type="date"
            value={dari}
            onChange={(e) => {
              setDari(e.target.value);
              setHalaman(1);
            }}
            aria-label="Dari tanggal"
            className="max-w-[160px]"
          />
          <Input
            type="date"
            value={sampai}
            onChange={(e) => {
              setSampai(e.target.value);
              setHalaman(1);
            }}
            aria-label="Sampai tanggal"
            className="max-w-[160px]"
          />
        </div>
        {memuat ? (
          <div role="status" aria-label="Memuat pengeluaran" className="space-y-2">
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
            kosong={kosong}
          />
        ) : (
          <EmptyState pesan={kosong} />
        )}
      </section>

      {form.terbuka && (
        <FormPengeluaran
          key={form.pengeluaran?.id ?? "baru"}
          pengeluaran={form.pengeluaran}
          onTutup={() => setForm({ terbuka: false, pengeluaran: null })}
          onBerhasil={async (pesan) => {
            toast.success(pesan);
            setForm({ terbuka: false, pengeluaran: null });
            await muat();
          }}
        />
      )}

      <DialogKonfirmasi
        terbuka={aksi !== null}
        judul={aksi?.jenis === "hapus" ? "Hapus pengeluaran" : "Konfirmasi pengeluaran"}
        labelKonfirmasi={aksi?.jenis === "hapus" ? "Hapus" : "Konfirmasi"}
        proses={proses}
        onBatal={() => setAksi(null)}
        onKonfirmasi={jalankanAksi}
      >
        <p>
          {aksi?.jenis === "hapus"
            ? `${aksi.data.nomor} akan dihapus permanen. Hanya draf yang bisa dihapus.`
            : `${aksi?.data.nomor} akan dihitung di laporan keuangan dan tidak bisa diubah atau dihapus lagi.`}
        </p>
      </DialogKonfirmasi>
    </div>
  );
}
