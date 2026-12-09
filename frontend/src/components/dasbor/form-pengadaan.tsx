"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { toast } from "sonner";

import { api, galatPerField, pesanAksi } from "@/lib/api";
import { rupiah } from "@/lib/format";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import type {
  BuatPengadaan,
  HalamanPemasok,
  HalamanStok,
  PengadaanDetail,
  Stok,
} from "@/types/skema";

import { ErrorState } from "./keadaan";

const LABEL = "mb-1.5 block text-[11px] text-dash-text-muted";

type Baris = { varian: number; label: string; qty: number; unit_cost: number };

export function FormPengadaan() {
  const router = useRouter();
  const [pemasok, setPemasok] = useState<HalamanPemasok["results"]>([]);
  const [supplier, setSupplier] = useState("");
  const [tanggal, setTanggal] = useState("");
  const [catatan, setCatatan] = useState("");
  const [baris, setBaris] = useState<Baris[]>([]);
  const [cari, setCari] = useState("");
  const [hasilCari, setHasilCari] = useState<Stok[]>([]);
  const [galatField, setGalatField] = useState<Record<string, string>>({});
  const [galatUmum, setGalatUmum] = useState("");
  const [proses, setProses] = useState(false);

  useEffect(() => {
    api<HalamanPemasok>("/pengadaan/pemasok/?aktif=true&per_halaman=200")
      .then((hasil) => setPemasok(hasil.results))
      .catch(() => setGalatUmum("Gagal memuat daftar pemasok."));
  }, []);

  useEffect(() => {
    const timer = setTimeout(() => {
      if (!cari.trim()) {
        setHasilCari([]);
        return;
      }
      api<HalamanStok>(`/stok/?q=${encodeURIComponent(cari.trim())}&per_halaman=8`)
        .then((hasil) => setHasilCari(hasil.results))
        .catch(() => setHasilCari([]));
    }, 300);
    return () => clearTimeout(timer);
  }, [cari]);

  function tambah(item: Stok) {
    if (baris.some((b) => b.varian === item.varian)) {
      toast.info("Varian ini sudah ada di daftar.");
      return;
    }
    setBaris((lama) => [
      ...lama,
      {
        varian: item.varian,
        label: `${item.produk} · ${item.sku} · ${item.ukuran}/${item.warna}`,
        qty: 1,
        unit_cost: 0,
      },
    ]);
    setCari("");
    setHasilCari([]);
  }

  function ubahBaris(varian: number, kunci: "qty" | "unit_cost", nilai: string) {
    const angka = Math.max(0, Math.trunc(Number(nilai) || 0));
    setBaris((lama) =>
      lama.map((b) => (b.varian === varian ? { ...b, [kunci]: angka } : b)),
    );
  }

  function hapus(varian: number) {
    setBaris((lama) => lama.filter((b) => b.varian !== varian));
  }

  const total = baris.reduce((n, b) => n + b.qty * b.unit_cost, 0);

  async function simpan(e: React.FormEvent) {
    e.preventDefault();
    setGalatField({});
    setGalatUmum("");

    if (!supplier) {
      setGalatUmum("Pilih pemasok terlebih dahulu.");
      return;
    }
    if (baris.length === 0) {
      setGalatUmum("Tambahkan minimal satu varian.");
      return;
    }
    if (baris.some((b) => b.qty <= 0 || b.unit_cost <= 0)) {
      setGalatUmum("Jumlah dan harga beli setiap item harus lebih dari 0.");
      return;
    }

    setProses(true);
    const body: BuatPengadaan = {
      supplier: Number(supplier),
      items: baris.map((b) => ({
        varian: b.varian,
        qty: b.qty,
        unit_cost: b.unit_cost,
      })),
    };
    if (tanggal) body.tanggal = tanggal;
    if (catatan.trim()) body.catatan = catatan.trim();

    try {
      const hasil = await api<PengadaanDetail>("/pengadaan/pesanan/", {
        method: "POST",
        body,
      });
      toast.success("Pengadaan dibuat sebagai draf.");
      router.push(`/dashboard/pengadaan/${hasil.id}`);
    } catch (err) {
      const perField = galatPerField(err);
      setGalatField(perField);
      if (Object.keys(perField).length === 0) {
        setGalatUmum(pesanAksi(err) || "Gagal membuat pengadaan.");
      }
    } finally {
      setProses(false);
    }
  }

  return (
    <form onSubmit={simpan} className="space-y-5">
      <section className="panel-dasbor space-y-3">
        <h2 className="font-sans text-[13px] font-semibold">Informasi pengadaan</h2>
        <div className="grid gap-3 sm:grid-cols-2">
          <div>
            <Label htmlFor="pengadaan-supplier" className={LABEL}>
              Pemasok
            </Label>
            <select
              id="pengadaan-supplier"
              className="input-dasbor"
              value={supplier}
              onChange={(e) => setSupplier(e.target.value)}
              required
            >
              <option value="">Pilih pemasok</option>
              {pemasok.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.nama}
                </option>
              ))}
            </select>
          </div>
          <div>
            <Label htmlFor="pengadaan-tanggal" className={LABEL}>
              Tanggal pengadaan
            </Label>
            <Input
              id="pengadaan-tanggal"
              type="date"
              value={tanggal}
              onChange={(e) => setTanggal(e.target.value)}
            />
            <p className="mt-1 text-[10.5px] text-dash-text-muted">
              Kosongkan untuk memakai tanggal hari ini (WIB).
            </p>
          </div>
        </div>
        <div>
          <Label htmlFor="pengadaan-catatan" className={LABEL}>
            Catatan
          </Label>
          <Textarea
            id="pengadaan-catatan"
            value={catatan}
            onChange={(e) => setCatatan(e.target.value)}
            rows={2}
            placeholder="Opsional"
          />
        </div>
      </section>

      <section className="panel-dasbor space-y-3" aria-labelledby="judul-item-pengadaan">
        <h2 id="judul-item-pengadaan" className="font-sans text-[13px] font-semibold">
          Item pengadaan
        </h2>
        <div>
          <Label htmlFor="pengadaan-cari-varian" className={LABEL}>
            Cari varian
          </Label>
          <Input
            id="pengadaan-cari-varian"
            type="search"
            value={cari}
            onChange={(e) => setCari(e.target.value)}
            placeholder="Ketik nama produk atau SKU..."
          />
          {hasilCari.length > 0 && (
            <ul className="mt-2 max-h-56 divide-y divide-dash-border overflow-y-auto rounded-md border border-dash-border">
              {hasilCari.map((item) => (
                <li key={item.varian}>
                  <button
                    type="button"
                    className="flex w-full items-center justify-between gap-2 px-3 py-2 text-left text-[12px] hover:bg-dash-bg-alt"
                    onClick={() => tambah(item)}
                  >
                    <span>
                      {item.produk} · {item.sku} · {item.ukuran}/{item.warna}
                    </span>
                    <span className="text-[10.5px] text-dash-text-muted">
                      Stok {item.stok_tersedia}
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>

        {baris.length === 0 ? (
          <p className="py-4 text-[12px] text-dash-text-muted">
            Belum ada item. Cari varian di atas untuk menambahkan.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[620px] text-[12px]">
              <thead>
                <tr className="border-b border-dash-border text-left text-[11px] text-dash-text-muted">
                  <th className="py-2 pr-2">Varian</th>
                  <th className="w-24 py-2 pr-2">Jumlah</th>
                  <th className="w-36 py-2 pr-2">Harga beli</th>
                  <th className="w-32 py-2 pr-2">Subtotal</th>
                  <th className="w-16 py-2" />
                </tr>
              </thead>
              <tbody>
                {baris.map((b) => (
                  <tr key={b.varian} className="border-b border-dash-border">
                    <td className="py-2 pr-2">{b.label}</td>
                    <td className="py-2 pr-2">
                      <Input
                        type="number"
                        min={1}
                        max={1_000_000}
                        value={b.qty}
                        onChange={(e) => ubahBaris(b.varian, "qty", e.target.value)}
                        aria-label={`Jumlah ${b.label}`}
                      />
                    </td>
                    <td className="py-2 pr-2">
                      <Input
                        type="number"
                        min={1}
                        max={1_000_000_000_000}
                        value={b.unit_cost}
                        onChange={(e) =>
                          ubahBaris(b.varian, "unit_cost", e.target.value)
                        }
                        aria-label={`Harga beli ${b.label}`}
                      />
                    </td>
                    <td className="whitespace-nowrap py-2 pr-2">
                      {rupiah(b.qty * b.unit_cost)}
                    </td>
                    <td className="py-2 text-right">
                      <Button
                        type="button"
                        variant="outline"
                        size="sm"
                        className="h-8 px-2 text-[11px]"
                        onClick={() => hapus(b.varian)}
                      >
                        Hapus
                      </Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        <div className="flex justify-end border-t border-dash-border pt-3 text-[13px]">
          <span className="mr-3 text-dash-text-muted">Total pengadaan</span>
          <span className="font-semibold">{rupiah(total)}</span>
        </div>
      </section>

      {galatUmum && <ErrorState pesan={galatUmum} />}
      {Object.entries(galatField).map(([k, v]) => (
        <p key={k} role="alert" className="galat-dasbor">
          {k}: {v}
        </p>
      ))}

      <div className="flex justify-end gap-2">
        <Button type="button" variant="outline" onClick={() => router.back()} disabled={proses}>
          Batal
        </Button>
        <Button type="submit" disabled={proses}>
          {proses ? "Menyimpan..." : "Simpan pengadaan"}
        </Button>
      </div>
    </form>
  );
}
