"use client";

import { useEffect, useState } from "react";
import type { ColumnDef } from "@tanstack/react-table";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { api, pesanAksi } from "@/lib/api";
import { rupiah } from "@/lib/format";
import type {
  HalamanNilaiStok,
  HalamanProdukTerlaris,
  HalamanStokMenipis,
  KategoriAdmin,
  NilaiStok,
  ProdukTerlaris,
  StokMenipis,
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

// Sama dengan LaporanPagination.page_size di backend.
const PER_HALAMAN = 25;

const LABEL_STATUS: Record<string, string> = {
  menipis: "Menipis",
  kritis: "Kritis (terpesan penuh)",
  habis: "Habis",
};

const KELAS_STATUS: Record<string, string> = {
  menipis: "lencana lencana-redup",
  kritis: "lencana border-dash-star text-dash-star",
  habis: "lencana lencana-utama",
};

function useKategori() {
  const [kategori, setKategori] = useState<KategoriAdmin[]>([]);
  useEffect(() => {
    // Pilihan filter tambahan; kegagalannya tidak menutup laporan.
    api<KategoriAdmin[]>("/katalog/kelola/kategori/")
      .then(setKategori)
      .catch(() => setKategori([]));
  }, []);
  return kategori;
}

export function ProdukTerlarisTab({ query }: { query: string }) {
  const kategori = useKategori();
  const [data, setData] = useState<HalamanProdukTerlaris | null>(null);
  const [memuat, setMemuat] = useState(true);
  const [galat, setGalat] = useState("");
  const [urut, setUrut] = useState<"jumlah" | "omzet">("jumlah");
  const [filterKategori, setFilterKategori] = useState("");
  const [halaman, setHalaman] = useState(1);
  const [ulang, setUlang] = useState(0);

  useEffect(() => {
    let batal = false;
    setMemuat(true);
    setGalat("");
    const params = new URLSearchParams({ page: String(halaman), urut });
    if (filterKategori) params.set("kategori", filterKategori);
    api<HalamanProdukTerlaris>(`/laporan/produk-terlaris/?${query}&${params}`)
      .then((hasil) => {
        if (!batal) setData(hasil);
      })
      .catch((err) => {
        if (!batal) setGalat(pesanAksi(err) || "Gagal memuat produk terlaris.");
      })
      .finally(() => {
        if (!batal) setMemuat(false);
      });
    return () => {
      batal = true;
    };
  }, [query, urut, filterKategori, halaman, ulang]);

  const ekspor = new URLSearchParams({ urut });
  if (filterKategori) ekspor.set("kategori", filterKategori);

  const kolom: ColumnDef<ProdukTerlaris, unknown>[] = [
    {
      id: "produk",
      header: "Produk",
      cell: ({ row }) => (
        <span className="flex items-center gap-2">
          {row.original.gambar && (
            // eslint-disable-next-line @next/next/no-img-element
            <img
              src={row.original.gambar}
              alt=""
              width={36}
              height={36}
              className="h-9 w-9 rounded border border-dash-border object-cover"
            />
          )}
          <span>{row.original.produk}</span>
        </span>
      ),
    },
    { id: "sku", header: "SKU", cell: ({ row }) => row.original.sku },
    {
      id: "varian",
      header: "Varian",
      cell: ({ row }) => `${row.original.ukuran} · ${row.original.warna}`,
    },
    {
      id: "jumlah",
      header: "Terjual",
      cell: ({ row }) => (
        <span className="whitespace-nowrap">{row.original.jumlah_terjual}</span>
      ),
    },
    {
      id: "omzet",
      header: "Omzet",
      cell: ({ row }) => (
        <span className="whitespace-nowrap">{rupiah(row.original.omzet)}</span>
      ),
    },
    {
      id: "kontribusi",
      header: "Kontribusi",
      cell: ({ row }) => (
        <span className="whitespace-nowrap">{row.original.kontribusi_persen}%</span>
      ),
    },
  ];

  return (
    <section className="panel-dasbor" aria-labelledby="judul-terlaris">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h2 id="judul-terlaris" className="font-sans text-[13px] font-semibold">
            Produk terlaris
          </h2>
          <p className="mt-1 text-[11px] text-dash-text-muted">
            Peringkat per varian (SKU) dari item pesanan pada periode terpilih.
          </p>
        </div>
        <TombolUnduh href={`/api/v1/laporan/produk-terlaris/ekspor/?${query}&${ekspor}`} />
      </div>

      <div className="mt-3 flex flex-wrap items-end gap-3">
        <div className="min-w-[180px]">
          <Label htmlFor="terlaris-kategori" className={LABEL_FILTER}>
            Kategori
          </Label>
          <select
            id="terlaris-kategori"
            className="input-dasbor"
            value={filterKategori}
            onChange={(e) => {
              setFilterKategori(e.target.value);
              setHalaman(1);
            }}
          >
            <option value="">Semua kategori</option>
            {kategori.map((k) => (
              <option key={k.id} value={k.slug}>
                {k.nama}
              </option>
            ))}
          </select>
        </div>
        <div className="flex items-center gap-2 pb-0.5">
          <span className="text-[11px] text-dash-text-muted">Urutkan:</span>
          <Button
            type="button"
            size="sm"
            className="h-8 px-3 text-[11.5px]"
            variant={urut === "jumlah" ? "default" : "outline"}
            onClick={() => {
              setUrut("jumlah");
              setHalaman(1);
            }}
          >
            Terjual
          </Button>
          <Button
            type="button"
            size="sm"
            className="h-8 px-3 text-[11.5px]"
            variant={urut === "omzet" ? "default" : "outline"}
            onClick={() => {
              setUrut("omzet");
              setHalaman(1);
            }}
          >
            Omzet
          </Button>
        </div>
      </div>

      <div className="mt-4">
        {memuat ? (
          <MemuatTabel label="Memuat produk terlaris" />
        ) : galat ? (
          <GalatUlang pesan={galat} onUlang={() => setUlang((n) => n + 1)} />
        ) : data ? (
          <DataTable
            kolom={kolom}
            data={data.results}
            total={data.count}
            halaman={halaman}
            perHalaman={PER_HALAMAN}
            onHalaman={setHalaman}
            kosong="Belum ada produk terjual pada periode ini."
          />
        ) : (
          <EmptyState pesan="Belum ada produk terjual pada periode ini." />
        )}
      </div>
    </section>
  );
}

export function NilaiStokTab() {
  const kategori = useKategori();
  const [data, setData] = useState<HalamanNilaiStok | null>(null);
  const [memuat, setMemuat] = useState(true);
  const [galat, setGalat] = useState("");
  const [cari, setCari] = useState("");
  const [q, setQ] = useState("");
  const [filterKategori, setFilterKategori] = useState("");
  const [urut, setUrut] = useState<"nilai" | "stok">("nilai");
  const [halaman, setHalaman] = useState(1);
  const [ulang, setUlang] = useState(0);

  // Ketik cepat tidak membanjiri API; pencarian tetap di server.
  useEffect(() => {
    const timer = setTimeout(() => {
      setQ(cari.trim());
      setHalaman(1);
    }, 300);
    return () => clearTimeout(timer);
  }, [cari]);

  useEffect(() => {
    let batal = false;
    setMemuat(true);
    setGalat("");
    const params = new URLSearchParams({ page: String(halaman), urut });
    if (q) params.set("q", q);
    if (filterKategori) params.set("kategori", filterKategori);
    api<HalamanNilaiStok>(`/laporan/nilai-stok/?${params}`)
      .then((hasil) => {
        if (!batal) setData(hasil);
      })
      .catch((err) => {
        if (!batal) setGalat(pesanAksi(err) || "Gagal memuat nilai stok.");
      })
      .finally(() => {
        if (!batal) setMemuat(false);
      });
    return () => {
      batal = true;
    };
  }, [q, filterKategori, urut, halaman, ulang]);

  const ekspor = new URLSearchParams({ urut });
  if (q) ekspor.set("q", q);
  if (filterKategori) ekspor.set("kategori", filterKategori);

  const kolom: ColumnDef<NilaiStok, unknown>[] = [
    { id: "produk", header: "Produk", cell: ({ row }) => row.original.produk },
    { id: "sku", header: "SKU", cell: ({ row }) => row.original.sku },
    {
      id: "varian",
      header: "Varian",
      cell: ({ row }) => `${row.original.ukuran} · ${row.original.warna}`,
    },
    {
      id: "fisik",
      header: "Stok Fisik",
      cell: ({ row }) => (
        <span className="whitespace-nowrap">{row.original.stok_fisik}</span>
      ),
    },
    {
      id: "reserved",
      header: "Reserved",
      cell: ({ row }) => (
        <span className="whitespace-nowrap">{row.original.stok_terpesan}</span>
      ),
    },
    {
      id: "tersedia",
      header: "Tersedia",
      cell: ({ row }) => (
        <span className="whitespace-nowrap">{row.original.stok_tersedia}</span>
      ),
    },
    {
      id: "modal",
      header: "Harga Modal",
      cell: ({ row }) => (
        <span className="whitespace-nowrap">{rupiah(row.original.harga_beli)}</span>
      ),
    },
    {
      id: "nilai",
      header: "Nilai Stok",
      cell: ({ row }) => (
        <span className="whitespace-nowrap">{rupiah(row.original.nilai_stok)}</span>
      ),
    },
  ];

  return (
    <div className="space-y-4">
      {data && (
        <section aria-label="Ringkasan nilai stok" className="space-y-2">
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
            <KartuKpi label="SKU berstok" nilai={String(data.ringkasan.jumlah_sku)} />
            <KartuKpi label="Total unit" nilai={String(data.ringkasan.total_unit)} />
            <KartuKpi label="Total nilai persediaan" nilai={rupiah(data.ringkasan.total_nilai)} />
            <KartuKpi
              label="Varian tanpa harga modal"
              nilai={String(data.ringkasan.varian_tanpa_harga_modal)}
            />
          </div>
          {data.ringkasan.varian_tanpa_harga_modal > 0 && (
            <p className="text-[11px] text-dash-text-muted">
              {data.ringkasan.varian_tanpa_harga_modal} varian belum memiliki harga
              modal (Rp0). Nilainya dihitung Rp0, bukan ditebak dari harga jual.
            </p>
          )}
        </section>
      )}

      <section className="panel-dasbor" aria-labelledby="judul-nilai-stok">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div>
            <h2 id="judul-nilai-stok" className="font-sans text-[13px] font-semibold">
              Nilai persediaan
            </h2>
            <p className="mt-1 text-[11px] text-dash-text-muted">
              Kondisi saat ini, tidak mengikuti filter periode penjualan.
            </p>
          </div>
          <TombolUnduh href={`/api/v1/laporan/nilai-stok/ekspor/?${ekspor}`} />
        </div>

        <div className="mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <div className="sm:col-span-2">
            <Label htmlFor="nilai-stok-q" className={LABEL_FILTER}>
              Cari
            </Label>
            <Input
              id="nilai-stok-q"
              type="search"
              placeholder="Nama produk atau SKU"
              value={cari}
              onChange={(e) => setCari(e.target.value)}
            />
          </div>
          <div>
            <Label htmlFor="nilai-stok-kategori" className={LABEL_FILTER}>
              Kategori
            </Label>
            <select
              id="nilai-stok-kategori"
              className="input-dasbor"
              value={filterKategori}
              onChange={(e) => {
                setFilterKategori(e.target.value);
                setHalaman(1);
              }}
            >
              <option value="">Semua kategori</option>
              {kategori.map((k) => (
                <option key={k.id} value={k.slug}>
                  {k.nama}
                </option>
              ))}
            </select>
          </div>
          <div>
            <span className={LABEL_FILTER}>Urutkan</span>
            <div className="flex gap-2">
              <Button
                type="button"
                size="sm"
                className="h-8 px-3 text-[11.5px]"
                variant={urut === "nilai" ? "default" : "outline"}
                onClick={() => {
                  setUrut("nilai");
                  setHalaman(1);
                }}
              >
                Nilai
              </Button>
              <Button
                type="button"
                size="sm"
                className="h-8 px-3 text-[11.5px]"
                variant={urut === "stok" ? "default" : "outline"}
                onClick={() => {
                  setUrut("stok");
                  setHalaman(1);
                }}
              >
                Stok
              </Button>
            </div>
          </div>
        </div>

        <div className="mt-4">
          {memuat ? (
            <MemuatTabel label="Memuat nilai stok" />
          ) : galat ? (
            <GalatUlang pesan={galat} onUlang={() => setUlang((n) => n + 1)} />
          ) : data ? (
            <DataTable
              kolom={kolom}
              data={data.results}
              total={data.count}
              halaman={halaman}
              perHalaman={PER_HALAMAN}
              onHalaman={setHalaman}
              kosong="Belum ada varian dengan stok fisik."
            />
          ) : (
            <EmptyState pesan="Belum ada varian dengan stok fisik." />
          )}
        </div>

        <p className="mt-3 text-[11px] text-dash-text-muted">
          Nilai stok = stok fisik × harga modal saat ini. Stok tersedia = stok fisik −
          reserved; reserved tidak mengurangi nilai persediaan.
        </p>
      </section>
    </div>
  );
}

export function StokMenipisTab() {
  const [data, setData] = useState<HalamanStokMenipis | null>(null);
  const [memuat, setMemuat] = useState(true);
  const [galat, setGalat] = useState("");
  const [cari, setCari] = useState("");
  const [q, setQ] = useState("");
  const [status, setStatus] = useState("");
  const [halaman, setHalaman] = useState(1);
  const [ulang, setUlang] = useState(0);

  useEffect(() => {
    const timer = setTimeout(() => {
      setQ(cari.trim());
      setHalaman(1);
    }, 300);
    return () => clearTimeout(timer);
  }, [cari]);

  useEffect(() => {
    let batal = false;
    setMemuat(true);
    setGalat("");
    const params = new URLSearchParams({ page: String(halaman) });
    if (q) params.set("q", q);
    if (status) params.set("status", status);
    api<HalamanStokMenipis>(`/laporan/stok-menipis/?${params}`)
      .then((hasil) => {
        if (!batal) setData(hasil);
      })
      .catch((err) => {
        if (!batal) setGalat(pesanAksi(err) || "Gagal memuat stok menipis.");
      })
      .finally(() => {
        if (!batal) setMemuat(false);
      });
    return () => {
      batal = true;
    };
  }, [q, status, halaman, ulang]);

  const ekspor = new URLSearchParams();
  if (q) ekspor.set("q", q);
  if (status) ekspor.set("status", status);

  const kolom: ColumnDef<StokMenipis, unknown>[] = [
    { id: "produk", header: "Produk", cell: ({ row }) => row.original.produk },
    { id: "sku", header: "SKU", cell: ({ row }) => row.original.sku },
    {
      id: "varian",
      header: "Varian",
      cell: ({ row }) => `${row.original.ukuran} · ${row.original.warna}`,
    },
    {
      id: "fisik",
      header: "Stok Fisik",
      cell: ({ row }) => (
        <span className="whitespace-nowrap">{row.original.stok_fisik}</span>
      ),
    },
    {
      id: "reserved",
      header: "Reserved",
      cell: ({ row }) => (
        <span className="whitespace-nowrap">{row.original.stok_terpesan}</span>
      ),
    },
    {
      id: "tersedia",
      header: "Tersedia",
      cell: ({ row }) => (
        <span className="whitespace-nowrap">{row.original.stok_tersedia}</span>
      ),
    },
    {
      id: "minimum",
      header: "Minimum",
      cell: ({ row }) => (
        <span className="whitespace-nowrap">{row.original.stok_minimum}</span>
      ),
    },
    {
      id: "status",
      header: "Status",
      cell: ({ row }) => (
        <span className={KELAS_STATUS[row.original.status] ?? "lencana lencana-redup"}>
          {LABEL_STATUS[row.original.status] ?? row.original.status}
        </span>
      ),
    },
  ];

  return (
    <section className="panel-dasbor" aria-labelledby="judul-stok-menipis">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h2 id="judul-stok-menipis" className="font-sans text-[13px] font-semibold">
            Stok menipis
          </h2>
          <p className="mt-1 text-[11px] text-dash-text-muted">
            Kondisi saat ini berdasarkan stok tersedia dan batas minimum per varian.
          </p>
        </div>
        <TombolUnduh href={`/api/v1/laporan/stok-menipis/ekspor/?${ekspor}`} />
      </div>

      <div className="mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <div className="sm:col-span-2">
          <Label htmlFor="menipis-laporan-q" className={LABEL_FILTER}>
            Cari
          </Label>
          <Input
            id="menipis-laporan-q"
            type="search"
            placeholder="Nama produk atau SKU"
            value={cari}
            onChange={(e) => setCari(e.target.value)}
          />
        </div>
        <div>
          <Label htmlFor="menipis-laporan-status" className={LABEL_FILTER}>
            Status
          </Label>
          <select
            id="menipis-laporan-status"
            className="input-dasbor"
            value={status}
            onChange={(e) => {
              setStatus(e.target.value);
              setHalaman(1);
            }}
          >
            <option value="">Semua status</option>
            <option value="menipis">Menipis</option>
            <option value="kritis">Kritis (terpesan penuh)</option>
            <option value="habis">Habis</option>
          </select>
        </div>
      </div>

      <div className="mt-4">
        {memuat ? (
          <MemuatTabel label="Memuat stok menipis" />
        ) : galat ? (
          <GalatUlang pesan={galat} onUlang={() => setUlang((n) => n + 1)} />
        ) : data ? (
          <DataTable
            kolom={kolom}
            data={data.results}
            total={data.count}
            halaman={halaman}
            perHalaman={PER_HALAMAN}
            onHalaman={setHalaman}
            kosong="Tidak ada varian di bawah batas minimum stok."
          />
        ) : (
          <EmptyState pesan="Tidak ada varian di bawah batas minimum stok." />
        )}
      </div>

      <p className="mt-3 text-[11px] text-dash-text-muted">
        Menipis = tersedia 1 sampai batas minimum. Kritis = stok fisik masih ada tetapi
        seluruhnya terpesan. Habis = stok fisik 0. Urutan dari stok tersedia terendah.
      </p>
    </section>
  );
}
