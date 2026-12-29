"use client";

import { useEffect, useRef, useState } from "react";

import { angkaRupiah, usePembukuan } from "@/lib/pembukuan";
import { rupiah } from "@/lib/format";
import {
  METODE_BAYAR,
  buatKunciIdempotensi,
  kirimTransaksiPos,
  pesanGalatKasir,
  type BarisKeranjang,
  type MetodeBayarPos,
} from "@/lib/kasir";
import type { BuatTransaksiPos, Pelanggan } from "@/types/skema";

import { Chevron, PrinterIcon, UserIcon } from "./icons";
import ModalPembayaran from "./modal-pembayaran";
import ModalStruk from "./modal-struk";
import PilihPelanggan from "./pilih-pelanggan";

type Props = {
  cart: BarisKeranjang[];
  onChangeQty: (varianId: number, qty: number) => void;
  onRemove: (varianId: number) => void;
  onClear: () => void;
  /** Dipanggil setelah transaksi sukses atau gagal untuk memuat ulang harga/stok. */
  onSegarkan: () => void;
};

const labelCls = "mb-1 block text-[10px] text-[#8a7f73]";
const fieldCls =
  "h-[34px] w-full rounded-md border border-[#e8dfcf] bg-white px-2 text-[11px] text-[#2b2420]";

function labelMetode(nilai: MetodeBayarPos): string {
  return METODE_BAYAR.find((m) => m.nilai === nilai)?.label ?? nilai;
}

