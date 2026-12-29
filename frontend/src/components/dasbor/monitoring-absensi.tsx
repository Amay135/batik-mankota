"use client";

import { useCallback, useEffect, useState } from "react";
import type { ColumnDef } from "@tanstack/react-table";
import { toast } from "sonner";

import { tanggalAbsen } from "@/lib/absensi";
import {
  KELAS_BADGE_ABSENSI,
  LABEL_STATUS_ABSENSI,
  OPSI_FILTER_STATUS,
  jamInput,
  jamWib,
  keIso,
} from "@/lib/absensi-admin";
import { api, galatPerField, pesanAksi } from "@/lib/api";
import { tanggalJakarta } from "@/lib/format";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import type {
  AbsensiAdmin,
  AbsensiAdminDetail,
  BuatAbsensiAdmin,
  HalamanAbsensiAdmin,
  HalamanKaryawanKelola,
  KaryawanKelola,
  PatchedKoreksiAbsensi,
  RingkasanAbsensi,
  StatusAbsensi,
} from "@/types/skema";

import { DataTable } from "./data-table";
import { EmptyState, ErrorState } from "./keadaan";
import { KartuKpi, LABEL_FILTER } from "./laporan-shared";
import { ModalDasbor } from "./modal-dasbor";

const PER_HALAMAN = 25;
const LABEL = "mb-1.5 block text-[11px] text-dash-text-muted";

const STATUS_FORM = [
  { nilai: "hadir", label: "Hadir" },
  { nilai: "terlambat", label: "Terlambat" },
  { nilai: "izin", label: "Izin" },
  { nilai: "sakit", label: "Sakit" },
] as const;

function BadgeStatus({ status }: { status: StatusAbsensi }) {
  return (
    <Badge variant="outline" className={`whitespace-nowrap ${KELAS_BADGE_ABSENSI[status]}`}>
      {LABEL_STATUS_ABSENSI[status]}
    </Badge>
  );
}

function durasiTeks(menit: number | null) {
  if (menit === null) return "—";
  const jam = Math.floor(menit / 60);
  const sisa = menit % 60;
  return sisa ? `${jam} jam ${sisa} menit` : `${jam} jam`;
}

const tidakBisaMasuk = (status: string) => status === "izin" || status === "sakit";

