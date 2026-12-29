"use client";

import { useCallback, useEffect, useState } from "react";

import { api, pesanAksi } from "@/lib/api";
import { tanggalJakarta } from "@/lib/format";
import type { HalamanUlasan, ProdukAdmin, UlasanAdmin } from "@/types/skema";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";

import { DialogKonfirmasi } from "./dialog-konfirmasi";
import { EmptyState, ErrorState, Memuat } from "./keadaan";
import { ModalDasbor } from "./modal-dasbor";

const LABEL_KOLOM = "mb-1.5 block text-[11px] text-dash-text-muted";
// Sama dengan UlasanPagination.page_size di backend.
const PER_HALAMAN = 25;

export function UlasanDasbor() {
  const [data, setData] = useState<HalamanUlasan | null>(null);
  const [produk, setProduk] = useState<ProdukAdmin[]>([]);
  const [galat, setGalat] = useState("");
  const [memuat, setMemuat] = useState(true);
  const [cari, setCari] = useState("");
  const [q, setQ] = useState("");
  const [halaman, setHalaman] = useState(1);
  const [filter, setFilter] = useState({ produk: "", rating: "", tampil: "" });
  const [detail, setDetail] = useState<UlasanAdmin | null>(null);
  const [dialog, setDialog] = useState<UlasanAdmin | null>(null);
  const [proses, setProses] = useState(false);
  const [galatDialog, setGalatDialog] = useState("");
  const [pesan, setPesan] = useState("");

  // Ketik cepat tidak membanjiri API; pencarian tetap di server.
  useEffect(() => {
    const timer = setTimeout(() => {
      setQ(cari.trim());
      setHalaman(1);
    }, 300);
    return () => clearTimeout(timer);
  }, [cari]);

  useEffect(() => {
    api<ProdukAdmin[]>("/katalog/kelola/produk/")
      .then(setProduk)
      // Opsi filter opsional; kegagalan produk tidak boleh menutupi daftar ulasan.
      .catch(() => setProduk([]));
  }, []);

  const muat = useCallback(async () => {
    setMemuat(true);
    setGalat("");
    const params = new URLSearchParams({ page: String(halaman) });
    if (q) params.set("q", q);
    if (filter.produk) params.set("produk", filter.produk);
    if (filter.rating) params.set("rating", filter.rating);
    if (filter.tampil) params.set("tampil", filter.tampil);
    try {
      setData(await api<HalamanUlasan>(`/katalog/kelola/ulasan/?${params}`));
    } catch (err) {
      setGalat(pesanAksi(err) || "Gagal memuat ulasan.");
    } finally {
      setMemuat(false);
    }
  }, [halaman, q, filter]);

  useEffect(() => {
    void muat();
  }, [muat]);

  function ubahFilter(nama: keyof typeof filter, nilai: string) {
    setFilter((f) => ({ ...f, [nama]: nilai }));
    setHalaman(1);
  }

  async function ubahTampil() {
    if (!dialog) return;
    setProses(true);
    setGalatDialog("");
    try {
      await api(`/katalog/kelola/ulasan/${dialog.id}/`, {
        method: "PATCH",
        body: { tampil: !dialog.tampil },
      });
      setPesan(`Ulasan #${dialog.id} ${dialog.tampil ? "disembunyikan" : "ditampilkan"}.`);
      setDialog(null);
      await muat();
    } catch (err) {
      setGalatDialog(pesanAksi(err));
    } finally {
      setProses(false);
    }
  }

  const adaFilter = Boolean(q || filter.produk || filter.rating || filter.tampil);
  const totalHalaman = data ? Math.max(1, Math.ceil(data.count / PER_HALAMAN)) : 1;

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-2xl">Ulasan</h1>
        <p className="mt-1 text-[12px] text-dash-text-muted">
          Sembunyikan ulasan yang tidak pantas. Ulasan tidak dihapus permanen.
        </p>
      </header>

      <section className="panel-dasbor" aria-label="Filter ulasan">
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <div>
            <Label htmlFor="filter-ulasan-q" className={LABEL_KOLOM}>Cari</Label>
            <Input
              id="filter-ulasan-q"
              type="search"
              value={cari}
              onChange={(e) => setCari(e.target.value)}
              placeholder="Nama, email, teks, atau produk..."
            />
          </div>
          <div>
            <Label htmlFor="filter-ulasan-produk" className={LABEL_KOLOM}>Produk</Label>
            <select
              id="filter-ulasan-produk"
              className="input-dasbor"
              value={filter.produk}
              onChange={(e) => ubahFilter("produk", e.target.value)}
            >
              <option value="">Semua produk</option>
              {produk.map((p) => (
                <option key={p.id} value={p.slug}>{p.nama}</option>
              ))}
            </select>
          </div>
          <div>
            <Label htmlFor="filter-ulasan-rating" className={LABEL_KOLOM}>Rating</Label>
            <select
              id="filter-ulasan-rating"
              className="input-dasbor"
              value={filter.rating}
              onChange={(e) => ubahFilter("rating", e.target.value)}
            >
              <option value="">Semua rating</option>
              {[5, 4, 3, 2, 1].map((n) => (
                <option key={n} value={String(n)}>{n} bintang</option>
              ))}
            </select>
          </div>
          <div>
            <Label htmlFor="filter-ulasan-tampil" className={LABEL_KOLOM}>Status tampil</Label>
            <select
              id="filter-ulasan-tampil"
              className="input-dasbor"
              value={filter.tampil}
              onChange={(e) => ubahFilter("tampil", e.target.value)}
            >
              <option value="">Semua status</option>
              <option value="true">Tampil</option>
              <option value="false">Disembunyikan</option>
            </select>
          </div>
        </div>
      </section>

      <section className="panel-dasbor" aria-labelledby="judul-ulasan">
        <h2 id="judul-ulasan" className="font-sans text-[13px] font-semibold">Daftar ulasan</h2>
        {pesan && <p role="status" className="mt-2 text-[11px] text-dash-text-muted">{pesan}</p>}
        {data === null ? (
          galat ? <ErrorState pesan={galat} /> : <Memuat />
        ) : data.results.length === 0 ? (
          <>
            {galat && <ErrorState pesan={galat} />}
            <EmptyState
              pesan={
                adaFilter
                  ? "Tidak ada ulasan yang cocok dengan filter."
                  : "Belum ada ulasan."
              }
            />
          </>
        ) : (
          <>
            {galat && <ErrorState pesan={galat} />}
            <div className="mt-3 overflow-x-auto" aria-busy={memuat}>
              <Table>
                <TableHeader>
                  <TableRow className="hover:bg-transparent">
                    <TableHead>Produk</TableHead>
                    <TableHead>Pelanggan</TableHead>
                    <TableHead>Rating</TableHead>
                    <TableHead>Isi ulasan</TableHead>
                    <TableHead>Status</TableHead>
                    <TableHead>Tanggal</TableHead>
                    <TableHead className="text-right">Aksi</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {data.results.map((u) => (
                    <TableRow key={u.id}>
                      <TableCell>{u.nama_produk}</TableCell>
                      <TableCell>{u.nama_pengguna}</TableCell>
                      <TableCell>{u.rating} ★</TableCell>
                      <TableCell className="max-w-[280px]">
                        <span className="line-clamp-2 whitespace-pre-wrap">{u.teks || "—"}</span>
                      </TableCell>
                      <TableCell>
                        <span className={`lencana ${u.tampil ? "lencana-utama" : "lencana-redup"}`}>
                          {u.tampil ? "Tampil" : "Disembunyikan"}
                        </span>
                      </TableCell>
                      <TableCell className="whitespace-nowrap">{tanggalJakarta(u.dibuat)}</TableCell>
                      <TableCell>
                        <div className="flex justify-end gap-2">
                          <Button
                            type="button"
                            variant="outline"
                            size="sm"
                            className="h-8 px-2.5 text-[11.5px]"
                            onClick={() => setDetail(u)}
                          >
                            Detail
                          </Button>
                          <Button
                            type="button"
                            variant="outline"
                            size="sm"
                            className="h-8 px-2.5 text-[11.5px]"
                            onClick={() => {
                              setGalatDialog("");
                              setDialog(u);
                            }}
                          >
                            {u.tampil ? "Sembunyikan" : "Tampilkan"}
                          </Button>
                        </div>
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </div>
            <div className="mt-3 flex items-center justify-between text-[11.5px] text-dash-text-muted">
              <span>
                {data.count} ulasan · halaman {halaman} dari {totalHalaman}
              </span>
              <div className="flex gap-2">
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  className="h-8 px-3 text-[11.5px]"
                  onClick={() => setHalaman((h) => Math.max(1, h - 1))}
                  disabled={!data.previous || memuat}
                >
                  Sebelumnya
                </Button>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  className="h-8 px-3 text-[11.5px]"
                  onClick={() => setHalaman((h) => h + 1)}
                  disabled={!data.next || memuat}
                >
                  Berikutnya
                </Button>
              </div>
            </div>
          </>
        )}
      </section>

      {detail && (
        <ModalDasbor terbuka judul="Detail ulasan" onTutup={() => setDetail(null)}>
          <dl className="space-y-2 text-[12px]">
            {(
              [
                ["Pelanggan", detail.nama_pengguna],
                ["Email", detail.pengguna],
                ["Produk", detail.nama_produk],
                ["Rating", `${detail.rating} ★`],
                ["Status", detail.tampil ? "Tampil" : "Disembunyikan"],
                ["Tanggal dibuat", tanggalJakarta(detail.dibuat)],
                ["Terakhir diperbarui", tanggalJakarta(detail.diperbarui)],
              ] as [string, string][]
            ).map(([label, nilai]) => (
              <div key={label} className="flex gap-3">
                <dt className="w-40 shrink-0 text-dash-text-muted">{label}</dt>
                <dd className="min-w-0 break-words">{nilai}</dd>
              </div>
            ))}
            <div>
              <dt className="text-dash-text-muted">Isi ulasan</dt>
              <dd className="mt-1 whitespace-pre-wrap break-words">{detail.teks || "—"}</dd>
            </div>
          </dl>
          <div className="mt-4 flex justify-end border-t border-dash-border pt-3">
            <Button type="button" variant="outline" onClick={() => setDetail(null)}>
              Tutup
            </Button>
          </div>
        </ModalDasbor>
      )}

      <DialogKonfirmasi
        terbuka={dialog !== null}
        judul="Ubah tampilan ulasan"
        labelKonfirmasi={dialog?.tampil ? "Sembunyikan" : "Tampilkan"}
        proses={proses}
        onBatal={() => setDialog(null)}
        onKonfirmasi={ubahTampil}
      >
        <p>
          Ulasan dari <b>{dialog?.nama_pengguna}</b> untuk produk <b>{dialog?.nama_produk}</b>{" "}
          akan {dialog?.tampil ? "disembunyikan dari katalog" : "ditampilkan lagi di katalog"}.
        </p>
        {galatDialog && <ErrorState pesan={galatDialog} />}
      </DialogKonfirmasi>
    </div>
  );
}
