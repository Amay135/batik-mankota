"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { toast } from "sonner";

import { api, pesanAksi } from "@/lib/api";
import { rupiah, tanggalJakarta, waktuJakarta } from "@/lib/format";
import { kelasStatusPesanan } from "@/lib/pesanan-admin";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { Textarea } from "@/components/ui/textarea";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import type { DetailPesananAdmin } from "@/types/skema";

import { DialogKonfirmasi } from "./dialog-konfirmasi";
import { ErrorState } from "./keadaan";

type Aksi = "proses" | "kirim" | "refund";

const TEKS_AKSI: Record<
  Aksi,
  { judul: string; label: string; isi: string; sukses: string; gagal: string }
> = {
  proses: {
    judul: "Proses pesanan",
    label: "Proses pesanan",
    isi: "Pesanan akan ditandai sedang diproses. Status pembayaran tidak diubah.",
    sukses: "Pesanan diproses.",
    gagal: "Gagal memproses pesanan.",
  },
  kirim: {
    judul: "Buat pengiriman Biteship",
    label: "Buat pengiriman",
    isi: "Order kurir dibuat di Biteship, nomor resi disimpan, lalu status pesanan menjadi dalam pengiriman.",
    sukses: "Pengiriman dibuat.",
    gagal: "Gagal membuat pengiriman.",
  },
  refund: {
    judul: "Tandai refund manual selesai",
    label: "Tandai selesai",
    isi: "Pastikan dana sudah dikembalikan ke pembeli di luar sistem (mis. melalui dashboard Midtrans). Penandaan ini hanya catatan internal; status pesanan tetap dibatalkan dan tidak mengembalikan dana otomatis.",
    sukses: "Refund manual ditandai selesai.",
    gagal: "Gagal menandai refund manual.",
  },
};

function Rincian({ label, nilai }: { label: string; nilai: string }) {
  return (
    <div>
      <dt className="text-[11px] uppercase tracking-wide text-dash-text-muted">{label}</dt>
      <dd className="mt-0.5 whitespace-pre-line text-[12.5px]">{nilai || "—"}</dd>
    </div>
  );
}

function Panel({
  judul,
  children,
}: {
  judul: string;
  children: React.ReactNode;
}) {
  return (
    <section className="panel-dasbor">
      <h2 className="mb-3 font-sans text-[13px] font-semibold">{judul}</h2>
      {children}
    </section>
  );
}

