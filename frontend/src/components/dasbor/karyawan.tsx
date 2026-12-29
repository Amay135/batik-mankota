"use client";

import { useCallback, useEffect, useState } from "react";
import type { ColumnDef } from "@tanstack/react-table";
import { toast } from "sonner";

import { api, galatPerField, pesanAksi } from "@/lib/api";
import { tanggalJakarta } from "@/lib/format";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import type {
  Akun,
  HalamanKaryawanKelola,
  KaryawanKelola,
  PatchedKaryawan,
} from "@/types/skema";

import { DataTable } from "./data-table";
import { EmptyState, ErrorState } from "./keadaan";
import { ModalDasbor } from "./modal-dasbor";

const PER_HALAMAN = 25;
const LABEL = "mb-1.5 block text-[11px] text-dash-text-muted";

function FormKaryawan({
  karyawan,
  akun,
  onTutup,
  onBerhasil,
}: {
  karyawan: KaryawanKelola | null;
  akun: Akun[];
  onTutup: () => void;
  onBerhasil: (pesan: string) => Promise<void>;
}) {
  const [form, setForm] = useState({
    nama: karyawan?.nama ?? "",
    hp: karyawan?.hp ?? "",
    jabatan: karyawan?.jabatan ?? "",
    alamat: karyawan?.alamat ?? "",
    tanggal_mulai_kerja: karyawan?.tanggal_mulai_kerja ?? "",
    akun_id: karyawan?.akun_id ? String(karyawan.akun_id) : "",
    aktif: karyawan?.aktif ?? true,
  });
  const [galatField, setGalatField] = useState<Record<string, string>>({});
  const [galatUmum, setGalatUmum] = useState("");
  const [proses, setProses] = useState(false);

  function ubah(kunci: keyof typeof form, nilai: string | boolean) {
    setForm((f) => ({ ...f, [kunci]: nilai }));
  }

  async function simpan(e: React.FormEvent) {
    e.preventDefault();
    setGalatField({});
    setGalatUmum("");
    if (!form.nama.trim()) {
      setGalatField({ nama: "Nama karyawan wajib diisi." });
      return;
    }
    setProses(true);
    const body: PatchedKaryawan = {
      nama: form.nama.trim(),
      hp: form.hp.trim(),
      jabatan: form.jabatan.trim(),
      alamat: form.alamat.trim(),
      tanggal_mulai_kerja: form.tanggal_mulai_kerja || null,
      akun_id: form.akun_id ? Number(form.akun_id) : null,
      aktif: form.aktif,
    };
    try {
      if (karyawan) {
        await api(`/kasir/kelola/karyawan/${karyawan.id}/`, {
          method: "PATCH",
          body,
        });
      } else {
        await api("/kasir/kelola/karyawan/", { method: "POST", body });
      }
      await onBerhasil(
        karyawan ? "Data karyawan diperbarui." : "Karyawan baru ditambahkan.",
      );
    } catch (err) {
      const perField = galatPerField(err);
      setGalatField(perField);
      if (Object.keys(perField).length === 0) {
        setGalatUmum(pesanAksi(err) || "Gagal menyimpan karyawan.");
      }
    } finally {
      setProses(false);
    }
  }

  const opsiAkun = akun.filter((a) => a.is_active || a.id === karyawan?.akun_id);

  return (
    <ModalDasbor
      terbuka
      judul={karyawan ? "Ubah data karyawan" : "Tambah karyawan"}
      onTutup={onTutup}
    >
      <form onSubmit={simpan} className="space-y-4">
        <div className="grid gap-3 sm:grid-cols-2">
          <div>
            <Label htmlFor="karyawan-nama" className={LABEL}>
              Nama lengkap
            </Label>
            <Input
              id="karyawan-nama"
              value={form.nama}
              onChange={(e) => ubah("nama", e.target.value)}
              autoFocus
            />
          </div>
          <div>
            <Label htmlFor="karyawan-hp" className={LABEL}>
              Nomor HP
            </Label>
            <Input
              id="karyawan-hp"
              type="tel"
              inputMode="tel"
              value={form.hp}
              onChange={(e) => ubah("hp", e.target.value)}
            />
          </div>
          <div>
            <Label htmlFor="karyawan-jabatan" className={LABEL}>
              Jabatan
            </Label>
            <Input
              id="karyawan-jabatan"
              value={form.jabatan}
              onChange={(e) => ubah("jabatan", e.target.value)}
              placeholder="Mis. Kasir, Admin Toko"
            />
          </div>
          <div>
            <Label htmlFor="karyawan-mulai" className={LABEL}>
              Tanggal mulai bekerja
            </Label>
            <Input
              id="karyawan-mulai"
              type="date"
              value={form.tanggal_mulai_kerja}
              onChange={(e) => ubah("tanggal_mulai_kerja", e.target.value)}
            />
          </div>
          <div>
            <Label htmlFor="karyawan-akun" className={LABEL}>
              Akun pengguna
            </Label>
            <select
              id="karyawan-akun"
              className="input-dasbor"
              value={form.akun_id}
              onChange={(e) => ubah("akun_id", e.target.value)}
            >
              <option value="">Tanpa akun</option>
              {opsiAkun.map((a) => (
                <option key={a.id} value={a.id}>
                  {a.nama_lengkap || a.email} ({a.role})
                </option>
              ))}
            </select>
          </div>
          <div>
            <Label htmlFor="karyawan-status" className={LABEL}>
              Status karyawan
            </Label>
            <select
              id="karyawan-status"
              className="input-dasbor"
              value={form.aktif ? "aktif" : "nonaktif"}
              onChange={(e) => ubah("aktif", e.target.value === "aktif")}
            >
              <option value="aktif">Aktif</option>
              <option value="nonaktif">Nonaktif</option>
            </select>
          </div>
        </div>
        <div>
          <Label htmlFor="karyawan-alamat" className={LABEL}>
            Alamat
          </Label>
          <Textarea
            id="karyawan-alamat"
            rows={2}
            value={form.alamat}
            onChange={(e) => ubah("alamat", e.target.value)}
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
            {proses ? "Menyimpan..." : "Simpan karyawan"}
          </Button>
        </div>
      </form>
    </ModalDasbor>
  );
}

