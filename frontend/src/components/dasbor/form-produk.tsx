"use client";

import { useState } from "react";

import { api, galatPerField, pesanAksi } from "@/lib/api";
import { galatFoto, MAKS_FOTO } from "@/lib/foto";
import { rupiah } from "@/lib/format";
import { rapikanNama } from "@/lib/master";
import { BERAT_DEFAULT_GRAM, beratGram } from "@/lib/produk";
import { skuOtomatis } from "@/lib/sku";
import { slugOtomatis } from "@/lib/slug";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import type {
  AtributAdmin,
  FotoAdmin,
  KategoriAdmin,
  MotifAdmin,
  ProdukAdmin,
  VarianAdmin,
} from "@/types/skema";

import { ModalDasbor } from "./modal-dasbor";
import { ErrorState } from "./keadaan";
import { PilihanKreatif, type OpsiKreatif } from "./pilihan-kreatif";

const LABEL_KOLOM = "mb-1.5 block text-[11px] text-dash-text-muted";
// Warna varian tetap pilihan bawaan; warna utama produk memakai master AtributProduk.
const WARNA = ["indigo", "soga", "krem", "hitam"] as const;
const UKURAN: VarianAdmin["ukuran"][] = ["S", "M", "L", "XL", "XXL", "ALL"];

type Form = {
  nama: string;
  slug: string;
  kategori: string;
  jenis: NonNullable<ProdukAdmin["jenis"]>;
  teknik: string;
  motif: string;
  bentuk: string;
  warna_utama: string;
  koleksi: string;
  perajin: string;
  deskripsi: string;
  bahan_detail: string;
  perawatan: string;
  cerita_judul: string;
  cerita_isi: string;
  harga: string;
  berat_gram: string;
  unggulan: boolean;
  aktif: boolean;
};

type FormVarian = {
  id?: number;
  warna: VarianAdmin["warna"];
  ukuran: VarianAdmin["ukuran"];
  sku: string;
  // SKU lama selalu manual; SKU baru mengikuti generator sampai admin mengetik.
  skuManual: boolean;
  harga_beli: string;
  aktif: boolean;
};

type Unggahan = { file: File; url: string };

type Props = {
  produk: ProdukAdmin | null;
  kategori: KategoriAdmin[];
  motif: MotifAdmin[];
  atribut: AtributAdmin[];
  buatKategori: (nama: string) => Promise<OpsiKreatif>;
  buatMotif: (nama: string) => Promise<OpsiKreatif>;
  buatAtribut: (
    jenis: "teknik" | "bentuk" | "warna",
    nama: string,
  ) => Promise<OpsiKreatif>;
  onTutup: () => void;
  onBerhasil: (pesan: string) => Promise<void>;
};

function labelAtribut(
  atribut: AtributAdmin[],
  jenis: "teknik" | "bentuk" | "warna",
  slug: string,
  fallback: string = slug,
): string {
  return atribut.find((a) => a.jenis === jenis && a.slug === slug)?.nama ?? fallback;
}

function formAwal(
  p: ProdukAdmin | null,
  kategori: KategoriAdmin[],
  motif: MotifAdmin[],
  atribut: AtributAdmin[],
): Form {
  return {
    nama: p?.nama ?? "",
    slug: p?.slug ?? "",
    // Field master disimpan sebagai teks; ID/slug diresolusi saat simpan.
    kategori: p
      ? (kategori.find((k) => String(k.id) === String(p.kategori))?.nama ?? "")
      : "",
    jenis: p?.jenis ?? "batik",
    teknik: p
      ? labelAtribut(atribut, "teknik", p.teknik ?? "")
      : labelAtribut(atribut, "teknik", "tulis", "Batik Tulis"),
    motif: p
      ? (motif.find((m) => m.slug === (p.motif ?? ""))?.nama ?? (p.motif ?? ""))
      : "",
    bentuk: p
      ? labelAtribut(atribut, "bentuk", p.bentuk)
      : labelAtribut(atribut, "bentuk", "kemeja", "Kemeja"),
    warna_utama: p
      ? labelAtribut(atribut, "warna", p.warna_utama)
      : labelAtribut(atribut, "warna", "indigo", "Indigo"),
    koleksi: p?.koleksi ?? "",
    perajin: p?.perajin ?? "",
    deskripsi: p?.deskripsi ?? "",
    bahan_detail: p?.bahan_detail ?? "",
    perawatan: p?.perawatan ?? "",
    cerita_judul: p?.cerita_judul ?? "",
    cerita_isi: p?.cerita_isi ?? "",
    harga: p ? String(p.harga) : "",
    berat_gram: String(p?.berat_gram ?? BERAT_DEFAULT_GRAM),
    unggulan: p?.unggulan ?? false,
    aktif: p?.aktif ?? true,
  };
}

