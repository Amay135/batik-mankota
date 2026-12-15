"use client";

import { useCallback, useEffect, useRef, useState, type ReactNode } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Skeleton } from "@/components/ui/skeleton";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Textarea } from "@/components/ui/textarea";
import { api, galatPerField, pesanAksi } from "@/lib/api";
import { rupiah } from "@/lib/format";
import {
  HARI_OPERASIONAL,
  drafDari,
  selisihPengaturan,
  validasiPengaturan,
  type DrafPengaturan,
} from "@/lib/pengaturan";
import type { HariOperasional, Pengaturan } from "@/types/skema";

import { DialogKonfirmasi } from "./dialog-konfirmasi";
import { ErrorState } from "./keadaan";

const LABEL = "label-dasbor";
const TIPE_LOGO = ["image/jpeg", "image/png", "image/webp"];
const BATAS_LOGO = 5 * 1024 * 1024;

function Bidang({
  id,
  label,
  galat,
  children,
}: {
  id: string;
  label: string;
  galat?: string;
  children: ReactNode;
}) {
  return (
    <div>
      <Label htmlFor={id} className={LABEL}>
        {label}
      </Label>
      {children}
      {galat && (
        <p role="alert" className="galat-dasbor mt-1">
          {galat}
        </p>
      )}
    </div>
  );
}