export default function PanelKeranjang({
  cart,
  onChangeQty,
  onRemove,
  onClear,
  onSegarkan,
}: Props) {
  const { aktif: shiftAktif, muatUlang } = usePembukuan();
  const [pelanggan, setPelanggan] = useState<Pelanggan | null>(null);
  const [pilihTerbuka, setPilihTerbuka] = useState(false);
  const [metode, setMetode] = useState<MetodeBayarPos>("tunai");
  const [cash, setCash] = useState(0);
  const [konfirmasi, setKonfirmasi] = useState(false);
  const [mengirim, setMengirim] = useState(false);
  const [galat, setGalat] = useState("");
  const [nomorStruk, setNomorStruk] = useState<string | null>(null);
  const sibukRef = useRef(false);
  // Kunci idempotensi dipakai ulang hanya bila payload identik (retry).
  const kunciRef = useRef<{ key: string; signature: string } | null>(null);

  const totalQty = cart.reduce((a, i) => a + i.qty, 0);
  const subtotal = cart.reduce((a, i) => a + i.harga * i.qty, 0);
  // Tampilan saja; angka resmi dihitung ulang backend dan dikembalikan di respons.
  const total = subtotal;
  const tunai = metode === "tunai";
  const kembalian = tunai ? Math.max(0, cash - total) : null;
  const cashKurang = tunai && cart.length > 0 && cash < total;
  const canPay = !!shiftAktif && cart.length > 0 && !cashKurang && !mengirim;

  function buatPayload(): BuatTransaksiPos {
    return {
      item: [...cart]
        .sort((a, b) => a.varianId - b.varianId)
        .map((i) => ({ varian_id: i.varianId, jumlah: i.qty })),
      metode_bayar: metode,
      uang_diterima: tunai ? cash : null,
      pelanggan_id: pelanggan?.id ?? null,
    };
  }

  async function kirim() {
    if (sibukRef.current || !shiftAktif || cart.length === 0) return;
    const payload = buatPayload();
    const signature = JSON.stringify(payload);
    if (!kunciRef.current || kunciRef.current.signature !== signature) {
      kunciRef.current = { key: buatKunciIdempotensi(), signature };
    }
    const kunci = kunciRef.current.key;
    sibukRef.current = true;
    setMengirim(true);
    setGalat("");
    try {
      const hasil = await kirimTransaksiPos(payload, kunci);
      kunciRef.current = null;
      setKonfirmasi(false);
      onClear();
      onSegarkan();
      void muatUlang();
      setNomorStruk(hasil.nomor);
    } catch (err) {
      setGalat(
        pesanGalatKasir(err, "Transaksi gagal disimpan. Periksa koneksi lalu coba lagi."),
      );
      // Stok/harga di server mungkin berubah; muat ulang katalog tanpa menghapus keranjang.
      onSegarkan();
    } finally {
      sibukRef.current = false;
      setMengirim(false);
    }
  }

  useEffect(() => {
    function tekan(e: KeyboardEvent) {
      if (e.key === "F4") {
        e.preventDefault();
        setPilihTerbuka(true);
      } else if (e.key === "F8" && canPay && !konfirmasi) {
        e.preventDefault();
        setGalat("");
        setKonfirmasi(true);
      }
    }
    window.addEventListener("keydown", tekan);
    return () => window.removeEventListener("keydown", tekan);
  }, [canPay, konfirmasi]);

  return (
    <aside className="rounded-[10px] border border-[#e8dfcf] bg-white p-4">
      <div className="mb-3 flex items-baseline justify-between">
        <h2 className="text-[13px] font-semibold">Keranjang Transaksi</h2>
        <span className="text-[9px] text-[#8a7f73]">
          {cart.length} produk · {totalQty} pcs
        </span>
      </div>

      <button
        type="button"
        onClick={() => setPilihTerbuka(true)}
        className="flex w-full cursor-pointer items-center gap-2 rounded-[7px] border border-[#e8dfcf] bg-white px-2.5 py-[9px] text-left text-[11.5px] text-[#2b2420]"
      >
        <UserIcon size={16} />
        <span className="flex-1 truncate">
          {pelanggan
            ? `${pelanggan.nama}${pelanggan.telepon ? ` · ${pelanggan.telepon}` : ""}`
            : "Pelanggan umum (pembelian tamu)"}
        </span>
        <Chevron size={13} />
      </button>
      <div className="mx-0.5 mb-3 mt-1.5 flex justify-between gap-2 text-[9.5px] text-[#8a7f73]">
        <span className="truncate">
          {pelanggan
            ? pelanggan.email || "Pelanggan terpilih"
            : "Opsional · pilih atau daftarkan pelanggan"}
        </span>
        {pelanggan && (
          <button
            type="button"
            onClick={() => setPelanggan(null)}
            className="shrink-0 cursor-pointer border-0 bg-transparent p-0 text-[9.5px] text-[#6b2430] underline"
          >
            Lepas
          </button>
        )}
      </div>

      <div className="border-t border-[#e8dfcf]">
        {cart.length === 0 ? (
          <p className="border-b border-[#e8dfcf] py-6 text-center text-[10.5px] text-[#8a7f73]">
            Keranjang masih kosong. Pilih produk atau pindai barcode.
          </p>
        ) : (
          cart.map((i) => (
            <div className="flex gap-2.5 border-b border-[#e8dfcf] py-3" key={i.varianId}>
              <div className="relative h-11 w-[38px] shrink-0 overflow-hidden rounded-[5px] bg-[#ede4d4]">
                {i.foto && (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img
                    className="absolute inset-0 size-full object-cover"
                    src={i.foto}
                    alt=""
                    onError={(e) => (e.currentTarget.style.display = "none")}
                  />
                )}
              </div>
              <div className="min-w-0 flex-1">
                <div className="text-[11px] font-semibold">{i.nama}</div>
                <div className="my-0.5 text-[9.5px] text-[#8a7f73]">
                  {i.warnaLabel} · {i.ukuranLabel}
                </div>
                <div className="text-[9px] text-[#8a7f73]">{i.sku}</div>
                <div className="mt-0.5 text-[11px] font-semibold">
                  {rupiah(i.harga * i.qty)}
                  {i.qty > 1 && (
                    <span className="ml-1 text-[9px] font-normal text-[#8a7f73]">
                      ({i.qty} x {rupiah(i.harga)})
                    </span>
                  )}
                </div>
              </div>
              <div className="flex flex-col items-end justify-between">
                <button
                  type="button"
                  className="cursor-pointer border-0 bg-transparent p-0 text-sm leading-none text-[#8a7f73]"
                  onClick={() => onRemove(i.varianId)}
                  aria-label={`Hapus ${i.nama}`}
                >
                  ×
                </button>
                <div className="flex items-center rounded-[5px] border border-[#e8dfcf]">
                  <button
                    type="button"
                    className="h-5 w-[18px] cursor-pointer border-0 bg-transparent text-xs"
                    onClick={() => onChangeQty(i.varianId, i.qty - 1)}
                    aria-label={`Kurangi ${i.nama}`}
                  >
                    −
                  </button>
                  <span className="min-w-[22px] text-center text-[10px]">{i.qty}</span>
                  <button
                    type="button"
                    className="h-5 w-[18px] cursor-pointer border-0 bg-transparent text-xs disabled:cursor-not-allowed disabled:opacity-35"
                    disabled={i.qty >= i.stok}
                    title={
                      i.qty >= i.stok
                        ? `Maksimal stok tersedia: ${i.stok}`
                        : undefined
                    }
                    onClick={() => onChangeQty(i.varianId, i.qty + 1)}
                    aria-label={`Tambah jumlah ${i.nama}`}
                  >
                    +
                  </button>
                </div>
                <span className="text-[9px] text-[#8a7f73]">
                  {i.qty >= i.stok ? "Maks. stok" : `Stok ${i.stok}`}
                </span>
              </div>
            </div>
          ))
        )}
      </div>

      <dl className="m-0 border-t border-[#e8dfcf] pt-2.5">
        <div className="flex justify-between py-1 text-[10.5px]">
          <dt className="text-[#8a7f73]">Subtotal</dt>
          <dd className="m-0 font-medium">{rupiah(subtotal)}</dd>
        </div>
        <div className="flex justify-between py-1 text-[10.5px]">
          <dt className="text-[#8a7f73]">Diskon</dt>
          <dd className="m-0 font-medium">Tidak ada</dd>
        </div>
      </dl>

      <div className="mt-2 flex items-baseline justify-between border-t border-[#e8dfcf] pt-3">
        <span className="text-[13px] font-semibold">Total</span>
        <strong className="text-[22px] font-bold">{rupiah(total)}</strong>
      </div>
      <p className="mb-1 mt-0.5 text-[9px] text-[#8a7f73]">
        Total akhir dihitung ulang oleh server saat transaksi disimpan.
      </p>

      <div className="mb-2 mt-3 text-[10.5px] font-semibold">Metode Pembayaran</div>
      <div className="mb-3.5 grid grid-cols-3 gap-2">
        {METODE_BAYAR.map((m) => (
          <button
            key={m.nilai}
            type="button"
            onClick={() => setMetode(m.nilai)}
            className={`h-8 cursor-pointer rounded-md border text-[10.5px] ${
              m.nilai === metode
                ? "border-[#6b2430] bg-[#f7efe6] font-semibold text-[#6b2430]"
                : "border-[#e8dfcf] bg-white"
            }`}
          >
            {m.label}
          </button>
        ))}
      </div>

      {tunai && (
        <>
          <label className={labelCls} htmlFor="uang-diterima">
            Uang diterima
          </label>
          <input
            id="uang-diterima"
            inputMode="numeric"
            className={`${fieldCls} h-[38px] px-2.5 text-xs`}
            value={cash ? rupiah(cash) : ""}
            placeholder="Rp0"
            onChange={(e) => setCash(angkaRupiah(e.target.value))}
          />
          {cashKurang && (
            <div role="alert" className="mt-1 text-[10px] text-[#6b2430]">
              Uang diterima kurang {rupiah(total - cash)}
            </div>
          )}
        </>
      )}
      {!tunai && (
        <p className="mb-1 text-[10px] text-[#8a7f73]">
          Kembalian hanya untuk pembayaran tunai. Pastikan dana {labelMetode(metode)}{" "}
          sudah diterima sebelum konfirmasi.
        </p>
      )}
      <div className="mb-3.5 mt-3 flex items-center justify-between text-[11px]">
        <span>Kembalian</span>
        <b className="text-[13px]">{tunai ? rupiah(kembalian ?? 0) : "—"}</b>
      </div>

      {!shiftAktif && (
        <div role="alert" className="mb-2 text-[10px] text-[#6b2430]">
          Buka shift dulu sebelum menerima pembayaran.
        </div>
      )}
      {galat && !konfirmasi && (
        <div role="alert" className="mb-2 text-[10px] text-[#6b2430]">
          {galat}
        </div>
      )}
      <button
        type="button"
        disabled={!canPay}
        onClick={() => {
          setGalat("");
          setKonfirmasi(true);
        }}
        className="flex h-10 w-full cursor-pointer items-center justify-center gap-2 rounded-[7px] border-0 bg-[#6b2430] text-[12.5px] font-semibold text-white hover:bg-[#5a1d28] disabled:cursor-not-allowed disabled:opacity-60"
      >
        <PrinterIcon size={17} /> Bayar &amp; Cetak Struk
      </button>
      <div className="mt-3 flex justify-between">
        <button
          type="button"
          disabled={mengirim || cart.length === 0}
          className="cursor-pointer border-0 bg-transparent p-0 text-[10px] font-medium text-[#2b2420] disabled:cursor-not-allowed disabled:opacity-40"
          onClick={() => {
            onClear();
            setGalat("");
            kunciRef.current = null;
          }}
        >
          Batalkan
        </button>
        <span className="text-[9.5px] text-[#8a7f73]">F4 pelanggan · F8 bayar</span>
      </div>

      {konfirmasi && (
        <ModalPembayaran
          metodeLabel={labelMetode(metode)}
          tunai={tunai}
          total={total}
          uangDiterima={tunai ? cash : null}
          kembalian={kembalian}
          pelangganNama={pelanggan?.nama ?? "Pelanggan umum"}
          sibuk={mengirim}
          galat={galat}
          onKonfirmasi={() => void kirim()}
          onBatal={() => {
            if (!mengirim) setKonfirmasi(false);
          }}
        />
      )}

      {pilihTerbuka && (
        <PilihPelanggan
          terpilih={pelanggan}
          onPilih={setPelanggan}
          onClose={() => setPilihTerbuka(false)}
        />
      )}

      {nomorStruk && (
        <ModalStruk
          nomor={nomorStruk}
          onTutup={() => setNomorStruk(null)}
          tautanRiwayat
        />
      )}
    </aside>
  );
}
