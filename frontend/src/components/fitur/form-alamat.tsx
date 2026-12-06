"use client";

import { Medan } from "./medan";

export interface IsianAlamat {
  nama_penerima: string; whatsapp: string; alamat: string;
  provinsi: string; kota: string; kecamatan: string; kode_pos: string;
}

export const ALAMAT_KOSONG: IsianAlamat = {
  nama_penerima: "", whatsapp: "", alamat: "", provinsi: "", kota: "", kecamatan: "", kode_pos: "",
};

/** Isian alamat. Ongkir dihitung Biteship dari kode pos, jadi wilayah cukup isian teks. */
export function IsianAlamatForm({ nilai, ubah, galat }: {
  nilai: IsianAlamat;
  ubah: (n: IsianAlamat) => void;
  galat: Record<string, string>;
}) {
  const set = (k: keyof IsianAlamat) => (e: React.ChangeEvent<HTMLInputElement>) =>
    ubah({ ...nilai, [k]: e.target.value });

  return (
    <div className="space-y-3">
      <div className="grid grid-cols-2 gap-3">
        <Medan label="Nama penerima" galat={galat.nama_penerima ?? galat.nama_lengkap}>
          <input className="input-mk" value={nilai.nama_penerima} onChange={set("nama_penerima")} autoComplete="name" />
        </Medan>
        <Medan label="WhatsApp penerima" galat={galat.whatsapp}>
          <input className="input-mk" value={nilai.whatsapp} onChange={set("whatsapp")} inputMode="tel" autoComplete="tel" placeholder="0812 3456 7890" />
        </Medan>
      </div>
      <Medan label="Alamat lengkap" galat={galat.alamat}>
        <input className="input-mk" value={nilai.alamat} onChange={set("alamat")} autoComplete="street-address" placeholder="Jl. Slamet Riyadi No. 18, RT 003 / RW 002" />
      </Medan>
      <div className="grid grid-cols-2 gap-3">
        <Medan label="Provinsi" galat={galat.provinsi}>
          <input className="input-mk" value={nilai.provinsi} onChange={set("provinsi")} placeholder="Jawa Tengah" />
        </Medan>
        <Medan label="Kota / Kabupaten" galat={galat.kota}>
          <input className="input-mk" value={nilai.kota} onChange={set("kota")} placeholder="Kota Surakarta" />
        </Medan>
        <Medan label="Kecamatan" galat={galat.kecamatan}>
          <input className="input-mk" value={nilai.kecamatan} onChange={set("kecamatan")} placeholder="Laweyan" />
        </Medan>
        <Medan label="Kode pos" galat={galat.kode_pos}>
          <input className="input-mk" value={nilai.kode_pos} onChange={set("kode_pos")} inputMode="numeric" maxLength={5} placeholder="57148" />
        </Medan>
      </div>
    </div>
  );
}