function FormAbsensi({
  absensi,
  karyawan,
  tanggalDefault,
  onTutup,
  onBerhasil,
}: {
  absensi: AbsensiAdminDetail | null;
  karyawan: KaryawanKelola[];
  tanggalDefault: string;
  onTutup: () => void;
  onBerhasil: (pesan: string) => Promise<void>;
}) {
  const [form, setForm] = useState(() => ({
    karyawan_id: absensi ? String(absensi.karyawan_id) : "",
    tanggal: absensi?.tanggal ?? tanggalDefault,
    status: (absensi?.status === "belum" ? "hadir" : (absensi?.status ?? "izin")) as
      | "hadir"
      | "terlambat"
      | "izin"
      | "sakit",
    masuk: jamInput(absensi?.masuk),
    pulang: jamInput(absensi?.pulang),
    keterangan: absensi?.keterangan ?? "",
    alasan: "",
  }));
  const [galatField, setGalatField] = useState<Record<string, string>>({});
  const [galatUmum, setGalatUmum] = useState("");
  const [proses, setProses] = useState(false);

  function ubah(kunci: keyof typeof form, nilai: string) {
    setForm((f) => {
      const baru = { ...f, [kunci]: nilai };
      if (kunci === "status" && tidakBisaMasuk(nilai)) {
        baru.masuk = "";
        baru.pulang = "";
      }
      return baru;
    });
  }

  async function simpan(e: React.FormEvent) {
    e.preventDefault();
    setGalatField({});
    setGalatUmum("");
    if (!absensi && !form.karyawan_id) {
      setGalatField({ karyawan_id: "Pilih karyawan." });
      return;
    }
    if (!form.tanggal) {
      setGalatField({ tanggal: "Tanggal wajib diisi." });
      return;
    }
    if (absensi && !form.alasan.trim()) {
      setGalatField({ alasan: "Alasan koreksi wajib diisi." });
      return;
    }
    setProses(true);
    const izinSakit = tidakBisaMasuk(form.status);
    const masuk = izinSakit ? null : keIso(form.tanggal, form.masuk);
    const pulang = izinSakit ? null : keIso(form.tanggal, form.pulang);
    try {
      if (absensi) {
        const body: PatchedKoreksiAbsensi = {
          tanggal: form.tanggal,
          status: form.status,
          masuk,
          pulang,
          keterangan: form.keterangan.trim(),
          alasan: form.alasan.trim(),
        };
        await api(`/kasir/kelola/absensi/${absensi.id}/`, { method: "PATCH", body });
      } else {
        const body: BuatAbsensiAdmin = {
          karyawan_id: Number(form.karyawan_id),
          tanggal: form.tanggal,
          status: form.status,
          keterangan: form.keterangan.trim(),
        };
        if (masuk) body.masuk = masuk;
        if (pulang) body.pulang = pulang;
        await api("/kasir/kelola/absensi/", { method: "POST", body });
      }
      await onBerhasil(absensi ? "Koreksi absensi disimpan." : "Absensi ditambahkan.");
    } catch (err) {
      const perField = galatPerField(err);
      setGalatField(perField);
      if (Object.keys(perField).length === 0) {
        setGalatUmum(pesanAksi(err) || "Gagal menyimpan absensi.");
      }
    } finally {
      setProses(false);
    }
  }

  return (
    <ModalDasbor
      terbuka
      judul={absensi ? `Koreksi absensi ${absensi.nama}` : "Tambah absensi manual"}
      onTutup={onTutup}
    >
      <form onSubmit={simpan} className="space-y-4">
        {absensi ? (
          <p className="text-[12px] text-dash-text-muted">
            Karyawan: <b className="font-medium text-dash-text">{absensi.nama}</b> (
            {absensi.jabatan || "tanpa jabatan"})
          </p>
        ) : (
          <div>
            <Label htmlFor="absensi-karyawan" className={LABEL}>
              Karyawan
            </Label>
            <select
              id="absensi-karyawan"
              className="input-dasbor"
              value={form.karyawan_id}
              onChange={(e) => ubah("karyawan_id", e.target.value)}
            >
              <option value="">Pilih karyawan</option>
              {karyawan.map((k) => (
                <option key={k.id} value={k.id}>
                  {k.nama}
                  {k.jabatan ? ` — ${k.jabatan}` : ""}
                </option>
              ))}
            </select>
          </div>
        )}

        <div className="grid gap-3 sm:grid-cols-2">
          <div>
            <Label htmlFor="absensi-tanggal" className={LABEL}>
              Tanggal
            </Label>
            <Input
              id="absensi-tanggal"
              type="date"
              value={form.tanggal}
              max={tanggalAbsen(new Date())}
              onChange={(e) => ubah("tanggal", e.target.value)}
              required
            />
          </div>
          <div>
            <Label htmlFor="absensi-status" className={LABEL}>
              Status kehadiran
            </Label>
            <select
              id="absensi-status"
              className="input-dasbor"
              value={form.status}
              onChange={(e) => ubah("status", e.target.value)}
            >
              {STATUS_FORM.map((s) => (
                <option key={s.nilai} value={s.nilai}>
                  {s.label}
                </option>
              ))}
            </select>
          </div>
          <div>
            <Label htmlFor="absensi-masuk" className={LABEL}>
              Jam masuk (WIB)
            </Label>
            <Input
              id="absensi-masuk"
              type="time"
              value={form.masuk}
              disabled={tidakBisaMasuk(form.status)}
              onChange={(e) => ubah("masuk", e.target.value)}
            />
          </div>
          <div>
            <Label htmlFor="absensi-pulang" className={LABEL}>
              Jam pulang (WIB)
            </Label>
            <Input
              id="absensi-pulang"
              type="time"
              value={form.pulang}
              disabled={tidakBisaMasuk(form.status)}
              onChange={(e) => ubah("pulang", e.target.value)}
            />
          </div>
        </div>
        <p className="text-[11px] text-dash-text-muted">
          Status Izin/Sakit tidak memerlukan jam masuk dan pulang.
        </p>
        <div>
          <Label htmlFor="absensi-keterangan" className={LABEL}>
            Keterangan
          </Label>
          <Textarea
            id="absensi-keterangan"
            rows={2}
            maxLength={255}
            value={form.keterangan}
            onChange={(e) => ubah("keterangan", e.target.value)}
            placeholder="Opsional, mis. alasan izin atau catatan"
          />
        </div>
        {absensi && (
          <div>
            <Label htmlFor="absensi-alasan" className={LABEL}>
              Alasan koreksi
            </Label>
            <Textarea
              id="absensi-alasan"
              rows={2}
              maxLength={255}
              value={form.alasan}
              onChange={(e) => ubah("alasan", e.target.value)}
              placeholder="Wajib, tercatat di log audit"
              required
            />
          </div>
        )}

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
            {proses ? "Menyimpan..." : absensi ? "Simpan koreksi" : "Simpan absensi"}
          </Button>
        </div>
      </form>
    </ModalDasbor>
  );
}

