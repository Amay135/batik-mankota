"use client";

import { createPortal } from "react-dom";
import { useEffect, useState, type FormEvent } from "react";

import { ApiError, galatPerField } from "@/lib/api";
import { buatPelanggan, cariPelanggan, pesanGalatKasir } from "@/lib/kasir";
import type { Pelanggan } from "@/types/skema";

type Props = {
  terpilih: Pelanggan | null;
  onPilih: (pelanggan: Pelanggan | null) => void;
  onClose: () => void;
};

const fieldCls =
  "h-9 w-full rounded-md border border-[#e8dfcf] bg-white px-2.5 text-[11px] text-[#2b2420] outline-none focus:border-[#6b2430]";

export default function PilihPelanggan({ terpilih, onPilih, onClose }: Props) {
  const [cari, setCari] = useState("");
  const [hasil, setHasil] = useState<Pelanggan[]>([]);
  const [memuat, setMemuat] = useState(true);
  const [galat, setGalat] = useState("");
  const [formBaru, setFormBaru] = useState(false);
  const [nama, setNama] = useState("");
  const [telepon, setTelepon] = useState("");
  const [email, setEmail] = useState("");
  const [alamat, setAlamat] = useState("");
  const [galatField, setGalatField] = useState<Record<string, string>>({});
  const [galatSimpan, setGalatSimpan] = useState("");
  const [menyimpan, setMenyimpan] = useState(false);

  useEffect(() => {
    function tekan(e: KeyboardEvent) {
      if (e.key === "Escape") onClose();
    }
    window.addEventListener("keydown", tekan);
    return () => window.removeEventListener("keydown", tekan);
  }, [onClose]);

  useEffect(() => {
    let aktif = true;
    const timer = setTimeout(async () => {
      setMemuat(true);
      setGalat("");
      try {
        const rows = await cariPelanggan(cari.trim());
        if (aktif) setHasil(rows);
      } catch (err) {
        if (aktif) setGalat(pesanGalatKasir(err, "Gagal mencari pelanggan."));
      } finally {
        if (aktif) setMemuat(false);
      }
    }, 250);
    return () => {
      aktif = false;
      clearTimeout(timer);
    };
  }, [cari]);

  async function simpanBaru(e: FormEvent) {
    e.preventDefault();
    if (menyimpan) return;
    if (!nama.trim()) {
      setGalatField({ nama: "Nama pelanggan wajib diisi." });
      return;
    }
    setMenyimpan(true);
    setGalatSimpan("");
    setGalatField({});
    try {
      const baru = await buatPelanggan({
        nama: nama.trim(),
        telepon: telepon.trim(),
        email: email.trim(),
        alamat: alamat.trim(),
      });
      onPilih(baru);
      onClose();
    } catch (err) {
      if (err instanceof ApiError) {
        const perField = galatPerField(err);
        setGalatField(perField);
        if (!Object.keys(perField).length) {
          setGalatSimpan(pesanGalatKasir(err, "Gagal menyimpan pelanggan."));
        }
      } else {
        setGalatSimpan("Gagal menyimpan pelanggan.");
      }
    } finally {
      setMenyimpan(false);
    }
  }

  return createPortal(
    <div
      className="fixed inset-0 z-50 grid place-items-center bg-black/45 p-4"
      onClick={onClose}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-label="Pilih pelanggan"
        className="max-h-[90vh] w-full max-w-[420px] overflow-y-auto rounded-xl border border-[#e8dfcf] bg-white p-5 text-[#2b2420]"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="mb-3 flex items-center justify-between">
          <h2 className="text-[15px] font-semibold">Pilih pelanggan</h2>
          <button
            type="button"
            onClick={onClose}
            aria-label="Tutup"
            className="cursor-pointer border-0 bg-transparent text-lg leading-none text-[#8a7f73]"
          >
            ×
          </button>
        </div>

        {!formBaru ? (
          <>
            <label className="mb-1 block text-[10px] text-[#8a7f73]" htmlFor="cari-pelanggan">
              Cari nama, nomor telepon, atau email
            </label>
            <input
              id="cari-pelanggan"
              autoFocus
              className={fieldCls}
              value={cari}
              onChange={(e) => setCari(e.target.value)}
              placeholder="Mis. Rina atau 0812..."
            />

            <button
              type="button"
              onClick={() => {
                onPilih(null);
                onClose();
              }}
              className={`mt-2 flex w-full cursor-pointer items-center justify-between rounded-md border px-3 py-2 text-left text-[11px] ${
                terpilih === null
                  ? "border-[#6b2430] bg-[#f7efe6] font-semibold text-[#6b2430]"
                  : "border-[#e8dfcf] bg-white"
              }`}
            >
              <span>Pelanggan umum (pembelian tamu)</span>
              {terpilih === null && <span>✓</span>}
            </button>

            <div className="mt-3 max-h-[240px] overflow-y-auto rounded-md border border-[#e8dfcf]">
              {memuat ? (
                <p role="status" className="p-3 text-[11px] text-[#8a7f73]">
                  Mencari pelanggan...
                </p>
              ) : galat ? (
                <p role="alert" className="p-3 text-[11px] text-[#6b2430]">
                  {galat}
                </p>
              ) : hasil.length === 0 ? (
                <p className="p-3 text-[11px] text-[#8a7f73]">
                  Pelanggan tidak ditemukan. Daftarkan pelanggan baru di bawah.
                </p>
              ) : (
                hasil.map((p) => (
                  <button
                    key={p.id}
                    type="button"
                    onClick={() => {
                      onPilih(p);
                      onClose();
                    }}
                    className={`flex w-full cursor-pointer items-center justify-between gap-2 border-b border-[#e8dfcf] px-3 py-2 text-left text-[11px] last:border-b-0 hover:bg-[#faf6ee] ${
                      terpilih?.id === p.id ? "bg-[#f7efe6]" : ""
                    }`}
                  >
                    <span className="min-w-0">
                      <span className="block truncate font-semibold">{p.nama}</span>
                      <span className="block truncate text-[10px] text-[#8a7f73]">
                        {p.telepon || "Tanpa telepon"}
                        {p.email ? ` · ${p.email}` : ""}
                      </span>
                    </span>
                    {terpilih?.id === p.id && <span className="text-[#6b2430]">✓</span>}
                  </button>
                ))
              )}
            </div>

            <button
              type="button"
              onClick={() => {
                setFormBaru(true);
                setGalatSimpan("");
                setGalatField({});
              }}
              className="mt-3 w-full cursor-pointer rounded-md border border-[#6b2430] bg-white px-3 py-2 text-[11px] font-semibold text-[#6b2430]"
            >
              + Tambah pelanggan baru
            </button>
          </>
        ) : (
          <form onSubmit={simpanBaru} noValidate>
            <div className="space-y-2.5">
              <div>
                <label htmlFor="pelanggan-nama" className="mb-1 block text-[10px] text-[#8a7f73]">
                  Nama pelanggan *
                </label>
                <input
                  id="pelanggan-nama"
                  autoFocus
                  className={fieldCls}
                  value={nama}
                  maxLength={120}
                  onChange={(e) => setNama(e.target.value)}
                />
                {galatField.nama && (
                  <p role="alert" className="mt-1 text-[10px] text-[#6b2430]">
                    {galatField.nama}
                  </p>
                )}
              </div>
              <div>
                <label htmlFor="pelanggan-telepon" className="mb-1 block text-[10px] text-[#8a7f73]">
                  Nomor telepon
                </label>
                <input
                  id="pelanggan-telepon"
                  inputMode="tel"
                  className={fieldCls}
                  value={telepon}
                  maxLength={20}
                  onChange={(e) => setTelepon(e.target.value)}
                />
                {(galatField.telepon ?? galatField.telepon_field) && (
                  <p role="alert" className="mt-1 text-[10px] text-[#6b2430]">
                    {galatField.telepon ?? galatField.telepon_field}
                  </p>
                )}
              </div>
              <div>
                <label htmlFor="pelanggan-email" className="mb-1 block text-[10px] text-[#8a7f73]">
                  Email
                </label>
                <input
                  id="pelanggan-email"
                  type="email"
                  className={fieldCls}
                  value={email}
                  maxLength={254}
                  onChange={(e) => setEmail(e.target.value)}
                />
                {galatField.email && (
                  <p role="alert" className="mt-1 text-[10px] text-[#6b2430]">
                    {galatField.email}
                  </p>
                )}
              </div>
              <div>
                <label htmlFor="pelanggan-alamat" className="mb-1 block text-[10px] text-[#8a7f73]">
                  Alamat
                </label>
                <textarea
                  id="pelanggan-alamat"
                  className="min-h-[58px] w-full rounded-md border border-[#e8dfcf] bg-white px-2.5 py-2 text-[11px] text-[#2b2420] outline-none focus:border-[#6b2430]"
                  value={alamat}
                  onChange={(e) => setAlamat(e.target.value)}
                />
              </div>
            </div>
            {galatSimpan && (
              <p role="alert" className="mt-2 text-[10px] text-[#6b2430]">
                {galatSimpan}
              </p>
            )}
            <div className="mt-4 grid grid-cols-2 gap-2">
              <button
                type="button"
                className="h-9 cursor-pointer rounded-md border border-[#e8dfcf] bg-white text-[11px]"
                onClick={() => setFormBaru(false)}
                disabled={menyimpan}
              >
                Kembali
              </button>
              <button
                type="submit"
                disabled={menyimpan}
                className="h-9 cursor-pointer rounded-md border-0 bg-[#6b2430] text-[11px] font-semibold text-white disabled:cursor-wait disabled:opacity-60"
              >
                {menyimpan ? "Menyimpan..." : "Simpan & pilih"}
              </button>
            </div>
          </form>
        )}
      </div>
    </div>,
    document.body,
  );
}
