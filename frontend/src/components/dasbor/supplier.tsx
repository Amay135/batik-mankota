"use client";

import { useCallback, useEffect, useState } from "react";
import type { ColumnDef } from "@tanstack/react-table";
import { toast } from "sonner";

import { api, galatPerField, pesanAksi } from "@/lib/api";
import { tanggalJakarta } from "@/lib/format";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Skeleton } from "@/components/ui/skeleton";
import { Textarea } from "@/components/ui/textarea";
import type { HalamanPemasok, Pemasok } from "@/types/skema";

import { DataTable } from "./data-table";
import { DialogKonfirmasi } from "./dialog-konfirmasi";
import { EmptyState, ErrorState } from "./keadaan";
import { ModalDasbor } from "./modal-dasbor";

const PER_HALAMAN = 25;
const LABEL = "mb-1.5 block text-[11px] text-dash-text-muted";

type Isian = {
  nama: string;
  kontak: string;
  telepon: string;
  email: string;
  alamat: string;
  catatan: string;
};

function FormPemasok({
  pemasok,
  onTutup,
  onBerhasil,
}: {
  pemasok: Pemasok | null;
  onTutup: () => void;
  onBerhasil: (pesan: string) => Promise<void>;
}) {
  const [form, setForm] = useState<Isian>(() => ({
    nama: pemasok?.nama ?? "",
    kontak: pemasok?.kontak ?? "",
    telepon: pemasok?.telepon ?? "",
    email: pemasok?.email ?? "",
    alamat: pemasok?.alamat ?? "",
    catatan: pemasok?.catatan ?? "",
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
    if (!form.nama.trim()) {
      setGalatField({ nama: "Nama pemasok wajib diisi." });
      return;
    }
    setProses(true);
    const body = {
      nama: form.nama.trim(),
      kontak: form.kontak.trim(),
      telepon: form.telepon.trim(),
      email: form.email.trim(),
      alamat: form.alamat.trim(),
      catatan: form.catatan.trim(),
    };
    try {
      if (pemasok) {
        await api(`/pengadaan/pemasok/${pemasok.id}/`, { method: "PATCH", body });
      } else {
        await api("/pengadaan/pemasok/", { method: "POST", body });
      }
      await onBerhasil(pemasok ? "Pemasok diperbarui." : "Pemasok ditambahkan.");
    } catch (err) {
      const perField = galatPerField(err);
      setGalatField(perField);
      if (Object.keys(perField).length === 0) {
        setGalatUmum(pesanAksi(err) || "Gagal menyimpan pemasok.");
      }
    } finally {
      setProses(false);
    }
  }

  return (
    <ModalDasbor terbuka judul={pemasok ? "Ubah pemasok" : "Tambah pemasok"} onTutup={onTutup}>
      <form onSubmit={simpan} className="space-y-4">
        <div>
          <Label htmlFor="pemasok-nama" className={LABEL}>
            Nama pemasok
          </Label>
          <Input
            id="pemasok-nama"
            value={form.nama}
            onChange={(e) => ubah("nama", e.target.value)}
            required
            autoFocus
          />
        </div>
        <div className="grid gap-3 sm:grid-cols-2">
          <div>
            <Label htmlFor="pemasok-kontak" className={LABEL}>
              Nama kontak
            </Label>
            <Input
              id="pemasok-kontak"
              value={form.kontak}
              onChange={(e) => ubah("kontak", e.target.value)}
            />
          </div>
          <div>
            <Label htmlFor="pemasok-telepon" className={LABEL}>
              Nomor telepon
            </Label>
            <Input
              id="pemasok-telepon"
              type="tel"
              value={form.telepon}
              onChange={(e) => ubah("telepon", e.target.value)}
              placeholder="0812xxxxxxx"
            />
          </div>
        </div>
        <div>
          <Label htmlFor="pemasok-email" className={LABEL}>
            Email
          </Label>
          <Input
            id="pemasok-email"
            type="email"
            value={form.email}
            onChange={(e) => ubah("email", e.target.value)}
          />
        </div>
        <div>
          <Label htmlFor="pemasok-alamat" className={LABEL}>
            Alamat
          </Label>
          <Textarea
            id="pemasok-alamat"
            value={form.alamat}
            onChange={(e) => ubah("alamat", e.target.value)}
            rows={2}
          />
        </div>
        <div>
          <Label htmlFor="pemasok-catatan" className={LABEL}>
            Catatan
          </Label>
          <Textarea
            id="pemasok-catatan"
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
            {proses ? "Menyimpan..." : "Simpan pemasok"}
          </Button>
        </div>
      </form>
    </ModalDasbor>
  );
}

export function DaftarPemasok() {
  const [data, setData] = useState<HalamanPemasok | null>(null);
  const [memuat, setMemuat] = useState(true);
  const [galat, setGalat] = useState("");
  const [cari, setCari] = useState("");
  const [q, setQ] = useState("");
  const [aktif, setAktif] = useState("");
  const [halaman, setHalaman] = useState(1);
  const [form, setForm] = useState<{ terbuka: boolean; pemasok: Pemasok | null }>({
    terbuka: false,
    pemasok: null,
  });
  const [ubahStatus, setUbahStatus] = useState<Pemasok | null>(null);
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
    if (aktif) params.set("aktif", aktif);
    try {
      setData(await api<HalamanPemasok>(`/pengadaan/pemasok/?${params}`));
    } catch (err) {
      setGalat(pesanAksi(err) || "Gagal memuat pemasok.");
    } finally {
      setMemuat(false);
    }
  }, [halaman, q, aktif]);

  useEffect(() => {
    void muat();
  }, [muat]);

  async function konfirmasiStatus() {
    if (!ubahStatus) return;
    setProses(true);
    try {
      await api(`/pengadaan/pemasok/${ubahStatus.id}/`, {
        method: "PATCH",
        body: { aktif: !ubahStatus.aktif },
      });
      toast.success(ubahStatus.aktif ? "Pemasok dinonaktifkan." : "Pemasok diaktifkan.");
      setUbahStatus(null);
      await muat();
    } catch (err) {
      toast.error(pesanAksi(err) || "Gagal mengubah status pemasok.");
    } finally {
      setProses(false);
    }
  }

  const kolom: ColumnDef<Pemasok, unknown>[] = [
    {
      id: "nama",
      header: "Pemasok",
      cell: ({ row }) => (
        <>
          {row.original.nama}
          {row.original.kontak && (
            <span className="block text-[10.5px] text-dash-text-muted">
              {row.original.kontak}
            </span>
          )}
        </>
      ),
    },
    {
      id: "kontak",
      header: "Kontak",
      enableSorting: false,
      cell: ({ row }) => (
        <span className="whitespace-nowrap">
          {row.original.telepon || "—"}
          {row.original.email && (
            <span className="block text-[10.5px] text-dash-text-muted">
              {row.original.email}
            </span>
          )}
        </span>
      ),
    },
    {
      id: "status",
      header: "Status",
      enableSorting: false,
      cell: ({ row }) => (
        <span
          className={`inline-flex rounded-full border px-2 py-0.5 text-[10.5px] ${
            row.original.aktif
              ? "border-dash-primary text-dash-primary"
              : "border-dash-border text-dash-text-muted"
          }`}
        >
          {row.original.aktif ? "Aktif" : "Nonaktif"}
        </span>
      ),
    },
    {
      id: "dibuat",
      header: "Dibuat",
      enableSorting: false,
      cell: ({ row }) => (
        <span className="whitespace-nowrap">{tanggalJakarta(row.original.dibuat)}</span>
      ),
    },
    {
      id: "aksi",
      header: "Aksi",
      enableSorting: false,
      cell: ({ row }) => (
        <div className="flex flex-wrap justify-end gap-2">
          <Button
            type="button"
            variant="outline"
            size="sm"
            className="h-8 px-2.5 text-[11.5px]"
            onClick={() => setForm({ terbuka: true, pemasok: row.original })}
          >
            Ubah
          </Button>
          <Button
            type="button"
            variant="outline"
            size="sm"
            className="h-8 px-2.5 text-[11.5px]"
            onClick={() => setUbahStatus(row.original)}
          >
            {row.original.aktif ? "Nonaktifkan" : "Aktifkan"}
          </Button>
        </div>
      ),
    },
  ];

  const kosong = q ? "Tidak ada pemasok yang cocok dengan pencarian." : "Belum ada pemasok.";

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl">Pemasok</h1>
          <p className="mt-1 text-[12px] text-dash-text-muted">
            Kelola data pemasok pengadaan. Pemasok yang tidak dipakai lagi cukup
            dinonaktifkan.
          </p>
        </div>
        <div className="flex gap-2">
          <a
            href="/api/v1/laporan/supplier/ekspor/?periode=tahun-ini"
            download
            className="tombol-sekunder h-9 px-3 text-[11.5px]"
          >
            Unduh CSV
          </a>
          <Button type="button" onClick={() => setForm({ terbuka: true, pemasok: null })}>
            Tambah pemasok
          </Button>
        </div>
      </header>

      <section className="panel-dasbor" aria-labelledby="judul-pemasok">
        <h2 id="judul-pemasok" className="font-sans text-[13px] font-semibold">
          Daftar pemasok
        </h2>
        <div className="mb-3 mt-3 flex flex-wrap gap-2">
          <Input
            type="search"
            value={cari}
            onChange={(e) => setCari(e.target.value)}
            placeholder="Cari nama, kontak, atau telepon..."
            aria-label="Cari pemasok"
            className="max-w-md"
          />
          <select
            className="input-dasbor max-w-[180px]"
            value={aktif}
            onChange={(e) => {
              setAktif(e.target.value);
              setHalaman(1);
            }}
            aria-label="Filter status pemasok"
          >
            <option value="">Semua status</option>
            <option value="true">Aktif</option>
            <option value="false">Nonaktif</option>
          </select>
        </div>
        {memuat ? (
          <div role="status" aria-label="Memuat pemasok" className="space-y-2">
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
        <FormPemasok
          key={form.pemasok?.id ?? "baru"}
          pemasok={form.pemasok}
          onTutup={() => setForm({ terbuka: false, pemasok: null })}
          onBerhasil={async (pesan) => {
            toast.success(pesan);
            setForm({ terbuka: false, pemasok: null });
            await muat();
          }}
        />
      )}

      <DialogKonfirmasi
        terbuka={ubahStatus !== null}
        judul={ubahStatus?.aktif ? "Nonaktifkan pemasok" : "Aktifkan pemasok"}
        labelKonfirmasi={ubahStatus?.aktif ? "Nonaktifkan" : "Aktifkan"}
        proses={proses}
        onBatal={() => setUbahStatus(null)}
        onKonfirmasi={konfirmasiStatus}
      >
        <p>
          {ubahStatus?.aktif
            ? `${ubahStatus?.nama} tidak akan bisa dipilih untuk pengadaan baru. Riwayat pembelian tetap tersimpan.`
            : `${ubahStatus?.nama} akan bisa dipilih kembali untuk pengadaan.`}
        </p>
      </DialogKonfirmasi>
    </div>
  );
}