function DetailKaryawan({
  karyawan,
  onTutup,
  onUbah,
}: {
  karyawan: KaryawanKelola;
  onTutup: () => void;
  onUbah: () => void;
}) {
  const baris: [string, string][] = [
    ["Nama lengkap", karyawan.nama],
    ["Nomor HP", karyawan.hp || "—"],
    ["Jabatan", karyawan.jabatan || "—"],
    ["Alamat", karyawan.alamat || "—"],
    [
      "Tanggal mulai bekerja",
      karyawan.tanggal_mulai_kerja
        ? tanggalJakarta(`${karyawan.tanggal_mulai_kerja}T00:00:00+07:00`)
        : "—",
    ],
    ["Akun pengguna", karyawan.akun ?? "Tidak tertaut"],
    ["Status", karyawan.aktif ? "Aktif" : "Nonaktif"],
  ];
  return (
    <ModalDasbor terbuka judul="Detail karyawan" onTutup={onTutup}>
      <dl className="space-y-2 text-[12px]">
        {baris.map(([label, nilai]) => (
          <div key={label} className="flex gap-3">
            <dt className="w-44 shrink-0 text-dash-text-muted">{label}</dt>
            <dd className="min-w-0 break-words">{nilai}</dd>
          </div>
        ))}
      </dl>
      <div className="mt-4 flex justify-end gap-2 border-t border-dash-border pt-3">
        <Button type="button" variant="outline" onClick={onTutup}>
          Tutup
        </Button>
        <Button type="button" onClick={onUbah}>
          Ubah data
        </Button>
      </div>
    </ModalDasbor>
  );
}