/** Pengaturan toko: backend sebagai sumber data; nilai read-only hanya ditampilkan. */
export function PengaturanToko() {
  const [data, setData] = useState<Pengaturan | null>(null);
  const [tersimpan, setTersimpan] = useState<DrafPengaturan | null>(null);
  const [draf, setDraf] = useState<DrafPengaturan | null>(null);
  const [memuat, setMemuat] = useState(true);
  const [galat, setGalat] = useState("");
  const [proses, setProses] = useState(false);
  const [galatField, setGalatField] = useState<Record<string, string>>({});
  const [galatUmum, setGalatUmum] = useState("");
  const [logoBaru, setLogoBaru] = useState<File | null>(null);
  const [preview, setPreview] = useState<string | null>(null);
  const [konfirmasiHapusLogo, setKonfirmasiHapusLogo] = useState(false);
  const inputLogo = useRef<HTMLInputElement>(null);

  const muat = useCallback(async () => {
    setMemuat(true);
    setGalat("");
    try {
      const res = await api<Pengaturan>("/pengaturan/");
      const nilai = drafDari(res);
      setData(res);
      setTersimpan(nilai);
      setDraf(nilai);
      setLogoBaru(null);
    } catch (err) {
      setGalat(pesanAksi(err) || "Gagal memuat pengaturan toko.");
    } finally {
      setMemuat(false);
    }
  }, []);

  useEffect(() => {
    void muat();
  }, [muat]);

  useEffect(() => {
    if (!logoBaru) {
      setPreview(null);
      return;
    }
    const url = URL.createObjectURL(logoBaru);
    setPreview(url);
    return () => URL.revokeObjectURL(url);
  }, [logoBaru]);

  const perubahan = tersimpan && draf ? selisihPengaturan(tersimpan, draf) : {};
  const kotor = Object.keys(perubahan).length > 0 || logoBaru !== null;

  function ubah<K extends keyof DrafPengaturan>(kunci: K, nilai: DrafPengaturan[K]) {
    setDraf((d) => (d ? { ...d, [kunci]: nilai } : d));
    setGalatField((g) => {
      if (!(kunci in g)) return g;
      const salinan = { ...g };
      delete salinan[kunci];
      return salinan;
    });
  }

  function ubahHari(kode: HariOperasional, dicentang: boolean) {
    if (!draf) return;
    const dipilih = new Set(draf.hari_operasional);
    if (dicentang) dipilih.add(kode);
    else dipilih.delete(kode);
    ubah(
      "hari_operasional",
      HARI_OPERASIONAL.filter(([k]) => dipilih.has(k)).map(([k]) => k),
    );
  }

  function pilihLogo(berkas: File | null) {
    setGalatField((g) => {
      const salinan = { ...g };
      delete salinan.logo;
      return salinan;
    });
    if (!berkas) {
      setLogoBaru(null);
      return;
    }
    if (!TIPE_LOGO.includes(berkas.type)) {
      setGalatField((g) => ({ ...g, logo: "Format logo harus JPEG, PNG, atau WEBP." }));
      if (inputLogo.current) inputLogo.current.value = "";
      return;
    }
    if (berkas.size > BATAS_LOGO) {
      setGalatField((g) => ({ ...g, logo: "Ukuran logo maksimal 5 MB." }));
      if (inputLogo.current) inputLogo.current.value = "";
      return;
    }
    setLogoBaru(berkas);
  }

  async function simpan(e: React.FormEvent) {
    e.preventDefault();
    if (!draf || proses) return;
    const salah = validasiPengaturan(draf);
    setGalatField(salah);
    setGalatUmum("");
    if (Object.keys(salah).length > 0) return;

    setProses(true);
    try {
      let res = data;
      if (Object.keys(perubahan).length > 0) {
        res = await api<Pengaturan>("/pengaturan/", { method: "PATCH", body: perubahan });
      }
      if (logoBaru) {
        const badan = new FormData();
        badan.append("logo", logoBaru);
        res = await api<Pengaturan>("/pengaturan/", { method: "PATCH", body: badan });
      }
      if (res) {
        const nilai = drafDari(res);
        setData(res);
        setTersimpan(nilai);
        setDraf(nilai);
        setLogoBaru(null);
        if (inputLogo.current) inputLogo.current.value = "";
      }
      toast.success("Pengaturan toko disimpan.");
    } catch (err) {
      const perField = galatPerField(err);
      setGalatField(perField);
      if (Object.keys(perField).length === 0) {
        setGalatUmum(pesanAksi(err) || "Gagal menyimpan pengaturan toko.");
      }
    } finally {
      setProses(false);
    }
  }

  function batal() {
    if (!tersimpan) return;
    setDraf({ ...tersimpan, hari_operasional: [...tersimpan.hari_operasional] });
    setLogoBaru(null);
    setGalatField({});
    setGalatUmum("");
    if (inputLogo.current) inputLogo.current.value = "";
  }

  async function hapusLogo() {
    setProses(true);
    try {
      await api("/pengaturan/logo/", { method: "DELETE" });
      setData(await api<Pengaturan>("/pengaturan/"));
      setKonfirmasiHapusLogo(false);
      toast.success("Logo toko dihapus.");
    } catch (err) {
      setGalatUmum(pesanAksi(err) || "Gagal menghapus logo.");
    } finally {
      setProses(false);
    }
  }

  if (memuat) {
    return (
      <div role="status" aria-label="Memuat pengaturan toko" className="space-y-3">
        <Skeleton className="h-8 w-56" />
        <Skeleton className="h-64 w-full" />
      </div>
    );
  }

  if (galat) {
    return (
      <div className="space-y-3">
        <ErrorState pesan={galat} />
        <Button type="button" variant="outline" onClick={() => void muat()}>
          Coba lagi
        </Button>
      </div>
    );
  }

  if (!data || !draf) return null;

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-2xl">Pengaturan Toko</h1>
        <p className="mt-1 text-[12px] text-dash-text-muted">
          Profil, jam operasional, serta informasi pengiriman dan pembayaran.
        </p>
      </header>

      <form onSubmit={simpan} className="panel-dasbor space-y-4">
        <Tabs defaultValue="profil">
          <TabsList className="flex h-auto w-full flex-wrap justify-start gap-1 bg-dash-bg-alt p-1 text-dash-text">
            <TabsTrigger
              value="profil"
              className="data-[state=active]:bg-dash-surface data-[state=active]:text-dash-text"
            >
              Profil Toko
            </TabsTrigger>
            <TabsTrigger
              value="operasional"
              className="data-[state=active]:bg-dash-surface data-[state=active]:text-dash-text"
            >
              Operasional
            </TabsTrigger>
            <TabsTrigger
              value="pengiriman"
              className="data-[state=active]:bg-dash-surface data-[state=active]:text-dash-text"
            >
              Pengiriman
            </TabsTrigger>
            <TabsTrigger
              value="pembayaran"
              className="data-[state=active]:bg-dash-surface data-[state=active]:text-dash-text"
            >
              Pembayaran
            </TabsTrigger>
          </TabsList>

          <TabsContent value="profil" className="space-y-5 pt-3">
            <div className="flex flex-col gap-3 sm:flex-row sm:items-start">
              <div className="flex h-24 w-24 shrink-0 items-center justify-center overflow-hidden rounded-md border border-dash-border bg-dash-bg-alt">
                {preview || data.logo_url ? (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img
                    src={preview ?? data.logo_url ?? ""}
                    alt="Pratinjau logo toko"
                    className="max-h-full max-w-full object-contain"
                  />
                ) : (
                  <span className="px-2 text-center text-[10.5px] text-dash-text-muted">
                    Belum ada logo
                  </span>
                )}
              </div>
              <div className="space-y-2">
                <Bidang id="logo-toko" label="Logo toko" galat={galatField.logo}>
                  <Input
                    id="logo-toko"
                    ref={inputLogo}
                    type="file"
                    accept="image/jpeg,image/png,image/webp"
                    onChange={(e) => pilihLogo(e.target.files?.[0] ?? null)}
                  />
                  <p className="mt-1 text-[11px] text-dash-text-muted">
                    JPEG, PNG, atau WEBP. Maksimal 5 MB.
                  </p>
                </Bidang>
                <div className="flex flex-wrap gap-2">
                  {logoBaru && (
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      onClick={() => pilihLogo(null)}
                    >
                      Batalkan pilihan
                    </Button>
                  )}
                  {data.logo_url && !logoBaru && (
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      onClick={() => setKonfirmasiHapusLogo(true)}
                    >
                      Hapus logo
                    </Button>
                  )}
                </div>
              </div>
            </div>

            <div className="grid gap-4 sm:grid-cols-2">
              <div className="sm:col-span-2">
                <Bidang id="nama-toko" label="Nama toko" galat={galatField.nama_toko}>
                  <Input
                    id="nama-toko"
                    value={draf.nama_toko}
                    onChange={(e) => ubah("nama_toko", e.target.value)}
                  />
                </Bidang>
              </div>
              <div className="sm:col-span-2">
                <Bidang id="deskripsi-toko" label="Deskripsi toko" galat={galatField.deskripsi}>
                  <Textarea
                    id="deskripsi-toko"
                    value={draf.deskripsi}
                    onChange={(e) => ubah("deskripsi", e.target.value)}
                    rows={3}
                    placeholder="Cerita singkat tentang toko"
                  />
                </Bidang>
              </div>
              <div className="sm:col-span-2">
                <Bidang id="alamat-toko" label="Alamat lengkap" galat={galatField.alamat}>
                  <Textarea
                    id="alamat-toko"
                    value={draf.alamat}
                    onChange={(e) => ubah("alamat", e.target.value)}
                    rows={2}
                  />
                </Bidang>
              </div>
              <Bidang id="kota-toko" label="Kota/kabupaten" galat={galatField.kota}>
                <Input
                  id="kota-toko"
                  value={draf.kota}
                  onChange={(e) => ubah("kota", e.target.value)}
                />
              </Bidang>
              <Bidang id="provinsi-toko" label="Provinsi" galat={galatField.provinsi}>
                <Input
                  id="provinsi-toko"
                  value={draf.provinsi}
                  onChange={(e) => ubah("provinsi", e.target.value)}
                />
              </Bidang>
              <Bidang id="kode-pos-toko" label="Kode pos" galat={galatField.kode_pos}>
                <Input
                  id="kode-pos-toko"
                  inputMode="numeric"
                  value={draf.kode_pos}
                  onChange={(e) => ubah("kode_pos", e.target.value)}
                />
              </Bidang>
              <Bidang id="telepon-toko" label="Nomor telepon" galat={galatField.telepon}>
                <Input
                  id="telepon-toko"
                  type="tel"
                  inputMode="tel"
                  value={draf.telepon}
                  onChange={(e) => ubah("telepon", e.target.value)}
                  placeholder="0812xxxxxxx"
                />
              </Bidang>
              <Bidang id="email-toko" label="Email toko" galat={galatField.email}>
                <Input
                  id="email-toko"
                  type="email"
                  value={draf.email}
                  onChange={(e) => ubah("email", e.target.value)}
                  placeholder="toko@mankota.id"
                />
              </Bidang>
            </div>
          </TabsContent>

          <TabsContent value="operasional" className="space-y-5 pt-3">
            <div className="grid gap-4 sm:grid-cols-2">
              <Bidang id="jam-buka" label="Jam buka" galat={galatField.jam_buka}>
                <Input
                  id="jam-buka"
                  type="time"
                  value={draf.jam_buka}
                  onChange={(e) => ubah("jam_buka", e.target.value)}
                />
              </Bidang>
              <Bidang id="jam-tutup" label="Jam tutup" galat={galatField.jam_tutup}>
                <Input
                  id="jam-tutup"
                  type="time"
                  value={draf.jam_tutup}
                  onChange={(e) => ubah("jam_tutup", e.target.value)}
                />
              </Bidang>
            </div>

            <fieldset>
              <legend className={LABEL}>Hari operasional</legend>
              <div className="flex flex-wrap gap-x-5 gap-y-2">
                {HARI_OPERASIONAL.map(([kode, label]) => (
                  <label key={kode} className="flex items-center gap-2 text-[12.5px]">
                    <Checkbox
                      checked={draf.hari_operasional.includes(kode)}
                      onCheckedChange={(nilai) => ubahHari(kode, nilai === true)}
                    />
                    {label}
                  </label>
                ))}
              </div>
            </fieldset>

            <Bidang id="pengumuman-toko" label="Pemberitahuan toko" galat={galatField.pengumuman}>
              <Textarea
                id="pengumuman-toko"
                value={draf.pengumuman}
                onChange={(e) => ubah("pengumuman", e.target.value)}
                rows={2}
                placeholder="Mis. tutup pada tanggal tertentu"
              />
            </Bidang>

            <Bidang id="zona-waktu" label="Zona waktu">
              <Input id="zona-waktu" value={data.zona_waktu} readOnly disabled />
              <p className="mt-1 text-[11px] text-dash-text-muted">
                Zona waktu sistem dikelola server dan tidak dapat diubah dari halaman ini.
              </p>
            </Bidang>
          </TabsContent>

          <TabsContent value="pengiriman" className="space-y-3 pt-3">
            <p className="text-[12px] text-dash-text-muted">
              Nilai ini dipakai saat checkout dan diatur di konfigurasi server.
            </p>
            <div className="grid gap-3 sm:grid-cols-2">
              <div className="rounded-md border border-dash-border p-3">
                <p className="text-[11px] uppercase tracking-wide text-dash-text-muted">
                  Ongkos kirim ({data.pengiriman.penyedia})
                </p>
                <p className="mt-1 font-serif text-[20px]">
                  {data.pengiriman.kurir.join(", ") || "-"}
                </p>
              </div>
              <div className="rounded-md border border-dash-border p-3">
                <p className="text-[11px] uppercase tracking-wide text-dash-text-muted">
                  Gratis ongkir mulai
                </p>
                <p className="mt-1 font-serif text-[20px]">
                  {rupiah(data.pengiriman.gratis_ongkir_min)}
                </p>
              </div>
            </div>
          </TabsContent>

          <TabsContent value="pembayaran" className="space-y-3 pt-3">
            <p className="text-[12px] text-dash-text-muted">
              Metode yang tersedia untuk pesanan online. Kredensial payment gateway dikelola
              di server dan tidak ditampilkan di sini.
            </p>
            <ul className="divide-y divide-dash-border">
              {data.pembayaran.map((metode) => (
                <li
                  key={metode.kode}
                  className="flex items-center justify-between gap-3 py-2 text-[12.5px]"
                >
                  <span>{metode.label}</span>
                  <span className="rounded border border-dash-border px-1.5 text-[10px] text-dash-text-muted">
                    Aktif
                  </span>
                </li>
              ))}
            </ul>
          </TabsContent>
        </Tabs>

        {galatUmum && <ErrorState pesan={galatUmum} />}

        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-dash-border pt-3">
          <p role="status" className="text-[11px] text-dash-text-muted">
            {kotor ? "Ada perubahan yang belum disimpan." : "Semua perubahan sudah tersimpan."}
          </p>
          <div className="flex gap-2">
            <Button type="button" variant="outline" onClick={batal} disabled={!kotor || proses}>
              Batalkan perubahan
            </Button>
            <Button type="submit" disabled={!kotor || proses}>
              {proses ? "Menyimpan..." : "Simpan pengaturan"}
            </Button>
          </div>
        </div>
      </form>

      <DialogKonfirmasi
        terbuka={konfirmasiHapusLogo}
        judul="Hapus logo toko?"
        labelKonfirmasi="Hapus logo"
        proses={proses}
        onBatal={() => setKonfirmasiHapusLogo(false)}
        onKonfirmasi={() => void hapusLogo()}
      >
        <p>Logo akan dihapus dari toko. Tindakan ini tidak dapat dibatalkan.</p>
      </DialogKonfirmasi>
    </div>
  );
}
