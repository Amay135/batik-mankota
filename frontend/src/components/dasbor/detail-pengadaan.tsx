"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { toast } from "sonner";

import { api, pesanAksi } from "@/lib/api";
import { rupiah, tanggalJakarta } from "@/lib/format";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Skeleton } from "@/components/ui/skeleton";
import { Textarea } from "@/components/ui/textarea";
import type { PengadaanDetail } from "@/types/skema";

import { DialogKonfirmasi } from "./dialog-konfirmasi";
import { ErrorState } from "./keadaan";
import { ModalDasbor } from "./modal-dasbor";

const LABEL = "mb-1.5 block text-[11px] text-dash-text-muted";

const TEKS_AKSI = {
  ajukan: {
    judul: "Ajukan pengadaan",
    label: "Ajukan",
    isi: "Setelah diajukan, item tidak dapat diubah lagi.",
  },
  batal: {
    judul: "Batalkan pengadaan",
    label: "Batalkan",
    isi: "Pengadaan yang dibatalkan tidak bisa diajukan atau diterima lagi.",
  },
  tutup: {
    judul: "Tutup sisa pengadaan",
    label: "Tutup sisa",
    isi: "Sisa barang yang belum diterima dibatalkan. Histori penerimaan dan stok tidak berubah.",
  },
} as const;

