"use client";

import { MapPin, Pencil, Plus, Star, Trash2 } from "lucide-react";
import { useCallback, useEffect, useState } from "react";

import { ApiError, api, galatPerField } from "@/lib/api";
import type { AlamatTersimpan, Pengguna } from "@/types/skema";

import { ALAMAT_KOSONG, IsianAlamatForm, type IsianAlamat } from "./form-alamat";
import { Medan } from "./medan";

const kartu = "rounded-md border border-garis bg-white p-[18px]";
const judul = "font-sans text-[13px] font-semibold";

function DataDiri({ awal }: { awal: Pengguna }) {
  const [f, setF] = useState({ nama_lengkap: awal.nama_lengkap, whatsapp: awal.whatsapp, email: awal.email });
  const [galat, setGalat] = useState<Record<string, string>>({});
  const [pesan, setPesan] = useState("");
  const [simpan, setSimpan] = useState(false);

  async function kirim(e: React.FormEvent) {
    e.preventDefault();
    setSimpan(true); setGalat({}); setPesan("");
    try {
      await api<Pengguna>("/auth/profil/", { method: "PATCH", body: f });
      setPesan("Profil tersimpan.");
    } catch (err) {
      setGalat(galatPerField(err));
      if (!(err instanceof ApiError)) setPesan("Terjadi kesalahan.");
    } finally { setSimpan(false); }
  }

  const set = (k: keyof typeof f) => (e: React.ChangeEvent<HTMLInputElement>) => setF((s) => ({ ...s, [k]: e.target.value }));
  return (
    <section className={kartu} aria-label="Data diri">
      <h2 className={judul + " mb-3"}>Data diri</h2>
      <form onSubmit={kirim} className="space-y-3">
        <div className="grid grid-cols-2 gap-3">
          <Medan label="Nama lengkap" galat={galat.nama_lengkap}><input className="input-mk" value={f.nama_lengkap} onChange={set("nama_lengkap")} autoComplete="name" /></Medan>
          <Medan label="Nomor WhatsApp" galat={galat.whatsapp}><input className="input-mk" value={f.whatsapp} onChange={set("whatsapp")} inputMode="tel" autoComplete="tel" /></Medan>
        </div>
        <Medan label="Email" galat={galat.email}><input className="input-mk" type="email" value={f.email} onChange={set("email")} autoComplete="email" /></Medan>
        <div className="flex items-center gap-3">
          <button className="tombol-marun" disabled={simpan}>{simpan ? "Menyimpan..." : "Simpan profil"}</button>
          {pesan && <span role="status" className="text-[11px] text-tinta-lembut">{pesan}</span>}
        </div>
      </form>
    </section>
  );
}

type Form = { id: number | null; label: string; utama: boolean; isian: IsianAlamat };
const FORM_KOSONG: Form = { id: null, label: "", utama: false, isian: ALAMAT_KOSONG };

