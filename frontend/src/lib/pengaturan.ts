import type { HariOperasional, Pengaturan } from "@/types/skema";

export const HARI_OPERASIONAL: ReadonlyArray<[HariOperasional, string]> = [
  ["senin", "Senin"],
  ["selasa", "Selasa"],
  ["rabu", "Rabu"],
  ["kamis", "Kamis"],
  ["jumat", "Jumat"],
  ["sabtu", "Sabtu"],
  ["minggu", "Minggu"],
];

/** Field yang boleh diubah admin; jam disimpan sebagai "HH:MM" atau string kosong. */
export type DrafPengaturan = {
  nama_toko: string;
  deskripsi: string;
  alamat: string;
  kota: string;
  provinsi: string;
  kode_pos: string;
  telepon: string;
  email: string;
  jam_buka: string;
  jam_tutup: string;
  hari_operasional: HariOperasional[];
  pengumuman: string;
};

const KUNCI: (keyof DrafPengaturan)[] = [
  "nama_toko",
  "deskripsi",
  "alamat",
  "kota",
  "provinsi",
  "kode_pos",
  "telepon",
  "email",
  "jam_buka",
  "jam_tutup",
  "hari_operasional",
  "pengumuman",
];

/** Data backend -> nilai form (waktu "HH:MM:SS" dipotong agar cocok input time). */
export function drafDari(data: Pengaturan): DrafPengaturan {
  return {
    nama_toko: data.nama_toko ?? "",
    deskripsi: data.deskripsi ?? "",
    alamat: data.alamat ?? "",
    kota: data.kota ?? "",
    provinsi: data.provinsi ?? "",
    kode_pos: data.kode_pos ?? "",
    telepon: data.telepon ?? "",
    email: data.email ?? "",
    jam_buka: (data.jam_buka ?? "").slice(0, 5),
    jam_tutup: (data.jam_tutup ?? "").slice(0, 5),
    hari_operasional: data.hari_operasional ?? [],
    pengumuman: data.pengumuman ?? "",
  };
}

/** Hanya field yang berubah; jam yang dikosongkan dikirim sebagai null. */
export function selisihPengaturan(
  tersimpan: DrafPengaturan,
  draf: DrafPengaturan,
): Record<string, unknown> {
  const hasil: Record<string, unknown> = {};
  for (const kunci of KUNCI) {
    const lama = tersimpan[kunci];
    const baru = draf[kunci];
    const sama = Array.isArray(lama)
      ? Array.isArray(baru) && lama.length === baru.length && lama.every((v, i) => v === baru[i])
      : lama === baru;
    if (sama) continue;
    hasil[kunci] = (kunci === "jam_buka" || kunci === "jam_tutup") && baru === "" ? null : baru;
  }
  return hasil;
}

/** Validasi sisi klien; backend tetap memvalidasi ulang. */
export function validasiPengaturan(draf: DrafPengaturan): Record<string, string> {
  const galat: Record<string, string> = {};
  if (!draf.nama_toko.trim()) galat.nama_toko = "Nama toko wajib diisi.";
  if (draf.email.trim() && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(draf.email.trim())) {
    galat.email = "Format email tidak valid.";
  }
  const telepon = draf.telepon.replace(/\D/g, "");
  if (draf.telepon.trim() && !/^0\d{7,14}$/.test(telepon)) {
    galat.telepon = "Nomor telepon tidak valid (mulai 0, 8-15 digit).";
  }
  if (Boolean(draf.jam_buka) !== Boolean(draf.jam_tutup)) {
    galat.jam_buka = "Isi jam buka dan jam tutup bersama.";
  } else if (draf.jam_buka && draf.jam_tutup && draf.jam_tutup <= draf.jam_buka) {
    galat.jam_tutup = "Jam tutup harus setelah jam buka.";
  }
  return galat;
}