function varianAwal(p: ProdukAdmin | null): FormVarian[] {
  return (p?.varian ?? []).map((v) => ({
    id: v.id,
    warna: v.warna,
    ukuran: v.ukuran,
    sku: v.sku,
    skuManual: true,
    harga_beli: String(v.harga_beli ?? 0),
    aktif: v.aktif ?? true,
  }));
}

function buangUrl(unggahan: Unggahan) {
  URL.revokeObjectURL(unggahan.url);
}

export function FormProduk({
  produk,
  kategori,
  motif,
  atribut,
  buatKategori,
  buatMotif,
  buatAtribut,
  onTutup,
  onBerhasil,
}: Props) {
  const [form, setForm] = useState<Form>(() =>
    formAwal(produk, kategori, motif, atribut),
  );
  // Slug produk lama dianggap manual agar URL publik tidak berubah saat nama diedit.
  const [slugManual, setSlugManual] = useState(produk !== null);
  const [varian, setVarian] = useState<FormVarian[]>(() => varianAwal(produk));
  const [foto, setFoto] = useState<FotoAdmin[]>(() => produk?.foto ?? []);
  const [galatField, setGalatField] = useState<Record<string, string>>({});
  const [galatUmum, setGalatUmum] = useState("");
  const [proses, setProses] = useState(false);
  const [unggahan, setUnggahan] = useState<Unggahan[]>([]);
  const [utamaBaru, setUtamaBaru] = useState<number | null>(null);
  const [galatBerkas, setGalatBerkas] = useState("");

  function ubah<K extends keyof Form>(kunci: K, nilai: Form[K]) {
    setForm((f) => ({ ...f, [kunci]: nilai }));
  }

  function ubahNama(nilai: string) {
    setForm((f) => ({
      ...f,
      nama: nilai,
      ...(slugManual ? {} : { slug: slugOtomatis(nilai) }),
    }));
    // SKU yang belum disentuh admin mengikuti nama produk; SKU manual dibiarkan.
    setVarian((rows) =>
      rows.map((row) =>
        row.skuManual ? row : { ...row, sku: skuOtomatis(nilai, row.warna, row.ukuran) },
      ),
    );
  }

  function ubahVarian(i: number, nilai: Partial<FormVarian>) {
    setVarian((rows) =>
      rows.map((row, j) => {
        if (j !== i) return row;
        const baru = { ...row, ...nilai };
        const gantiAtribut = nilai.warna !== undefined || nilai.ukuran !== undefined;
        if (gantiAtribut && !baru.skuManual) {
          baru.sku = skuOtomatis(form.nama, baru.warna, baru.ukuran);
        }
        return baru;
      }),
    );
  }

  function tambahVarian() {
    setVarian((v) => [
      ...v,
      {
        warna: "indigo",
        ukuran: "M",
        sku: skuOtomatis(form.nama, "indigo", "M"),
        skuManual: false,
        harga_beli: "0",
        aktif: true,
      },
    ]);
  }

  function isiVarian(v: FormVarian) {
    return {
      warna: v.warna,
      ukuran: v.ukuran,
      // Kosong = biarkan backend membuat SKU otomatis.
      sku: v.skuManual ? v.sku.trim() : "",
      harga_beli: Number(v.harga_beli),
      aktif: v.aktif,
    };
  }

  async function simpan(e: React.FormEvent) {
    e.preventDefault();
    setGalatField({});
    setGalatUmum("");
    setGalatBerkas("");

    const kombinasi = varian.map((v) => `${v.warna}-${v.ukuran}`);
    if (new Set(kombinasi).size !== kombinasi.length) {
      setGalatField({ varian: "Ada kombinasi warna dan ukuran yang sama." });
      return;
    }
    // Produk baru tanpa varian aktif tidak bisa dijual atau dicetak labelnya.
    if (!produk && !varian.some((v) => v.aktif)) {
      setGalatField({ varian: "Tambahkan minimal satu varian aktif." });
      return;
    }

    const batik = form.jenis === "batik";
    const kategoriTeks = rapikanNama(form.kategori);
    const motifTeks = rapikanNama(form.motif);
    const teknikTeks = rapikanNama(form.teknik);
    const bentukTeks = rapikanNama(form.bentuk);
    const warnaTeks = rapikanNama(form.warna_utama);
    const wajib: Record<string, string> = {};
    if (!kategoriTeks) wajib.kategori = "Isi kategori.";
    if (!bentukTeks) wajib.bentuk = "Isi bentuk.";
    if (!warnaTeks) wajib.warna_utama = "Isi warna utama.";
    if (batik && !teknikTeks) wajib.teknik = "Isi teknik.";
    if (batik && !motifTeks) wajib.motif = "Isi motif.";
    if (Object.keys(wajib).length > 0) {
      setGalatField(wajib);
      return;
    }
    const berat = beratGram(form.berat_gram);
    if (berat === null) {
      setGalatField({ berat_gram: "Berat harus bilangan bulat positif (gram)." });
      return;
    }

    setProses(true);
    try {
      // Teks bebas diresolusi ke master yang ada (case/spasi diabaikan) atau dibuat baru.
      const kategori = await buatKategori(kategoriTeks);
      const bentuk = await buatAtribut("bentuk", bentukTeks);
      const warna = await buatAtribut("warna", warnaTeks);
      const teknik = batik ? await buatAtribut("teknik", teknikTeks) : null;
      const motif = batik ? await buatMotif(motifTeks) : null;

      const body = {
        nama: form.nama,
        // Slug kosong saat create = backend membuat slug unik dari nama.
        slug: produk ? form.slug : slugManual ? form.slug : "",
        kategori: Number(kategori.nilai),
        jenis: form.jenis,
        // Motif/teknik hanya untuk batik; backend juga membersihkannya untuk non-batik.
        ...(batik && teknik && motif
          ? { teknik: teknik.nilai, motif: motif.nilai }
          : {}),
        bentuk: bentuk.nilai,
        warna_utama: warna.nilai,
        koleksi: form.koleksi,
        perajin: form.perajin,
        deskripsi: form.deskripsi,
        bahan_detail: form.bahan_detail,
        perawatan: form.perawatan,
        cerita_judul: form.cerita_judul,
        cerita_isi: form.cerita_isi,
        harga: Number(form.harga),
        berat_gram: berat,
        unggulan: form.unggulan,
        aktif: form.aktif,
      };
      if (!produk) {
        // Produk, varian, dan foto lahir dalam satu transaksi backend.
        const fd = new FormData();
        for (const [kunci, nilai] of Object.entries(body)) {
          fd.append(kunci, String(nilai));
        }
        fd.append("varian", JSON.stringify(varian.map(isiVarian)));
        const berkas = [...unggahan];
        if (utamaBaru !== null && utamaBaru > 0) {
          const [utama] = berkas.splice(utamaBaru, 1);
          berkas.unshift(utama);
        }
        for (const u of berkas) fd.append("foto", u.file);
        await api<ProdukAdmin>("/katalog/kelola/produk/", { method: "POST", body: fd });
        unggahan.forEach(buangUrl);
      } else {
        const id = produk.id;
        await api(`/katalog/kelola/produk/${id}/`, { method: "PATCH", body });
        for (const v of varian) {
          const isi = isiVarian(v);
          if (v.id) {
            await api(`/katalog/kelola/varian/${v.id}/`, { method: "PATCH", body: isi });
          } else {
            await api(`/katalog/kelola/produk/${id}/varian/`, { method: "POST", body: isi });
          }
        }
        // Varian yang dihapus dari form dinonaktifkan, bukan dihapus permanen.
        const tersisa = new Set(
          varian.map((v) => v.id).filter((x): x is number => x !== undefined),
        );
        for (const lama of produk.varian) {
          if (!tersisa.has(lama.id)) {
            await api(`/katalog/kelola/varian/${lama.id}/`, {
              method: "PATCH",
              body: { aktif: false },
            });
          }
        }

        const hasil: FotoAdmin[] = [];
        let terunggah = 0;
        let utamaTersimpan: number | null = null;
        try {
          for (const u of unggahan) {
            const fd = new FormData();
            fd.append("gambar", u.file);
            fd.append("jenis", "depan");
            fd.append("alt", form.nama);
            fd.append("urutan", String(foto.length + terunggah));
            const baru = await api<FotoAdmin>(`/katalog/kelola/produk/${id}/foto/`, {
              method: "POST",
              body: fd,
            });
            hasil.push(baru);
            terunggah += 1;
            if (utamaBaru === terunggah - 1) {
              await api(`/katalog/kelola/foto/${baru.id}/`, {
                method: "PATCH",
                body: { utama: true },
              });
              utamaTersimpan = terunggah - 1;
            }
          }
        } catch (err) {
          // Yang sudah terunggah tetap disimpan di state agar tidak dipilih ulang.
          const utama =
            utamaTersimpan !== null ? hasil[utamaTersimpan] : undefined;
          setFoto((f) =>
            utama
              ? [utama, ...f, ...hasil.filter((x) => x.id !== utama.id)]
              : [...f, ...hasil],
          );
          setUnggahan((rows) => rows.slice(terunggah));
          unggahan.slice(0, terunggah).forEach(buangUrl);
          setUtamaBaru((u) =>
            u === null ? null : u < terunggah ? null : u - terunggah,
          );
          throw err;
        }
        // Tandai tersimpan lebih dulu agar retry tidak mengunggah ulang.
        setUnggahan([]);
        unggahan.forEach(buangUrl);
        const utama = utamaBaru !== null ? hasil[utamaBaru] : undefined;
        setFoto((f) =>
          utama ? [utama, ...f, ...hasil.filter((x) => x.id !== utama.id)] : [...f, ...hasil],
        );
      }
      await onBerhasil(produk ? "Produk diperbarui." : "Produk ditambahkan.");
    } catch (err) {
      setGalatField(galatPerField(err));
      setGalatUmum(pesanAksi(err));
    } finally {
      setProses(false);
    }
  }

  function pilihBerkas(e: React.ChangeEvent<HTMLInputElement>) {
    const files = Array.from(e.target.files ?? []);
    e.target.value = "";
    const pesan: string[] = [];
    const baru: Unggahan[] = [];
    for (const file of files) {
      if (foto.length + unggahan.length + baru.length >= MAKS_FOTO) {
        pesan.push(`Maksimal ${MAKS_FOTO} foto per produk.`);
        break;
      }
      const galat = galatFoto(file);
      if (galat) {
        pesan.push(galat);
        continue;
      }
      baru.push({ file, url: URL.createObjectURL(file) });
    }
    if (baru.length) setUnggahan((u) => [...u, ...baru]);
    setGalatBerkas(pesan.join(" "));
  }

  function hapusUnggahan(i: number) {
    const target = unggahan[i];
    if (target) buangUrl(target);
    setUnggahan((rows) => rows.filter((_, j) => j !== i));
    setUtamaBaru((u) => (u === null ? null : u === i ? null : u > i ? u - 1 : u));
  }

  async function jadikanUtamaLama(id: number) {
    setProses(true);
    setGalatBerkas("");
    try {
      await api(`/katalog/kelola/foto/${id}/`, {
        method: "PATCH",
        body: { utama: true },
      });
      setUtamaBaru(null);
      setFoto((f) => {
        const utama = f.find((x) => x.id === id);
        return utama ? [utama, ...f.filter((x) => x.id !== id)] : f;
      });
    } catch (err) {
      setGalatBerkas(pesanAksi(err) || "Gagal menjadikan foto utama.");
    } finally {
      setProses(false);
    }
  }

  async function hapusFoto(id: number) {
    setProses(true);
    setGalatBerkas("");
    try {
      await api(`/katalog/kelola/foto/${id}/`, { method: "DELETE" });
      setFoto((f) => f.filter((x) => x.id !== id));
    } catch (err) {
      setGalatBerkas(pesanAksi(err) || "Gagal menghapus foto.");
    } finally {
      setProses(false);
    }
  }

  const kolom = (label: string, isi: React.ReactNode) => (
    <label className="block">
      <span className={`block ${LABEL_KOLOM}`}>{label}</span>
      {isi}
    </label>
  );

  const totalFoto = foto.length + unggahan.length;
  // Tanpa foto tersimpan, foto baru pertama otomatis menjadi utama.
  const indeksUtamaBaru =
    utamaBaru ?? (foto.length === 0 && unggahan.length > 0 ? 0 : null);

  const opsiKategori: OpsiKreatif[] = kategori.map((k) => ({
    nilai: String(k.id),
    label: k.nama,
  }));
  const opsiMotif: OpsiKreatif[] = motif.map((m) => ({
    nilai: m.slug,
    label: m.nama,
  }));
  const opsiAtribut = (jenis: "teknik" | "bentuk" | "warna"): OpsiKreatif[] =>
    atribut.flatMap((a) =>
      a.jenis === jenis && a.slug
        ? [{ nilai: a.slug, label: a.nama }]
        : [],
    );

  return (
    <ModalDasbor terbuka judul={produk ? `Ubah ${produk.nama}` : "Tambah produk"} onTutup={onTutup}>
      <form onSubmit={simpan} className="space-y-5">
        <div className="grid gap-3 sm:grid-cols-2">
          {kolom(
            "Nama",
            <>
              <Input value={form.nama} onChange={(e) => ubahNama(e.target.value)} required />
              {galatField.nama && (
                <span role="alert" className="galat-dasbor">{galatField.nama}</span>
              )}
            </>,
          )}
          {kolom(
            "Slug",
            <>
              <Input
                value={form.slug}
                onChange={(e) => {
                  setSlugManual(true);
                  ubah("slug", e.target.value);
                }}
              />
              <span className="mt-1 block text-[10.5px] text-dash-text-muted">
                Dibuat otomatis dari nama. Slug produk lama tidak berubah saat nama
                diedit.
              </span>
              {galatField.slug && (
                <span role="alert" className="galat-dasbor">{galatField.slug}</span>
              )}
            </>,
          )}
          {kolom(
            "Kategori",
            <PilihanKreatif
              id="produk-kategori"
              opsi={opsiKategori}
              nilai={form.kategori}
              onUbah={(teks) => ubah("kategori", teks)}
              placeholder="Ketik kategori"
              required
            />,
          )}
          {kolom(
            "Jenis produk",
            <select
              className="input-dasbor"
              value={form.jenis}
              onChange={(e) => ubah("jenis", e.target.value as Form["jenis"])}
            >
              <option value="batik">Batik</option>
              <option value="non-batik">Non-Batik</option>
            </select>,
          )}
          {form.jenis === "batik" &&
            kolom(
              "Motif",
              <PilihanKreatif
                id="produk-motif"
                opsi={opsiMotif}
                nilai={form.motif}
                onUbah={(teks) => ubah("motif", teks)}
                placeholder="Ketik motif"
                required
              />,
            )}
          {form.jenis === "batik" &&
            kolom(
              "Teknik",
              <PilihanKreatif
                id="produk-teknik"
                opsi={opsiAtribut("teknik")}
                nilai={form.teknik}
                onUbah={(teks) => ubah("teknik", teks)}
                placeholder="Ketik teknik"
              />,
            )}
          {kolom(
            "Bentuk",
            <PilihanKreatif
              id="produk-bentuk"
              opsi={opsiAtribut("bentuk")}
              nilai={form.bentuk}
              onUbah={(teks) => ubah("bentuk", teks)}
              placeholder="Ketik bentuk"
            />,
          )}
          {kolom(
            "Warna utama",
            <PilihanKreatif
              id="produk-warna"
              opsi={opsiAtribut("warna")}
              nilai={form.warna_utama}
              onUbah={(teks) => ubah("warna_utama", teks)}
              placeholder="Ketik warna"
            />,
          )}
          {kolom(
            "Harga jual (Rupiah)",
            <>
              <Input
                type="number"
                min={0}
                value={form.harga}
                onChange={(e) => ubah("harga", e.target.value)}
                required
              />
              {galatField.harga && (
                <span role="alert" className="galat-dasbor">{galatField.harga}</span>
              )}
            </>,
          )}
          {kolom(
            "Berat produk (gram)",
            <>
              <Input
                type="number"
                min={1}
                step={1}
                value={form.berat_gram}
                onChange={(e) => ubah("berat_gram", e.target.value)}
              />
              {galatField.berat_gram && (
                <span role="alert" className="galat-dasbor">{galatField.berat_gram}</span>
              )}
            </>,
          )}
          {kolom(
            "Koleksi",
            <Input value={form.koleksi} onChange={(e) => ubah("koleksi", e.target.value)} />,
          )}
          {kolom(
            "Perajin",
            <Input value={form.perajin} onChange={(e) => ubah("perajin", e.target.value)} />,
          )}
        </div>

        <div className="grid gap-3">
          {kolom(
            "Deskripsi",
            <textarea
              className="input-dasbor min-h-20"
              value={form.deskripsi}
              onChange={(e) => ubah("deskripsi", e.target.value)}
            />,
          )}
          {kolom(
            "Bahan",
            <textarea
              className="input-dasbor min-h-16"
              value={form.bahan_detail}
              onChange={(e) => ubah("bahan_detail", e.target.value)}
            />,
          )}
          {kolom(
            "Perawatan",
            <textarea
              className="input-dasbor min-h-16"
              value={form.perawatan}
              onChange={(e) => ubah("perawatan", e.target.value)}
            />,
          )}
          {kolom(
            "Judul cerita produk",
            <Input
              value={form.cerita_judul}
              onChange={(e) => ubah("cerita_judul", e.target.value)}
            />,
          )}
          {kolom(
            "Cerita produk",
            <textarea
              className="input-dasbor min-h-20"
              value={form.cerita_isi}
              onChange={(e) => ubah("cerita_isi", e.target.value)}
            />,
          )}
        </div>

        <div className="flex flex-wrap gap-4 text-[12px]">
          <label className="flex items-center gap-2">
            <input
              type="checkbox"
              checked={form.unggulan}
              onChange={(e) => ubah("unggulan", e.target.checked)}
            />
            Pilihan Mankota
          </label>
          <label className="flex items-center gap-2">
            <input
              type="checkbox"
              checked={form.aktif}
              onChange={(e) => ubah("aktif", e.target.checked)}
            />
            Aktif (tampil di katalog)
          </label>
        </div>

        <section aria-labelledby="judul-varian-form">
          <div className="flex items-center justify-between">
            <h3 id="judul-varian-form" className="font-sans text-[12.5px] font-semibold">Varian</h3>
            <Button type="button" variant="outline" size="sm" onClick={tambahVarian}>
              Tambah varian
            </Button>
          </div>
          {galatField.varian && <ErrorState pesan={galatField.varian} />}
          {varian.length === 0 ? (
            <p className="py-3 text-[11.5px] text-dash-text-muted">
              Belum ada varian. Produk tanpa varian belum bisa dijual atau dicetak labelnya.
            </p>
          ) : (
            <div className="mt-2 space-y-2">
              {varian.map((v, i) => (
                <div key={v.id ?? `baru-${i}`} className="grid gap-2 rounded-md border border-dash-border p-2 sm:grid-cols-6">
                  <div className="sm:col-span-2">
                    <Input
                      aria-label="SKU"
                      placeholder="SKU otomatis"
                      value={v.sku}
                      onChange={(e) =>
                        ubahVarian(i, { sku: e.target.value, skuManual: true })
                      }
                    />
                    {galatField.sku && <span role="alert" className="galat-dasbor">{galatField.sku}</span>}
                  </div>
                  <select
                    aria-label="Warna"
                    className="input-dasbor"
                    value={v.warna}
                    onChange={(e) => ubahVarian(i, { warna: e.target.value as VarianAdmin["warna"] })}
                  >
                    {WARNA.map((w) => (
                      <option key={w} value={w}>{w}</option>
                    ))}
                  </select>
                  <select
                    aria-label="Ukuran"
                    className="input-dasbor"
                    value={v.ukuran}
                    onChange={(e) => ubahVarian(i, { ukuran: e.target.value as VarianAdmin["ukuran"] })}
                  >
                    {UKURAN.map((u) => (
                      <option key={u} value={u}>{u}</option>
                    ))}
                  </select>
                  <Input
                    aria-label="Harga beli"
                    type="number"
                    min={0}
                    placeholder="Harga beli"
                    value={v.harga_beli}
                    onChange={(e) => ubahVarian(i, { harga_beli: e.target.value })}
                  />
                  <div className="flex items-center justify-between gap-2">
                    <label className="flex items-center gap-1 text-[11px]">
                      <input
                        type="checkbox"
                        checked={v.aktif}
                        onChange={(e) => ubahVarian(i, { aktif: e.target.checked })}
                      />
                      Aktif
                    </label>
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      className="h-7 px-2 text-[11px]"
                      onClick={() => setVarian((rows) => rows.filter((_, j) => j !== i))}
                    >
                      Hapus
                    </Button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>

        <section aria-labelledby="judul-foto-form">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 id="judul-foto-form" className="font-sans text-[12.5px] font-semibold">
              Foto produk
            </h3>
            <span className="text-[11px] text-dash-text-muted">
              {totalFoto} dari {MAKS_FOTO} foto
            </span>
          </div>
          <p className="mt-1 text-[11px] text-dash-text-muted">
            JPG, PNG, atau WebP · maksimal 5 MB per file. Foto utama tampil sebagai
            thumbnail produk.
          </p>

          {totalFoto > 0 && (
            <div className="mt-2 flex flex-wrap gap-2">
              {foto.map((f, i) => (
                <div key={f.id} className="w-28 rounded-md border border-dash-border p-1">
                  {f.url ? (
                    <img
                      src={f.url}
                      alt={f.alt || "Foto produk"}
                      className="h-20 w-full object-cover"
                    />
                  ) : (
                    <div className="flex h-20 items-center justify-center text-[10px] text-dash-text-muted">
                      Tanpa gambar
                    </div>
                  )}
                  <div className="mt-1 flex flex-wrap items-center justify-between gap-1 text-[10px]">
                    {i === 0 && utamaBaru === null ? (
                      <span className="lencana lencana-utama">Utama</span>
                    ) : (
                      <button
                        type="button"
                        className="text-dash-text-muted underline"
                        onClick={() => jadikanUtamaLama(f.id)}
                        disabled={proses}
                      >
                        Jadikan utama
                      </button>
                    )}
                    <button
                      type="button"
                      className="text-dash-text-muted underline"
                      onClick={() => hapusFoto(f.id)}
                      disabled={proses}
                    >
                      Hapus
                    </button>
                  </div>
                </div>
              ))}
              {unggahan.map((u, i) => (
                <div key={u.url} className="w-28 rounded-md border border-dash-border p-1">
                  <img
                    src={u.url}
                    alt={`Pratinjau ${u.file.name}`}
                    className="h-20 w-full object-cover"
                  />
                  <div className="mt-1 flex flex-wrap items-center justify-between gap-1 text-[10px]">
                    {i === indeksUtamaBaru ? (
                      <span className="lencana lencana-utama">Utama</span>
                    ) : (
                      <button
                        type="button"
                        className="text-dash-text-muted underline"
                        onClick={() => setUtamaBaru(i)}
                        disabled={proses}
                      >
                        Jadikan utama
                      </button>
                    )}
                    <button
                      type="button"
                      className="text-dash-text-muted underline"
                      onClick={() => hapusUnggahan(i)}
                      disabled={proses}
                    >
                      Hapus
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}

          <div className="mt-2">
            <Button asChild variant="outline" size="sm">
              <label htmlFor="foto-input" className="cursor-pointer">
                Tambah foto
              </label>
            </Button>
            <input
              id="foto-input"
              type="file"
              accept="image/jpeg,image/png,image/webp"
              multiple
              aria-label="Pilih foto"
              className="sr-only"
              onChange={pilihBerkas}
            />
          </div>
          {unggahan.length > 0 && (
            <p role="status" className="mt-1 text-[11px] text-dash-text-muted">
              {unggahan.length} foto dipilih, menunggu disimpan.
            </p>
          )}
          {galatBerkas && <ErrorState pesan={galatBerkas} />}
        </section>

        {galatUmum && <ErrorState pesan={galatUmum} />}
        {Object.entries(galatField)
          .filter(([k]) =>
            !["sku", "varian", "nama", "slug", "harga", "berat_gram"].includes(k),
          )
          .map(([k, v]) => (
            <p key={k} role="alert" className="galat-dasbor">{k}: {v}</p>
          ))}

        <div className="flex justify-end gap-2 border-t border-dash-border pt-3">
          <Button type="button" variant="outline" onClick={onTutup}>
            Batal
          </Button>
          <Button type="submit" disabled={proses}>
            {proses ? "Menyimpan..." : "Simpan produk"}
          </Button>
        </div>
        {produk && (
          <p className="text-right text-[10.5px] text-dash-text-muted">
            Harga jual produk: {rupiah(produk.harga)}
          </p>
        )}
      </form>
    </ModalDasbor>
  );
}