export function DetailPesanan({ nomor }: { nomor: string }) {
  const [data, setData] = useState<DetailPesananAdmin | null>(null);
  const [memuat, setMemuat] = useState(true);
  const [galat, setGalat] = useState("");
  const [aksi, setAksi] = useState<Aksi | null>(null);
  const [proses, setProses] = useState(false);
  const [catatanRefund, setCatatanRefund] = useState("");

  const muat = useCallback(async () => {
    setMemuat(true);
    setGalat("");
    try {
      setData(await api<DetailPesananAdmin>(`/admin/pesanan/${nomor}/`));
    } catch (err) {
      setGalat(pesanAksi(err) || "Gagal memuat detail pesanan.");
    } finally {
      setMemuat(false);
    }
  }, [nomor]);

  useEffect(() => {
    void muat();
  }, [muat]);

  async function jalankanAksi() {
    if (!aksi || proses) return;
    const teks = TEKS_AKSI[aksi];
    setProses(true);
    try {
      if (aksi === "proses") {
        await api(`/admin/pesanan/${nomor}/proses/`, { method: "POST" });
      } else if (aksi === "refund") {
        await api(`/admin/pesanan/${nomor}/refund/`, {
          method: "POST",
          body: { catatan: catatanRefund.trim() },
        });
      } else {
        await api(`/pesanan/${nomor}/pengiriman/`, { method: "POST" });
      }
      toast.success(teks.sukses);
      setAksi(null);
      await muat();
    } catch (err) {
      toast.error(pesanAksi(err) || teks.gagal);
    } finally {
      setProses(false);
    }
  }

  if (galat) {
    return (
      <div className="space-y-4">
        <Link href="/dashboard/pesanan" className="text-[11.5px] text-dash-text-muted hover:underline">
          ← Kembali ke pesanan
        </Link>
        <ErrorState pesan={galat} />
      </div>
    );
  }
  if (memuat || !data) return <Skeleton className="h-64 w-full" />;

  const teksAksi = aksi ? TEKS_AKSI[aksi] : null;
  const alamatLengkap = [
    data.alamat,
    data.kecamatan,
    data.kota,
    data.provinsi,
    data.kode_pos,
  ]
    .filter(Boolean)
    .join(", ");
  const adaPengiriman = Boolean(data.biteship_order_id || data.resi);

  return (
    <div className="space-y-5">
      <header className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <Link
            href="/dashboard/pesanan"
            className="text-[11.5px] text-dash-text-muted hover:underline"
          >
            ← Kembali ke pesanan
          </Link>
          <h1 className="mt-1 text-2xl">{data.nomor}</h1>
          <p className="mt-1 flex flex-wrap items-center gap-2 text-[12px] text-dash-text-muted">
            <span>{waktuJakarta(data.dibuat)}</span>
            <span
              className={`inline-flex rounded-full border px-2 py-0.5 text-[10.5px] ${
                kelasStatusPesanan(data.status ?? "")
              }`}
            >
              {data.status_label}
            </span>
            {data.perlu_refund && !data.refund_selesai_pada && (
              <span className="inline-flex rounded-full border border-marun px-2 py-0.5 text-[10.5px] text-marun">
                Perlu refund manual
              </span>
            )}
            {data.perlu_refund && data.refund_selesai_pada && (
              <span className="inline-flex rounded-full border border-dash-border px-2 py-0.5 text-[10.5px]">
                Refund manual selesai
              </span>
            )}
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          {data.bisa_diproses && (
            <Button type="button" onClick={() => setAksi("proses")}>
              Proses pesanan
            </Button>
          )}
          {data.bisa_dikirim && (
            <Button type="button" onClick={() => setAksi("kirim")}>
              Buat pengiriman
            </Button>
          )}
        </div>
      </header>

      <div className="grid gap-4 lg:grid-cols-2">
        <Panel judul="Informasi pembeli">
          <dl className="grid gap-3 sm:grid-cols-2">
            <Rincian label="Nama" nilai={data.nama_lengkap ?? ""} />
            <Rincian label="Email" nilai={data.email ?? ""} />
            <Rincian label="WhatsApp" nilai={data.whatsapp ?? ""} />
          </dl>
        </Panel>

        <Panel judul="Alamat pengiriman">
          <dl className="grid gap-3">
            <Rincian label="Alamat" nilai={alamatLengkap} />
            <Rincian
              label="Kurir & layanan"
              nilai={[data.kurir, data.estimasi_kirim].filter(Boolean).join(" · ")}
            />
          </dl>
        </Panel>
      </div>

      <Panel judul="Daftar barang">
        <div className="overflow-x-auto">
          <Table>
            <TableHeader>
              <TableRow className="hover:bg-transparent">
                <TableHead>Produk</TableHead>
                <TableHead>SKU / Varian</TableHead>
                <TableHead>Harga</TableHead>
                <TableHead>Jumlah</TableHead>
                <TableHead>Subtotal</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {data.item.map((item) => (
                <TableRow key={`${item.sku}-${item.ukuran}`}>
                  <TableCell>{item.nama}</TableCell>
                  <TableCell>
                    {item.sku}
                    <span className="block text-[10.5px] text-dash-text-muted">
                      {[item.warna, item.ukuran].filter(Boolean).join(" / ")}
                    </span>
                  </TableCell>
                  <TableCell className="whitespace-nowrap">{rupiah(item.harga)}</TableCell>
                  <TableCell>{item.jumlah}</TableCell>
                  <TableCell className="whitespace-nowrap">{rupiah(item.subtotal)}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      </Panel>

      <div className="grid gap-4 lg:grid-cols-2">
        <Panel judul="Rincian pembayaran">
          <dl className="grid gap-2 text-[12.5px]">
            <div className="flex justify-between gap-4">
              <dt className="text-dash-text-muted">Subtotal</dt>
              <dd>{rupiah(data.subtotal)}</dd>
            </div>
            <div className="flex justify-between gap-4">
              <dt className="text-dash-text-muted">Ongkir</dt>
              <dd>{rupiah(data.ongkir ?? 0)}</dd>
            </div>
            {(data.promo_ongkir ?? 0) > 0 && (
              <div className="flex justify-between gap-4">
                <dt className="text-dash-text-muted">Promo ongkir</dt>
                <dd>−{rupiah(data.promo_ongkir ?? 0)}</dd>
              </div>
            )}
            {(data.diskon ?? 0) > 0 && (
              <div className="flex justify-between gap-4">
                <dt className="text-dash-text-muted">
                  Diskon{data.voucher_kode ? ` (${data.voucher_kode})` : ""}
                </dt>
                <dd>−{rupiah(data.diskon ?? 0)}</dd>
              </div>
            )}
            <div className="flex justify-between gap-4 border-t border-dash-border pt-2 font-medium">
              <dt>Total pembayaran</dt>
              <dd>{rupiah(data.total)}</dd>
            </div>
          </dl>
          <dl className="mt-4 grid gap-3 sm:grid-cols-2">
            <Rincian label="Status pembayaran" nilai={data.status_bayar_label} />
            <Rincian label="Metode pembayaran" nilai={data.metode_label ?? ""} />
            <Rincian
              label="Bank / VA"
              nilai={[data.bank, data.nomor_va].filter(Boolean).join(" ")}
            />
            <Rincian
              label="Dibayar pada"
              nilai={data.dibayar_pada ? waktuJakarta(data.dibayar_pada) : ""}
            />
            <Rincian
              label="Batas bayar"
              nilai={data.batas_bayar ? waktuJakarta(data.batas_bayar) : ""}
            />
            <Rincian label="ID transaksi Midtrans" nilai={data.id_transaksi ?? ""} />
          </dl>
        </Panel>

        {data.perlu_refund && (
          <Panel judul="Refund manual">
            <p className="text-[12px] text-dash-text-muted">
              Pembayaran Midtrans masuk setelah pesanan dibatalkan. Proses pengembalian dana
              secara manual melalui dashboard Midtrans, lalu tandai di sini. Penandaan ini
              hanya catatan internal, bukan bukti dana sudah dikembalikan Midtrans.
            </p>
            {data.refund_selesai_pada ? (
              <dl className="mt-3 grid gap-3 sm:grid-cols-2">
                <Rincian
                  label="Ditandai selesai"
                  nilai={waktuJakarta(data.refund_selesai_pada)}
                />
                <Rincian
                  label="Admin"
                  nilai={data.refund_diproses_oleh_email ?? ""}
                />
                <Rincian label="Catatan / referensi" nilai={data.refund_catatan ?? ""} />
              </dl>
            ) : (
              <div className="mt-3 space-y-2">
                <label
                  htmlFor="catatan-refund"
                  className="block text-[11px] uppercase tracking-wide text-dash-text-muted"
                >
                  Catatan / referensi refund (opsional)
                </label>
                <Textarea
                  id="catatan-refund"
                  value={catatanRefund}
                  maxLength={300}
                  onChange={(e) => setCatatanRefund(e.target.value)}
                  placeholder="Mis. nomor transaksi refund Midtrans atau catatan transfer manual"
                />
                <Button
                  type="button"
                  variant="outline"
                  onClick={() => setAksi("refund")}
                >
                  Tandai refund selesai
                </Button>
              </div>
            )}
          </Panel>
        )}

        <Panel judul="Pengiriman">
          {adaPengiriman ? (
            <dl className="grid gap-3 sm:grid-cols-2">
              <Rincian label="Status pengiriman" nilai={data.status_pengiriman_label} />
              <Rincian label="Nomor resi" nilai={data.resi ?? ""} />
              <Rincian label="Kurir & layanan" nilai={data.kurir ?? ""} />
              <Rincian label="Estimasi" nilai={data.estimasi_kirim ?? ""} />
              {data.link_lacak && (
                <div>
                  <dt className="text-[11px] uppercase tracking-wide text-dash-text-muted">
                    Lacak paket
                  </dt>
                  <dd className="mt-0.5 text-[12.5px]">
                    <a
                      href={data.link_lacak}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="underline"
                    >
                      Buka halaman pelacakan
                    </a>
                  </dd>
                </div>
              )}
            </dl>
          ) : (
            <p className="text-[12px] text-dash-text-muted">
              {data.bisa_dikirim
                ? "Pengiriman belum dibuat. Tekan \"Buat pengiriman\" untuk membuat order kurir di Biteship."
                : "Belum ada pengiriman untuk pesanan ini."}
            </p>
          )}
        </Panel>
      </div>

      <Panel judul="Riwayat status">
        {data.riwayat.length === 0 ? (
          <p className="text-[12px] text-dash-text-muted">Belum ada riwayat perubahan status.</p>
        ) : (
          <ol className="space-y-3">
            {[...data.riwayat].reverse().map((r) => (
              <li key={r.id} className="border-b border-dash-border pb-3 last:border-b-0 last:pb-0">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <p className="text-[12.5px] font-medium">
                    {r.status_sebelum && r.status_sebelum !== r.status_sesudah
                      ? `${r.status_sebelum_label} → ${r.status_sesudah_label}`
                      : r.status_sesudah_label}
                  </p>
                  <time className="text-[11px] text-dash-text-muted">
                    {waktuJakarta(r.dibuat)}
                  </time>
                </div>
                <p className="mt-0.5 text-[11.5px] text-dash-text-muted">
                  {[r.sumber_label, r.aktor_email].filter(Boolean).join(" · ")}
                  {r.status_kirim_label ? ` · ${r.status_kirim_label}` : ""}
                </p>
                {r.catatan && <p className="mt-1 text-[12px]">{r.catatan}</p>}
              </li>
            ))}
          </ol>
        )}
      </Panel>

      {teksAksi && (
        <DialogKonfirmasi
          terbuka
          judul={teksAksi.judul}
          labelKonfirmasi={teksAksi.label}
          proses={proses}
          onBatal={() => !proses && setAksi(null)}
          onKonfirmasi={jalankanAksi}
        >
          <p>{teksAksi.isi}</p>
          {aksi === "refund" && catatanRefund.trim() && (
            <p className="mt-2 text-dash-text-muted">
              Catatan: {catatanRefund.trim()}
            </p>
          )}
          <p className="mt-2 text-dash-text-muted">
            Pesanan {data.nomor} · {data.nama_lengkap || "—"} · {rupiah(data.total)}
          </p>
        </DialogKonfirmasi>
      )}
    </div>
  );
}