export function DaftarKaryawan() {
  const [data, setData] = useState<HalamanKaryawanKelola | null>(null);
  const [akun, setAkun] = useState<Akun[]>([]);
  const [jabatan, setJabatan] = useState<string[]>([]);
  const [memuat, setMemuat] = useState(true);
  const [galat, setGalat] = useState("");
  const [cari, setCari] = useState("");
  const [q, setQ] = useState("");
  const [status, setStatus] = useState("");
  const [filterJabatan, setFilterJabatan] = useState("");
  const [halaman, setHalaman] = useState(1);
  const [form, setForm] = useState<{ terbuka: boolean; karyawan: KaryawanKelola | null }>({
    terbuka: false,
    karyawan: null,
  });
  const [detail, setDetail] = useState<KaryawanKelola | null>(null);

  useEffect(() => {
    const timer = setTimeout(() => {
      setQ(cari.trim());
      setHalaman(1);
    }, 300);
    return () => clearTimeout(timer);
  }, [cari]);

  useEffect(() => {
    api<Akun[]>("/auth/akun/")
      .then(setAkun)
      .catch(() => {});
    api<string[]>("/kasir/kelola/karyawan/jabatan/")
      .then(setJabatan)
      .catch(() => {});
  }, []);

  const muat = useCallback(async () => {
    setMemuat(true);
    setGalat("");
    const params = new URLSearchParams({ page: String(halaman) });
    if (q) params.set("q", q);
    if (status) params.set("status", status);
    if (filterJabatan) params.set("jabatan", filterJabatan);
    try {
      setData(await api<HalamanKaryawanKelola>(`/kasir/kelola/karyawan/?${params}`));
    } catch (err) {
      setGalat(pesanAksi(err) || "Gagal memuat data karyawan.");
    } finally {
      setMemuat(false);
    }
  }, [halaman, q, status, filterJabatan]);

  useEffect(() => {
    void muat();
  }, [muat]);

  async function ubahAktif(k: KaryawanKelola) {
    try {
      await api(`/kasir/kelola/karyawan/${k.id}/`, {
        method: "PATCH",
        body: { aktif: !k.aktif } satisfies PatchedKaryawan,
      });
      toast.success(k.aktif ? "Karyawan dinonaktifkan." : "Karyawan diaktifkan.");
      await muat();
    } catch (err) {
      toast.error(pesanAksi(err) || "Gagal mengubah status karyawan.");
    }
  }

  const kolom: ColumnDef<KaryawanKelola, unknown>[] = [
    {
      id: "nama",
      header: "Nama karyawan",
      cell: ({ row }) => (
        <>
          <span className="font-medium">{row.original.nama}</span>
          <span className="block text-[10.5px] text-dash-text-muted">
            {row.original.jabatan || "Tanpa jabatan"}
          </span>
        </>
      ),
    },
    {
      id: "hp",
      header: "Nomor HP",
      enableSorting: false,
      cell: ({ row }) => <span className="whitespace-nowrap">{row.original.hp || "—"}</span>,
    },
    {
      id: "akun",
      header: "Akun",
      enableSorting: false,
      cell: ({ row }) => row.original.akun || "—",
    },
    {
      id: "mulai",
      header: "Mulai Bekerja",
      enableSorting: false,
      cell: ({ row }) => (
        <span className="whitespace-nowrap">
          {row.original.tanggal_mulai_kerja
            ? tanggalJakarta(`${row.original.tanggal_mulai_kerja}T00:00:00+07:00`)
            : "—"}
        </span>
      ),
    },
    {
      id: "status",
      header: "Status",
      enableSorting: false,
      cell: ({ row }) => (
        <Badge
          variant="outline"
          className={
            row.original.aktif
              ? "border-emerald-200 bg-emerald-50 text-emerald-800"
              : "border-dash-border bg-dash-bg-alt text-dash-text-muted"
          }
        >
          {row.original.aktif ? "Aktif" : "Nonaktif"}
        </Badge>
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
            onClick={() => setDetail(row.original)}
          >
            Detail
          </Button>
          <Button
            type="button"
            variant="outline"
            size="sm"
            className="h-8 px-2.5 text-[11.5px]"
            onClick={() => setForm({ terbuka: true, karyawan: row.original })}
          >
            Ubah
          </Button>
          <Button
            type="button"
            variant="outline"
            size="sm"
            className="h-8 px-2.5 text-[11.5px]"
            onClick={() => void ubahAktif(row.original)}
          >
            {row.original.aktif ? "Nonaktifkan" : "Aktifkan"}
          </Button>
        </div>
      ),
    },
  ];

  const kosong =
    q || status || filterJabatan
      ? "Tidak ada karyawan yang cocok dengan filter."
      : "Belum ada data karyawan. Tambahkan karyawan pertama.";

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl">Data Karyawan</h1>
          <p className="mt-1 text-[12px] text-dash-text-muted">
            Kelola data karyawan toko dan tautkan dengan akun pengguna.
          </p>
        </div>
        <Button type="button" onClick={() => setForm({ terbuka: true, karyawan: null })}>
          Tambah karyawan
        </Button>
      </header>

      <section className="panel-dasbor" aria-labelledby="judul-karyawan">
        <h2 id="judul-karyawan" className="font-sans text-[13px] font-semibold">
          Daftar karyawan
        </h2>
        <div className="mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <Input
            type="search"
            value={cari}
            onChange={(e) => {
              setCari(e.target.value);
            }}
            placeholder="Cari nama, HP, atau jabatan..."
            aria-label="Cari karyawan"
          />
          <select
            className="input-dasbor"
            aria-label="Filter status karyawan"
            value={status}
            onChange={(e) => {
              setStatus(e.target.value);
              setHalaman(1);
            }}
          >
            <option value="">Semua status</option>
            <option value="aktif">Aktif</option>
            <option value="nonaktif">Nonaktif</option>
          </select>
          <select
            className="input-dasbor"
            aria-label="Filter jabatan"
            value={filterJabatan}
            onChange={(e) => {
              setFilterJabatan(e.target.value);
              setHalaman(1);
            }}
          >
            <option value="">Semua jabatan</option>
            {jabatan.map((j) => (
              <option key={j} value={j}>
                {j}
              </option>
            ))}
          </select>
        </div>

        <div className="mt-3">
          {memuat ? (
            <p role="status" className="py-6 text-[12px] text-dash-text-muted">
              Memuat data karyawan...
            </p>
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

      {form.terbuka && (
        <FormKaryawan
          key={form.karyawan?.id ?? "baru"}
          karyawan={form.karyawan}
          akun={akun}
          onTutup={() => setForm({ terbuka: false, karyawan: null })}
          onBerhasil={async (pesan) => {
            toast.success(pesan);
            setForm({ terbuka: false, karyawan: null });
            await muat();
            api<string[]>("/kasir/kelola/karyawan/jabatan/")
              .then(setJabatan)
              .catch(() => {});
          }}
        />
      )}

      {detail && (
        <DetailKaryawan
          karyawan={detail}
          onTutup={() => setDetail(null)}
          onUbah={() => {
            const k = detail;
            setDetail(null);
            setForm({ terbuka: true, karyawan: k });
          }}
        />
      )}
    </div>
  );
}