function Alamat() {
  const [daftar, setDaftar] = useState<AlamatTersimpan[] | null>(null);
  const [form, setForm] = useState<Form | null>(null);
  const [galat, setGalat] = useState<Record<string, string>>({});
  const [galatUmum, setGalatUmum] = useState("");
  const [simpan, setSimpan] = useState(false);

  const muat = useCallback(async () => {
    try { setDaftar(await api<AlamatTersimpan[]>("/auth/alamat/")); }
    catch { setDaftar([]); setGalatUmum("Gagal memuat alamat."); }
  }, []);
  useEffect(() => { void muat(); }, [muat]);

  const tutup = () => { setForm(null); setGalat({}); setGalatUmum(""); };

  async function kirim(e: React.FormEvent) {
    e.preventDefault();
    if (!form) return;
    setSimpan(true); setGalat({}); setGalatUmum("");
    const body = { label: form.label, utama: form.utama, ...form.isian };
    try {
      if (form.id) await api(`/auth/alamat/${form.id}/`, { method: "PATCH", body });
      else await api("/auth/alamat/", { method: "POST", body });
      await muat(); tutup();
    } catch (err) {
      setGalat(galatPerField(err));
      setGalatUmum(err instanceof ApiError && typeof err.data.detail === "string" ? err.data.detail : "");
    } finally { setSimpan(false); }
  }

  async function aksi(fn: () => Promise<unknown>) {
    setGalatUmum("");
    try { await fn(); await muat(); } catch (err) { setGalatUmum(err instanceof ApiError ? err.message : "Terjadi kesalahan."); }
  }

  const ubah = (a: AlamatTersimpan) => setForm({
    id: a.id, label: a.label, utama: a.utama ?? false,
    isian: { nama_penerima: a.nama_penerima, whatsapp: a.whatsapp, alamat: a.alamat, provinsi: a.provinsi, kota: a.kota, kecamatan: a.kecamatan, kode_pos: a.kode_pos },
  });

  return (
    <section className={kartu} aria-label="Alamat tersimpan">
      <div className="mb-3 flex items-center justify-between">
        <h2 className={judul}>Alamat tersimpan</h2>
        {!form && <button onClick={() => setForm(FORM_KOSONG)} className="flex items-center gap-1 text-[11.5px] font-medium hover:text-marun"><Plus size={13} /> Tambah alamat</button>}
      </div>

      {daftar === null && <p className="text-[11.5px] text-tinta-lembut">Memuat...</p>}
      {daftar?.length === 0 && !form && <p className="text-[11.5px] text-tinta-lembut">Belum ada alamat tersimpan. Tambahkan agar checkout lebih cepat.</p>}

      <ul className="space-y-2.5">
        {daftar?.map((a) => (
          <li key={a.id} className="flex items-start gap-3 rounded-md border border-garis px-3.5 py-3">
            <MapPin size={15} className="mt-0.5 shrink-0 text-marun" />
            <div className="min-w-0 flex-1 text-[11.5px]">
              <p className="font-semibold">{a.label}{a.utama && <span className="ml-2 rounded-full bg-krem px-2 py-0.5 text-[10px] font-medium text-marun">Utama</span>}</p>
              <p className="mt-0.5 text-tinta-lembut">{a.nama_penerima} · {a.whatsapp}</p>
              <p className="text-tinta-lembut">{a.alamat}, {a.kecamatan}, {a.kota}, {a.provinsi} {a.kode_pos}</p>
            </div>
            <div className="flex shrink-0 items-center gap-3 text-tinta-lembut">
              {!a.utama && <button title="Jadikan utama" aria-label={`Jadikan ${a.label} alamat utama`} onClick={() => aksi(() => api(`/auth/alamat/${a.id}/`, { method: "PATCH", body: { utama: true } }))} className="hover:text-marun"><Star size={14} /></button>}
              <button title="Ubah" aria-label={`Ubah ${a.label}`} onClick={() => ubah(a)} className="hover:text-marun"><Pencil size={14} /></button>
              <button title="Hapus" aria-label={`Hapus ${a.label}`} onClick={() => { if (confirm(`Hapus alamat "${a.label}"?`)) void aksi(() => api(`/auth/alamat/${a.id}/`, { method: "DELETE" })); }} className="hover:text-marun"><Trash2 size={14} /></button>
            </div>
          </li>
        ))}
      </ul>

      {form && (
        <form onSubmit={kirim} className="mt-4 space-y-3 border-t border-garis pt-4">
          <p className="text-[12px] font-semibold">{form.id ? "Ubah alamat" : "Alamat baru"}</p>
          <Medan label="Label (mis. Rumah, Kantor)" galat={galat.label}>
            <input className="input-mk" value={form.label} maxLength={40} onChange={(e) => setForm({ ...form, label: e.target.value })} />
          </Medan>
          <IsianAlamatForm nilai={form.isian} ubah={(isian) => setForm({ ...form, isian })} galat={galat} />
          <label className="flex items-center gap-2 text-[11.5px]">
            <input type="checkbox" checked={form.utama} onChange={(e) => setForm({ ...form, utama: e.target.checked })} /> Jadikan alamat utama
          </label>
          {galatUmum && <p role="alert" className="text-[11px] text-marun">{galatUmum}</p>}
          <div className="flex gap-2">
            <button className="tombol-marun" disabled={simpan}>{simpan ? "Menyimpan..." : "Simpan alamat"}</button>
            <button type="button" className="tombol-putih" onClick={tutup}>Batal</button>
          </div>
        </form>
      )}
      {!form && galatUmum && <p role="alert" className="mt-3 text-[11px] text-marun">{galatUmum}</p>}
    </section>
  );
}

export function Profil({ pengguna }: { pengguna: Pengguna }) {
  return (
    <div className="wadah max-w-[820px] pb-20 pt-10">
      <p className="text-[10px] font-medium uppercase tracking-[0.14em] text-tinta-lembut">Akun saya</p>
      <h1 className="mt-3 text-[42px] leading-[1.05]">Profil &amp; alamat.</h1>
      <div className="mt-8 space-y-4">
        <DataDiri awal={pengguna} />
        <Alamat />
      </div>
    </div>
  );
}