function DetailAbsensi({
  id,
  onTutup,
  onKoreksi,
}: {
  id: number;
  onTutup: () => void;
  onKoreksi: (detail: AbsensiAdminDetail) => void;
}) {
  const [detail, setDetail] = useState<AbsensiAdminDetail | null>(null);
  const [galat, setGalat] = useState("");

  useEffect(() => {
    let batal = false;
    api<AbsensiAdminDetail>(`/kasir/kelola/absensi/${id}/`)
      .then((d) => {
        if (!batal) setDetail(d);
      })
      .catch((err) => {
        if (!batal) setGalat(pesanAksi(err) || "Gagal memuat detail absensi.");
      });
    return () => {
      batal = true;
    };
  }, [id]);

  return (
    <ModalDasbor terbuka judul="Detail absensi" onTutup={onTutup}>
      {galat ? (
        <ErrorState pesan={galat} />
      ) : !detail ? (
        <p role="status" className="py-4 text-[12px] text-dash-text-muted">
          Memuat detail absensi...
        </p>
      ) : (
        <>
          <dl className="space-y-2 text-[12px]">
            {(
              [
                ["Nama karyawan", detail.nama],
                ["Jabatan", detail.jabatan || "—"],
                ["Nomor HP", detail.hp || "—"],
                ["Akun pengguna", detail.akun ?? "Tidak tertaut"],
                [
                  "Tanggal",
                  tanggalJakarta(`${detail.tanggal}T00:00:00+07:00`),
                ],
                ["Jam masuk", jamWib(detail.masuk)],
                ["Jam pulang", jamWib(detail.pulang)],
                ["Durasi bekerja", durasiTeks(detail.durasi_menit)],
                ["Status", LABEL_STATUS_ABSENSI[detail.status]],
                ["Keterangan", detail.keterangan || "—"],
                ["Tercatat oleh", detail.tercatat_oleh ?? "—"],
              ] as [string, string][]
            ).map(([label, nilai]) => (
              <div key={label} className="flex gap-3">
                <dt className="w-36 shrink-0 text-dash-text-muted">{label}</dt>
                <dd className="min-w-0 break-words">{nilai}</dd>
              </div>
            ))}
          </dl>
          <div className="mt-4 flex justify-end gap-2 border-t border-dash-border pt-3">
            <Button type="button" variant="outline" onClick={onTutup}>
              Tutup
            </Button>
            <Button type="button" onClick={() => onKoreksi(detail)}>
              Koreksi
            </Button>
          </div>
        </>
      )}
    </ModalDasbor>
  );
}