export function DetailPengadaan({ id }: { id: string }) {
  const [data, setData] = useState<PengadaanDetail | null>(null);
  const [memuat, setMemuat] = useState(true);
  const [galat, setGalat] = useState("");
  const [aksi, setAksi] = useState<"ajukan" | "batal" | "tutup" | null>(null);
  const [proses, setProses] = useState(false);
  const [terima, setTerima] = useState(false);
  const [qty, setQty] = useState<Record<number, number>>({});
  const [tanggalTerima, setTanggalTerima] = useState("");
  const [catatanTerima, setCatatanTerima] = useState("");

  const muat = useCallback(async () => {
    setMemuat(true);
    setGalat("");
    try {
      setData(await api<PengadaanDetail>(`/pengadaan/pesanan/${id}/`));
    } catch (err) {
      setGalat(pesanAksi(err) || "Gagal memuat detail pengadaan.");
    } finally {
      setMemuat(false);
    }
  }, [id]);

  useEffect(() => {
    void muat();
  }, [muat]);

  async function jalankanAksi() {
    if (!aksi) return;
    setProses(true);
    try {
      await api(`/pengadaan/pesanan/${id}/${aksi}/`, { method: "POST" });
      const pesan =
        aksi === "ajukan"
          ? "Pengadaan diajukan."
          : aksi === "tutup"
            ? "Sisa pengadaan ditutup."
            : "Pengadaan dibatalkan.";
      toast.success(pesan);
      setAksi(null);
      await muat();
    } catch (err) {
      toast.error(pesanAksi(err) || "Aksi gagal.");
    } finally {
      setProses(false);
    }
  }

  function bukaTerima() {
    if (!data) return;
    setQty(
      Object.fromEntries(
        data.items.filter((item) => item.sisa > 0).map((item) => [item.id, item.sisa]),
      ),
    );
    setTanggalTerima("");
    setCatatanTerima("");
    setTerima(true);
  }

  async function simpanTerima(e: React.FormEvent) {
    e.preventDefault();
    setProses(true);
    const items = Object.entries(qty)
      .map(([item, jumlah]) => ({ item: Number(item), qty: Number(jumlah) || 0 }))
      .filter((item) => item.qty > 0);
    if (items.length === 0) {
      toast.error("Isi jumlah diterima minimal satu item.");
      setProses(false);
      return;
    }
    const body: { tanggal?: string; catatan?: string; items: typeof items } = { items };
    if (tanggalTerima) body.tanggal = tanggalTerima;
    if (catatanTerima.trim()) body.catatan = catatanTerima.trim();
    try {
      await api(`/pengadaan/pesanan/${id}/terima/`, { method: "POST", body });
      toast.success("Penerimaan barang dicatat.");
      setTerima(false);
      await muat();
    } catch (err) {
      toast.error(pesanAksi(err) || "Gagal mencatat penerimaan.");
    } finally {
      setProses(false);
    }
  }

  if (galat) return <ErrorState pesan={galat} />;
  if (memuat || !data) return <Skeleton className="h-64 w-full" />;

  const bisaTerima = data.status === "diajukan" || data.status === "diterima_sebagian";
  const bisaTutup = data.status === "diterima_sebagian";
  const teksAksi = aksi ? TEKS_AKSI[aksi] : null;

  return (
    <div className="space-y-5">
      <header className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <Link href="/dashboard/pengadaan" className="text-[11.5px] text-dash-text-muted hover:underline">
            ← Kembali ke pengadaan
          </Link>
          <h1 className="mt-1 text-2xl">{data.nomor}</h1>
          <p className="mt-1 text-[12px] text-dash-text-muted">
            {data.supplier_nama} · {tanggalJakarta(data.tanggal)} ·{" "}
            <span className="font-medium text-dash-text">{data.status_label}</span>
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          {data.status === "draft" && (
            <Button type="button" onClick={() => setAksi("ajukan")}>
              Ajukan
            </Button>
          )}
          {bisaTerima && (
            <Button type="button" onClick={bukaTerima}>
              Terima barang
            </Button>
          )}
          {bisaTutup && (
            <Button type="button" variant="outline" onClick={() => setAksi("tutup")}>
              Tutup sisa
            </Button>
          )}
          {(data.status === "draft" || data.status === "diajukan") && (
            <Button type="button" variant="outline" onClick={() => setAksi("batal")}>
              Batalkan
            </Button>
          )}
        </div>
      </header>

      <section className="panel-dasbor grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <div>
          <p className="text-[11px] uppercase tracking-wide text-dash-text-muted">
            Nilai PO
          </p>
          <p className="mt-1 font-serif text-[20px]">{rupiah(data.nilai_po)}</p>
        </div>
        <div>
          <p className="text-[11px] uppercase tracking-wide text-dash-text-muted">
            Nilai diterima
          </p>
          <p className="mt-1 font-serif text-[20px]">{rupiah(data.nilai_diterima)}</p>
        </div>
        <div>
          <p className="text-[11px] uppercase tracking-wide text-dash-text-muted">
            Belum diterima
          </p>
          <p className="mt-1 font-serif text-[20px]">
            {rupiah(data.nilai_belum_diterima)}
          </p>
        </div>
        <div>
          <p className="text-[11px] uppercase tracking-wide text-dash-text-muted">
            Sisa dibatalkan
          </p>
          <p className="mt-1 font-serif text-[20px]">{rupiah(data.nilai_dibatalkan)}</p>
        </div>
        <div>
          <p className="text-[11px] uppercase tracking-wide text-dash-text-muted">
            Jumlah dipesan
          </p>
          <p className="mt-1 text-[13px]">{data.jumlah_item} unit</p>
        </div>
        <div>
          <p className="text-[11px] uppercase tracking-wide text-dash-text-muted">
            Jumlah diterima
          </p>
          <p className="mt-1 text-[13px]">{data.jumlah_diterima} unit</p>
        </div>
        <div>
          <p className="text-[11px] uppercase tracking-wide text-dash-text-muted">
            Dibuat oleh
          </p>
          <p className="mt-1 break-words text-[13px]">{data.dibuat_oleh}</p>
        </div>
        <div className="sm:col-span-2 lg:col-span-4">
          <p className="text-[11px] uppercase tracking-wide text-dash-text-muted">Catatan</p>
          <p className="mt-1 whitespace-pre-line text-[12.5px]">{data.catatan || "—"}</p>
        </div>
      </section>

      <section className="panel-dasbor" aria-labelledby="judul-item-detail">
        <h2 id="judul-item-detail" className="font-sans text-[13px] font-semibold">
          Item pengadaan
        </h2>
        <div className="mt-3 overflow-x-auto">
          <table className="w-full min-w-[620px] text-[12px]">
            <thead>
              <tr className="border-b border-dash-border text-left text-[11px] text-dash-text-muted">
                <th className="py-2 pr-2">Varian</th>
                <th className="py-2 pr-2">Dipesan</th>
                <th className="py-2 pr-2">Diterima</th>
                <th className="py-2 pr-2">Sisa</th>
                <th className="py-2 pr-2">Harga beli</th>
                <th className="py-2">Subtotal</th>
              </tr>
            </thead>
            <tbody>
              {data.items.map((item) => (
                <tr key={item.id} className="border-b border-dash-border">
                  <td className="py-2 pr-2">
                    {item.produk} · {item.sku}
                    <span className="block text-[10.5px] text-dash-text-muted">
                      {item.ukuran}/{item.warna}
                    </span>
                  </td>
                  <td className="py-2 pr-2">{item.qty}</td>
                  <td className="py-2 pr-2">{item.qty_diterima}</td>
                  <td className="py-2 pr-2">{item.sisa}</td>
                  <td className="whitespace-nowrap py-2 pr-2">{rupiah(item.unit_cost)}</td>
                  <td className="whitespace-nowrap py-2">{rupiah(item.subtotal)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="panel-dasbor" aria-labelledby="judul-terima">
        <h2 id="judul-terima" className="font-sans text-[13px] font-semibold">
          Riwayat penerimaan
        </h2>
        {data.penerimaan.length === 0 ? (
          <p className="mt-2 text-[12px] text-dash-text-muted">
            Belum ada penerimaan. Stok belum bertambah.
          </p>
        ) : (
          <ul className="mt-3 space-y-3">
            {data.penerimaan.map((p) => (
              <li key={p.id} className="rounded-md border border-dash-border p-3">
                <div className="flex flex-wrap justify-between gap-2 text-[12px]">
                  <span className="font-medium">{p.nomor}</span>
                  <span className="text-dash-text-muted">
                    {tanggalJakarta(p.tanggal)} · {p.dibuat_oleh}
                  </span>
                </div>
                <p className="mt-1 text-[11.5px] text-dash-text-muted">
                  {p.items
                    .map((item) => {
                      const induk = data.items.find((i) => i.id === item.item);
                      return `${induk?.sku ?? item.sku} × ${item.qty}`;
                    })
                    .join(", ")}
                </p>
                {p.catatan && <p className="mt-1 text-[11.5px]">{p.catatan}</p>}
              </li>
            ))}
          </ul>
        )}
      </section>

      <DialogKonfirmasi
        terbuka={aksi !== null}
        judul={teksAksi?.judul ?? "Ubah pengadaan"}
        labelKonfirmasi={teksAksi?.label ?? "Simpan"}
        proses={proses}
        onBatal={() => setAksi(null)}
        onKonfirmasi={jalankanAksi}
      >
        <p>{teksAksi?.isi}</p>
      </DialogKonfirmasi>

      {terima && (
        <ModalDasbor terbuka judul="Terima barang" onTutup={() => setTerima(false)}>
          <form onSubmit={simpanTerima} className="space-y-4">
            <div className="grid gap-3 sm:grid-cols-2">
              <div>
                <Label htmlFor="terima-tanggal" className={LABEL}>
                  Tanggal terima
                </Label>
                <Input
                  id="terima-tanggal"
                  type="date"
                  value={tanggalTerima}
                  onChange={(e) => setTanggalTerima(e.target.value)}
                />
              </div>
              <div>
                <Label htmlFor="terima-catatan" className={LABEL}>
                  Catatan
                </Label>
                <Textarea
                  id="terima-catatan"
                  value={catatanTerima}
                  onChange={(e) => setCatatanTerima(e.target.value)}
                  rows={1}
                />
              </div>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full min-w-[420px] text-[12px]">
                <thead>
                  <tr className="border-b border-dash-border text-left text-[11px] text-dash-text-muted">
                    <th className="py-2 pr-2">Varian</th>
                    <th className="py-2 pr-2">Sisa</th>
                    <th className="w-28 py-2">Jumlah diterima</th>
                  </tr>
                </thead>
                <tbody>
                  {data.items
                    .filter((item) => item.sisa > 0)
                    .map((item) => (
                      <tr key={item.id} className="border-b border-dash-border">
                        <td className="py-2 pr-2">
                          {item.produk} · {item.sku}
                        </td>
                        <td className="py-2 pr-2">{item.sisa}</td>
                        <td className="py-2">
                          <Input
                            type="number"
                            min={0}
                            max={item.sisa}
                            value={qty[item.id] ?? 0}
                            onChange={(e) =>
                              setQty((lama) => ({
                                ...lama,
                                [item.id]: Math.min(
                                  item.sisa,
                                  Math.max(0, Math.trunc(Number(e.target.value) || 0)),
                                ),
                              }))
                            }
                            aria-label={`Jumlah diterima ${item.sku}`}
                          />
                        </td>
                      </tr>
                    ))}
                </tbody>
              </table>
            </div>
            <p className="text-[11px] text-dash-text-muted">
              Jumlah tidak boleh melebihi sisa pesanan. Stok hanya bertambah setelah
              penerimaan disimpan.
            </p>

            <div className="flex justify-end gap-2 border-t border-dash-border pt-3">
              <Button type="button" variant="outline" onClick={() => setTerima(false)} disabled={proses}>
                Batal
              </Button>
              <Button type="submit" disabled={proses}>
                {proses ? "Menyimpan..." : "Simpan penerimaan"}
              </Button>
            </div>
          </form>
        </ModalDasbor>
      )}
    </div>
  );
}
