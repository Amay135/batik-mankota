"use client";

import { Lock, MapPin, Minus, PackageCheck, Plus, RefreshCw, ShieldCheck, Trash2, Truck } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";

import { SeniProduk } from "@/components/ui/seni-produk";
import { ApiError, api, galatPerField } from "@/lib/api";
import { NAMA_WARNA, rupiah } from "@/lib/format";
import { batasJumlah } from "@/lib/stok";
import { bukaSnap } from "@/lib/midtrans";
import type { Keranjang, Pengguna, Pesanan } from "@/types/pesanan";
import type { AlamatTersimpan, OpsiPengiriman, Snap } from "@/types/skema";

import { ALAMAT_KOSONG, IsianAlamatForm, type IsianAlamat } from "./form-alamat";
import { useInfoToko } from "./info-toko-konteks";
import { useKeranjang } from "./keranjang-konteks";
import { Medan } from "./medan";

const kartu = "rounded-md border border-garis bg-white p-[18px]";
const judulKartu = "text-[13px] font-semibold";

export function Checkout({ pengguna }: { pengguna: Pengguna }) {
  const router = useRouter();
  const toko = useInfoToko();
  const { keranjang, muat, ubahJumlah, hapus, pakaiVoucher, lepasVoucher, segarkan, setKeranjang } = useKeranjang();

  const [tersimpan, setTersimpan] = useState<AlamatTersimpan[] | null>(null);
  const [pilih, setPilih] = useState<number | "baru">("baru");
  const [isian, setIsian] = useState<IsianAlamat>({
    ...ALAMAT_KOSONG, nama_penerima: pengguna.nama_lengkap ?? "", whatsapp: pengguna.whatsapp ?? "",
  });
  const [email, setEmail] = useState(pengguna.email);
  const [simpanAlamat, setSimpanAlamat] = useState(true);
  const [kodeVoucher, setKodeVoucher] = useState("");
  const [galatVoucher, setGalatVoucher] = useState("");
  const [galat, setGalat] = useState<Record<string, string>>({});
  const [galatUmum, setGalatUmum] = useState("");
  const [kirim, setKirim] = useState(false);
  // Idempotency-Key dipakai ulang hanya untuk payload yang sama, jadi retry setelah timeout
  // mengembalikan pesanan yang sama, sedangkan isian yang diubah mendapat kunci baru.
  const kunciRef = useRef<{ payload: string; key: string } | null>(null);

  // Muat alamat tersimpan; pilih yang utama (atau yang pertama) otomatis.
  useEffect(() => {
    let batal = false;
    api<AlamatTersimpan[]>("/auth/alamat/").then((d) => {
      if (batal) return;
      setTersimpan(d);
      if (d.length) setPilih((d.find((a) => a.utama) ?? d[0]).id);
    }).catch(() => { if (!batal) setTersimpan([]); });
    return () => { batal = true; };
  }, []);

  const dipilih = pilih === "baru" ? null : tersimpan?.find((a) => a.id === pilih) ?? null;
  const kodePos = dipilih ? dipilih.kode_pos : isian.kode_pos;
  const kodePosValid = /^\d{5}$/.test(kodePos);

  // Opsi kurir dari Biteship untuk kode pos tujuan. Harga akhir tetap dihitung ulang server saat pesanan dibuat.
  const [opsi, setOpsi] = useState<OpsiPengiriman[] | null>(null);
  const [galatOpsi, setGalatOpsi] = useState("");
  const [kurirPilihan, setKurirPilihan] = useState("");
  const tujuanKeranjang = keranjang?.tujuan;

  async function pilihKurir(o: OpsiPengiriman) {
    setKurirPilihan(`${o.kurir_kode}|${o.layanan_kode}`);
    try {
      setKeranjang(await api<Keranjang>("/keranjang/tujuan/", {
        method: "PUT", body: { kode_pos: kodePos, kurir_kode: o.kurir_kode, layanan_kode: o.layanan_kode },
      }));
    } catch { /* pratinjau saja; checkout menghitung ulang */ }
  }

  useEffect(() => {
    setOpsi(null); setGalatOpsi(""); setKurirPilihan("");
    if (!kodePosValid || tersimpan === null) return;
    let batal = false;
    api<OpsiPengiriman[]>(`/ongkir/opsi/?kode_pos=${kodePos}`)
      .then(async (d) => {
        if (batal) return;
        setOpsi(d);
        if (!d.length) { setGalatOpsi("Tidak ada kurir yang melayani kode pos ini."); return; }
        const t = tujuanKeranjang;
        const lama = t && t.kode_pos === kodePos ? d.find((o) => o.kurir_kode === t.kurir_kode && o.layanan_kode === t.layanan_kode) : undefined;
        const termurah = [...d].sort((x, y) => x.harga - y.harga)[0];
        await pilihKurir(lama ?? termurah);
      })
      .catch((e) => { if (!batal) setGalatOpsi(e instanceof ApiError ? e.message : "Ongkos kirim belum bisa dihitung."); });
    return () => { batal = true; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [kodePos, kodePosValid, tersimpan]);

  async function aksi(fn: () => Promise<unknown>) {
    setGalatUmum("");
    try { await fn(); } catch (e) { setGalatUmum(e instanceof ApiError ? e.message : "Terjadi kesalahan."); }
  }

  async function voucher() {
    setGalatVoucher("");
    if (!kodeVoucher.trim()) return;
    try { await pakaiVoucher(kodeVoucher.trim()); setKodeVoucher(""); }
    catch (e) { setGalatVoucher(e instanceof ApiError ? e.message : "Voucher gagal dipakai."); }
  }

  async function buatPesanan() {
    setGalat({}); setGalatUmum("");
    if (r?.status_ongkir !== "ok") {
      setGalatUmum("Pilih kurir pengiriman terlebih dahulu.");
      return;
    }
    const a = dipilih ?? isian;
    const [kurir_kode, layanan_kode] = kurirPilihan.split("|");
    const body = {
      nama_lengkap: a.nama_penerima, whatsapp: a.whatsapp, email, alamat: a.alamat,
      provinsi: a.provinsi, kota: a.kota, kecamatan: a.kecamatan, kode_pos: a.kode_pos,
      kurir_kode, layanan_kode,
    };
    const sidik = JSON.stringify(body);
    if (!kunciRef.current || kunciRef.current.payload !== sidik) {
      kunciRef.current = { payload: sidik, key: crypto.randomUUID() };
    }
    setKirim(true);
    let nomor: string;
    try {
      const p = await api<Pesanan>("/pesanan/", {
        method: "POST",
        body,
        headers: { "Idempotency-Key": kunciRef.current.key },
      });
      nomor = p.nomor;
    } catch (e) {
      setGalat(galatPerField(e));
      if (e instanceof ApiError && typeof e.data.detail === "string") setGalatUmum(e.data.detail);
      else if (e instanceof ApiError && typeof e.data.message === "string") setGalatUmum(e.data.message);
      else if (e instanceof ApiError && Object.keys(galatPerField(e)).length) setGalatUmum("Periksa kembali isian yang ditandai.");
      else setGalatUmum("Terjadi kesalahan.");
      setKirim(false);
      return;
    }
    // Pesanan sudah tercatat (stok terpotong); apa pun yang terjadi sesudahnya, arahkan ke halaman pesanan.
    if (!dipilih && simpanAlamat) {
      await api("/auth/alamat/", { method: "POST", body: { label: "Alamat checkout", ...isian } }).catch(() => {});
    }
    await segarkan(); // keranjang sudah dikosongkan server; segarkan badge header
    try {
      const snap = await api<Snap>(`/pembayaran/${nomor}/snap/`, { method: "POST" });
      await bukaSnap(snap);
    } catch {
      // Gagal membuka Snap: pelanggan bisa menekan "Lanjutkan pembayaran" di halaman pesanan.
    }
    router.push(`/pesanan/${nomor}?cek=1`);
  }

  if (muat) return <div className="wadah py-32 text-center text-[12px] text-tinta-lembut">Memuat keranjang...</div>;

  const item = keranjang?.item ?? [];
  const r = keranjang?.ringkasan;

  if (!item.length || !r) {
    return (
      <div className="wadah py-32 text-center">
        <h1 className="text-[38px]">Keranjang Anda masih kosong.</h1>
        <p className="mt-2 text-[12px] text-tinta-lembut">Temukan batik yang bercerita untuk Anda.</p>
        <Link href="/koleksi" className="tombol-marun mt-6">Lihat koleksi</Link>
      </div>
    );
  }

  return (
    <div className="wadah pb-16 pt-6">
      <nav className="text-[10.5px] text-tinta-lembut" aria-label="Breadcrumb">
        <Link href="/koleksi" className="hover:text-marun">Beranda</Link><span className="mx-1.5">/</span>
        <span>Keranjang &amp; Checkout</span>
      </nav>

      <div className="mb-6 mt-4 flex items-end justify-between">
        <h1 className="text-[42px] leading-[1.05] tracking-tight">Selangkah lagi, jadi milik Anda.</h1>
        <ol className="flex items-center gap-5 pb-2 text-[11px]">
          {["Keranjang", "Pengiriman", "Pembayaran"].map((l, i) => (
            <li key={l} className="flex items-center gap-1.5">
              <span className={`flex h-[18px] w-[18px] items-center justify-center rounded-full text-[10px] ${i === 0 ? "bg-marun text-krem" : "border border-garis text-tinta-lembut"}`}>{i + 1}</span>
              <span className={i === 0 ? "text-tinta" : "text-tinta-lembut"}>{l}</span>
            </li>
          ))}
        </ol>
      </div>

      <div className="grid grid-cols-[1fr_322px] items-start gap-6">
        <div className="space-y-4">
          {/* Keranjang */}
          <section className={kartu} aria-label="Keranjang Anda">
            <div className="mb-3 flex items-center justify-between">
              <h2 className={judulKartu + " font-sans"}>Keranjang Anda</h2>
              <span className="text-[10.5px] text-tinta-lembut">{r.jumlah_produk} produk</span>
            </div>
            <ul className="divide-y divide-garis">
              {item.map((it) => (
                <li key={it.id} className="flex items-center gap-3 py-3 first:pt-0 last:pb-0">
                  <Link href={`/produk/${it.produk.slug}`} className="h-[54px] w-[44px] shrink-0 overflow-hidden rounded-[3px]">
                    <SeniProduk motif={it.produk.motif} bentuk={it.produk.bentuk} warna={it.varian.warna} foto={it.produk.foto_utama} />
                  </Link>
                  <div className="min-w-0 flex-1">
                    <Link href={`/produk/${it.produk.slug}`} className="block truncate text-[12.5px] font-semibold hover:text-marun">{it.produk.nama}</Link>
                    <p className="mt-0.5 text-[10.5px] text-tinta-lembut">
                      {NAMA_WARNA[it.varian.warna]}{it.varian.ukuran !== "ALL" && ` / ${it.varian.ukuran}`} · SKU: {it.varian.sku}
                    </p>
                    <p className="mt-0.5 text-[11px] font-medium">{rupiah(it.harga)}</p>
                  </div>
                  <div className="flex h-7 items-center gap-2 rounded border border-garis px-1.5">
                    <button aria-label="Kurangi" disabled={it.jumlah <= 1} onClick={() => aksi(() => ubahJumlah(it.id, it.jumlah - 1))} className="disabled:opacity-30"><Minus size={11} /></button>
                    <span className="w-3 text-center text-[11px]">{it.jumlah}</span>
                    <button aria-label="Tambah" disabled={it.jumlah >= batasJumlah(it.varian)} onClick={() => aksi(() => ubahJumlah(it.id, it.jumlah + 1))} className="disabled:opacity-30"><Plus size={11} /></button>
                  </div>
                  <p className="w-[78px] text-right text-[12px] font-semibold">{rupiah(it.subtotal)}</p>
                  <button aria-label={`Hapus ${it.produk.nama}`} onClick={() => aksi(() => hapus(it.id))} className="text-tinta-lembut hover:text-marun"><Trash2 size={13} /></button>
                </li>
              ))}
            </ul>
          </section>

          {/* Alamat */}
          <section className={kartu}>
            <div className="mb-3 flex items-center justify-between">
              <h2 className={judulKartu + " font-sans"}>1. Alamat &amp; Pengiriman</h2>
              <span className="text-[10.5px] text-tinta-lembut">Masuk sebagai {pengguna.email}</span>
            </div>

            {!!tersimpan?.length && (
              <ul className="mb-3 space-y-2" role="radiogroup" aria-label="Alamat tersimpan">
                {tersimpan.map((a) => (
                  <li key={a.id}>
                    <label className={`flex cursor-pointer items-start gap-3 rounded-md border px-3.5 py-3 text-[11.5px] ${pilih === a.id ? "border-tinta/70 bg-krem" : "border-garis bg-white hover:border-marun"}`}>
                      <input type="radio" name="alamat" className="bulat mt-1" checked={pilih === a.id} onChange={() => setPilih(a.id)} />
                      <MapPin size={14} className="mt-0.5 shrink-0 text-marun" />
                      <span className="min-w-0 flex-1">
                        <b>{a.label}</b>{a.utama && <span className="ml-2 text-[10px] text-marun">Utama</span>}<br />
                        <span className="text-tinta-lembut">{a.nama_penerima} · {a.whatsapp}<br />{a.alamat}, {a.kecamatan}, {a.kota}, {a.provinsi} {a.kode_pos}</span>
                      </span>
                    </label>
                  </li>
                ))}
                <li>
                  <label className={`flex cursor-pointer items-center gap-3 rounded-md border px-3.5 py-3 text-[11.5px] ${pilih === "baru" ? "border-tinta/70 bg-krem" : "border-garis bg-white hover:border-marun"}`}>
                    <input type="radio" name="alamat" className="bulat" checked={pilih === "baru"} onChange={() => setPilih("baru")} />
                    <Plus size={13} /> Kirim ke alamat baru
                  </label>
                </li>
              </ul>
            )}

            {pilih === "baru" && (
              <>
                <IsianAlamatForm nilai={isian} ubah={setIsian} galat={galat} />
                <label className="mt-3 flex items-center gap-2 text-[11.5px]">
                  <input type="checkbox" checked={simpanAlamat} onChange={(e) => setSimpanAlamat(e.target.checked)} /> Simpan alamat ini untuk pesanan berikutnya
                </label>
              </>
            )}

            <div className="mt-3"><Medan label="Email untuk bukti pesanan" galat={galat.email}>
              <input className="input-mk" type="email" value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="email" />
            </Medan></div>

            <div className="mt-4" aria-live="polite">
              <p className="mb-2 flex items-center gap-2 text-[12px] font-semibold"><Truck size={15} className="text-marun" /> Pilih kurir</p>
              {!kodePosValid ? (
                <p className="rounded-md border border-garis bg-krem px-3.5 py-3 text-[11.5px] text-tinta-lembut">Isi kode pos 5 digit untuk melihat ongkos kirim.</p>
              ) : galatOpsi ? (
                <p className="rounded-md border border-marun bg-[#F6EAE3] px-3.5 py-3 text-[11.5px] text-marun">{galatOpsi}</p>
              ) : opsi === null ? (
                <p className="rounded-md border border-garis bg-krem px-3.5 py-3 text-[11.5px] text-tinta-lembut">Menghitung ongkos kirim...</p>
              ) : (
                <ul className="space-y-2" role="radiogroup" aria-label="Pilihan kurir">
                  {opsi.map((o) => {
                    const id = `${o.kurir_kode}|${o.layanan_kode}`;
                    return (
                      <li key={id}>
                        <label className={`flex cursor-pointer items-center gap-3 rounded-md border px-3.5 py-3 text-[11.5px] ${kurirPilihan === id ? "border-tinta/70 bg-krem" : "border-garis bg-white hover:border-marun"}`}>
                          <input type="radio" name="kurir" className="bulat" checked={kurirPilihan === id} onChange={() => pilihKurir(o)} />
                          <span className="flex-1"><b>{o.kurir_nama} {o.layanan_nama}</b>{o.estimasi && <span className="text-tinta-lembut"> · {o.estimasi}</span>}</span>
                          <span className="font-semibold">{rupiah(o.harga)}</span>
                        </label>
                      </li>
                    );
                  })}
                </ul>
              )}
              {r.status_ongkir === "ok" && r.promo_ongkir > 0 && (
                <p className="mt-2 text-[10.5px] text-tinta-lembut">Promo gratis ongkir berlaku: hemat {rupiah(r.promo_ongkir)}.</p>
              )}
            </div>
          </section>

          {/* Pembayaran */}
          <section className={kartu}>
            <div className="mb-3 flex items-center justify-between">
              <h2 className={judulKartu + " font-sans"}>2. Pembayaran</h2>
              <span className="text-[10.5px] text-tinta-lembut">Diproses oleh Midtrans</span>
            </div>
            <p className="text-[11.5px] leading-relaxed text-tinta-lembut">
              Setelah menekan tombol bayar, jendela pembayaran aman Midtrans akan terbuka. Pilih transfer bank (virtual account),
              QRIS, atau dompet digital di sana. Bayar dalam 24 jam; jika terputus, Anda bisa melanjutkan dari halaman pesanan.
            </p>
          </section>
        </div>

        {/* Ringkasan */}
        <aside className="sticky top-5 space-y-5">
          <section className={kartu} aria-label="Ringkasan Pesanan">
            <h2 className={judulKartu + " mb-3 font-sans"}>Ringkasan Pesanan</h2>
            {r.kode_voucher ? (
              <div className="flex h-9 items-center justify-between rounded-md border border-garis bg-krem px-3 text-[11.5px]">
                <span>Voucher <b>{r.kode_voucher}</b> terpasang</span>
                <button onClick={() => aksi(lepasVoucher)} className="text-tinta-lembut hover:text-marun">Lepas</button>
              </div>
            ) : (
              <div className="flex gap-2">
                <input value={kodeVoucher} onChange={(e) => setKodeVoucher(e.target.value)} onKeyDown={(e) => e.key === "Enter" && voucher()}
                  placeholder="Kode voucher" aria-label="Kode voucher" className="h-9 min-w-0 flex-1 rounded-md border border-garis bg-white px-3 text-[12px] focus:border-marun focus:outline-none" />
                <button onClick={voucher} className="h-9 rounded-md border border-garis bg-krem px-4 text-[12px] font-medium hover:border-marun">Pakai</button>
              </div>
            )}
            {galatVoucher && <p role="alert" className="mt-1.5 text-[10.5px] text-marun">{galatVoucher}</p>}
            {r.voucher_galat && <p className="mt-1.5 text-[10.5px] text-marun">{r.voucher_galat}</p>}

            <dl className="mt-4 space-y-2 border-t border-garis pt-4 text-[11.5px]">
              <div className="flex justify-between"><dt className="text-tinta-lembut">Subtotal ({r.jumlah_produk} produk)</dt><dd>{rupiah(r.subtotal)}</dd></div>
              <div className="flex justify-between"><dt className="text-tinta-lembut">Pengiriman</dt><dd>{r.status_ongkir === "ok" ? rupiah(r.ongkir) : "—"}</dd></div>
              {r.promo_ongkir > 0 && <div className="flex justify-between"><dt className="text-tinta-lembut">Promo gratis ongkir</dt><dd>−{rupiah(r.promo_ongkir)}</dd></div>}
              {r.diskon_voucher > 0 && <div className="flex justify-between"><dt className="text-tinta-lembut">Voucher</dt><dd>−{rupiah(r.diskon_voucher)}</dd></div>}
            </dl>
            <div className="mt-4 flex items-baseline justify-between border-t border-garis pt-4">
              <span className="text-[12px] font-semibold">Total Pembayaran</span>
              <span className="text-[20px] font-semibold tracking-tight">{rupiah(r.total)}</span>
            </div>
            <p className="mt-1 text-right text-[10px] text-tinta-lembut">Harga sudah termasuk PPN</p>

            <button onClick={buatPesanan} disabled={kirim || r.status_ongkir !== "ok"} className="tombol-marun mt-4 w-full">
              <Lock size={13} /> {kirim ? "Memproses..." : "Buat Pesanan & Bayar"}
            </button>
            {galatUmum && <p role="alert" className="mt-2 text-[11px] text-marun">{galatUmum}</p>}
            <p className="mt-3 text-center text-[10px] leading-relaxed text-tinta-lembut">
              Dengan melanjutkan, Anda menyetujui Syarat &amp; Ketentuan serta Kebijakan Privasi {toko.nama}.
            </p>
          </section>

          <section>
            <h3 className="text-[22px]">Kami di sini untuk Anda.</h3>
            <p className="mt-1.5 text-[11px] leading-relaxed text-tinta-lembut">Ada pertanyaan tentang pesanan? Hubungi kami sebelum melakukan pembayaran.</p>
            <a href={toko.waLink} target="_blank" rel="noreferrer" className="mt-2 inline-block text-[11px] font-medium hover:text-marun">WhatsApp {toko.wa} →</a>
          </section>

          <ul className="space-y-2.5 rounded-md border border-garis px-4 py-3.5 text-[11px] text-tinta-lembut">
            <li className="flex items-center gap-2.5"><ShieldCheck size={13} className="text-emas" /> Pembayaran aman</li>
            <li className="flex items-center gap-2.5"><PackageCheck size={13} className="text-emas" /> Diperiksa sebelum dikirim</li>
            <li className="flex items-center gap-2.5"><RefreshCw size={13} className="text-emas" /> Tukar ukuran dalam 7 hari</li>
          </ul>
        </aside>
      </div>
    </div>
  );
}