export function MonitoringAbsensi() {
  const hariIni = tanggalAbsen(new Date());
  const [tanggal, setTanggal] = useState(hariIni);
  const [bulan, setBulan] = useState("");
  const tanggalAktif = tanggal || hariIni;
  const [cari, setCari] = useState("");
  const [q, setQ] = useState("");
  const [jabatan, setJabatan] = useState("");
  const [status, setStatus] = useState("");
  const [halaman, setHalaman] = useState(1);
  const [data, setData] = useState<HalamanAbsensiAdmin | null>(null);
  const [ringkasan, setRingkasan] = useState<RingkasanAbsensi | null>(null);
  const [opsiJabatan, setOpsiJabatan] = useState<string[]>([]);
  const [karyawan, setKaryawan] = useState<KaryawanKelola[]>([]);
  const [memuat, setMemuat] = useState(true);
  const [galat, setGalat] = useState("");
  const [detailId, setDetailId] = useState<number | null>(null);
  const [form, setForm] = useState<{ terbuka: boolean; absensi: AbsensiAdminDetail | null }>(
    { terbuka: false, absensi: null },
  );

  useEffect(() => {
    const timer = setTimeout(() => {
      setQ(cari.trim());
      setHalaman(1);
    }, 300);
    return () => clearTimeout(timer);
  }, [cari]);

  useEffect(() => {
    api<string[]>("/kasir/kelola/karyawan/jabatan/")
      .then(setOpsiJabatan)
      .catch(() => {});
    api<HalamanKaryawanKelola>("/kasir/kelola/karyawan/?status=aktif&per_halaman=200")
      .then((d) => setKaryawan(d.results))
      .catch(() => {});
  }, []);

  const muatRincian = useCallback(async () => {
    const params = new URLSearchParams({ page: String(halaman) });
    if (q) params.set("q", q);
    if (jabatan) params.set("jabatan", jabatan);
    if (status) params.set("status", status);
    if (bulan) params.set("bulan", bulan);
    else params.set("tanggal", tanggalAktif);
    try {
      setData(await api<HalamanAbsensiAdmin>(`/kasir/kelola/absensi/?${params}`));
    } catch (err) {
      setGalat(pesanAksi(err) || "Gagal memuat data absensi.");
    }
  }, [bulan, tanggalAktif, halaman, q, jabatan, status]);

  const muatRingkasan = useCallback(async () => {
    const acuan = bulan ? hariIni : tanggalAktif;
    try {
      setRingkasan(
        await api<RingkasanAbsensi>(
          `/kasir/kelola/absensi/ringkasan/?tanggal=${acuan}`,
        ),
      );
    } catch {
      // Kartu statistik tambahan; kegagalannya tidak menutup tabel.
    }
  }, [bulan, tanggalAktif, hariIni]);

  useEffect(() => {
    setMemuat(true);
    setGalat("");
    void muatRincian().finally(() => setMemuat(false));
  }, [muatRincian]);

  useEffect(() => {
    void muatRingkasan();
  }, [muatRingkasan]);

  const muatUlang = useCallback(async () => {
    await Promise.all([muatRincian(), muatRingkasan()]);
  }, [muatRincian, muatRingkasan]);

  const kolom: ColumnDef<AbsensiAdmin, unknown>[] = [
    {
      id: "nama",
      header: "Nama karyawan",
      cell: ({ row }) => <span className="whitespace-nowrap">{row.original.nama}</span>,
    },
    {
      id: "jabatan",
      header: "Jabatan",
      enableSorting: false,
      cell: ({ row }) => row.original.jabatan || "—",
    },
    {
      id: "tanggal",
      header: "Tanggal",
      cell: ({ row }) => (
        <span className="whitespace-nowrap">
          {tanggalJakarta(`${row.original.tanggal}T00:00:00+07:00`)}
        </span>
      ),
    },
    {
      id: "masuk",
      header: "Jam masuk",
      enableSorting: false,
      cell: ({ row }) => jamWib(row.original.masuk),
    },
    {
      id: "pulang",
      header: "Jam pulang",
      enableSorting: false,
      cell: ({ row }) => jamWib(row.original.pulang),
    },
    {
      id: "status",
      header: "Status",
      enableSorting: false,
      cell: ({ row }) => <BadgeStatus status={row.original.status} />,
    },
    {
      id: "keterangan",
      header: "Keterangan",
      enableSorting: false,
      cell: ({ row }) => (
        <span className="block max-w-[200px] truncate" title={row.original.keterangan}>
          {row.original.keterangan || "—"}
        </span>
      ),
    },
    {
      id: "aksi",
      header: "Aksi",
      enableSorting: false,
      cell: ({ row }) =>
        row.original.id === null ? (
          <span className="text-dash-text-muted">—</span>
        ) : (
          <div className="flex justify-end gap-2">
            <Button
              type="button"
              variant="outline"
              size="sm"
              className="h-8 px-2.5 text-[11.5px]"
              onClick={() => setDetailId(row.original.id)}
            >
              Detail
            </Button>
            <Button
              type="button"
              variant="outline"
              size="sm"
              className="h-8 px-2.5 text-[11.5px]"
              onClick={async () => {
                try {
                  const d = await api<AbsensiAdminDetail>(
                    `/kasir/kelola/absensi/${row.original.id}/`,
                  );
                  setDetailId(null);
                  setForm({ terbuka: true, absensi: d });
                } catch (err) {
                  toast.error(pesanAksi(err) || "Gagal membuka form koreksi.");
                }
              }}
            >
              Koreksi
            </Button>
          </div>
        ),
    },
  ];

  const kosong =
    q || jabatan || status || bulan
      ? "Tidak ada data absensi yang cocok dengan filter."
      : "Belum ada data absensi untuk tanggal ini.";

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl">Monitoring Absensi</h1>
          <p className="mt-1 text-[12px] text-dash-text-muted">
            Pantau kehadiran seluruh karyawan, termasuk absensi dari kasir.
          </p>
        </div>
        <Button type="button" onClick={() => setForm({ terbuka: true, absensi: null })}>
          Tambah absensi
        </Button>
      </header>

      {ringkasan && (
        <section aria-label="Ringkasan absensi" className="grid gap-3 sm:grid-cols-2 xl:grid-cols-5">
          <KartuKpi label="Karyawan aktif" nilai={String(ringkasan.total_karyawan)} />
          <KartuKpi label="Hadir" nilai={String(ringkasan.hadir)} />
          <KartuKpi label="Terlambat" nilai={String(ringkasan.terlambat)} />
          <KartuKpi
            label="Izin / Sakit"
            nilai={`${ringkasan.izin} / ${ringkasan.sakit}`}
          />
          <KartuKpi label="Belum absen" nilai={String(ringkasan.belum_absen)} />
        </section>
      )}

      <section className="panel-dasbor" aria-labelledby="judul-monitoring">
        <h2 id="judul-monitoring" className="font-sans text-[13px] font-semibold">
          Data absensi
        </h2>
        <div className="mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <div>
            <Label htmlFor="absensi-filter-tanggal" className={LABEL_FILTER}>
              Tanggal
            </Label>
            <Input
              id="absensi-filter-tanggal"
              type="date"
              value={tanggal}
              onChange={(e) => {
                setTanggal(e.target.value);
                setBulan("");
                setHalaman(1);
              }}
            />
          </div>
          <div>
            <Label htmlFor="absensi-filter-bulan" className={LABEL_FILTER}>
              Bulan
            </Label>
            <Input
              id="absensi-filter-bulan"
              type="month"
              value={bulan}
              onChange={(e) => {
                setBulan(e.target.value);
                setHalaman(1);
              }}
            />
          </div>
          <div>
            <Label htmlFor="absensi-filter-status" className={LABEL_FILTER}>
              Status kehadiran
            </Label>
            <select
              id="absensi-filter-status"
              className="input-dasbor"
              value={status}
              onChange={(e) => {
                setStatus(e.target.value);
                setHalaman(1);
              }}
            >
              <option value="">Semua status</option>
              {OPSI_FILTER_STATUS.map((s) => (
                <option key={s.nilai} value={s.nilai}>
                  {s.label}
                </option>
              ))}
            </select>
          </div>
          <div>
            <Label htmlFor="absensi-filter-jabatan" className={LABEL_FILTER}>
              Jabatan
            </Label>
            <select
              id="absensi-filter-jabatan"
              className="input-dasbor"
              value={jabatan}
              onChange={(e) => {
                setJabatan(e.target.value);
                setHalaman(1);
              }}
            >
              <option value="">Semua jabatan</option>
              {opsiJabatan.map((j) => (
                <option key={j} value={j}>
                  {j}
                </option>
              ))}
            </select>
          </div>
          <div className="sm:col-span-2">
            <Label htmlFor="absensi-filter-cari" className={LABEL_FILTER}>
              Cari karyawan
            </Label>
            <Input
              id="absensi-filter-cari"
              type="search"
              value={cari}
              onChange={(e) => setCari(e.target.value)}
              placeholder="Cari nama karyawan..."
            />
          </div>
        </div>

        <div className="mt-4">
          {memuat ? (
            <p role="status" className="py-6 text-[12px] text-dash-text-muted">
              Memuat data absensi...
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

      {detailId !== null && (
        <DetailAbsensi
          id={detailId}
          onTutup={() => setDetailId(null)}
          onKoreksi={(detail) => {
            setDetailId(null);
            setForm({ terbuka: true, absensi: detail });
          }}
        />
      )}

      {form.terbuka && (
        <FormAbsensi
          key={form.absensi?.id ?? "baru"}
          absensi={form.absensi}
          karyawan={karyawan}
          tanggalDefault={bulan ? hariIni : tanggalAktif}
          onTutup={() => setForm({ terbuka: false, absensi: null })}
          onBerhasil={async (pesan) => {
            toast.success(pesan);
            setForm({ terbuka: false, absensi: null });
            await muatUlang();
          }}
        />
      )}
    </div>
  );
}
