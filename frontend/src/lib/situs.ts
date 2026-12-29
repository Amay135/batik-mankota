import type { PengaturanPublik } from "@/types/skema";

/** Nilai bawaan storefront bila pengaturan publik belum diisi atau API gagal. */
export const SITUS = {
  nama: "Mankota",
  deskripsi: "Merawat warisan, merayakan keseharian. Batik pilihan dengan cerita yang layak dikenakan.",
  alamat: "Jl. Dr. Radjiman No. 52, Laweyan, Surakarta",
  wa: "0812-3456-7890",
  waLink: "https://wa.me/6281234567890",
  email: "halo@batikmankota.id",
  instagram: "@batikmankota",
  jamLayanan: "Senin–Sabtu, 09.00–17.00",
  pengumuman: "Dari tangan pengrajin, untuk cerita Anda. Gratis ongkir untuk belanja mulai Rp750.000.",
} as const;

const HARI: ReadonlyArray<readonly [string, string]> = [
  ["senin", "Senin"],
  ["selasa", "Selasa"],
  ["rabu", "Rabu"],
  ["kamis", "Kamis"],
  ["jumat", "Jumat"],
  ["sabtu", "Sabtu"],
  ["minggu", "Minggu"],
];
const KODE_HARI = HARI.map(([kode]) => kode);
const LABEL_HARI = Object.fromEntries(HARI);

/** Info toko siap tampil di storefront (selalu terisi, memakai fallback SITUS). */
export type InfoToko = {
  nama: string;
  logoUrl: string | null;
  deskripsi: string;
  alamat: string;
  telepon: string;
  wa: string;
  waLink: string;
  email: string;
  jamLayanan: string;
  pengumuman: string;
};

/** "08:00" -> "08.00" sesuai gaya jam layanan storefront. */
function jamTampil(jam: string | null): string {
  return jam ? jam.slice(0, 5).replace(":", ".") : "";
}

/** Urutan hari mengikuti Senin–Minggu; hari berurutan digabung dengan tanda en dash. */
export function formatHariOperasional(hari: readonly string[]): string {
  const dipilih = KODE_HARI.filter((kode) => hari.includes(kode));
  if (dipilih.length === 0) return "";
  if (dipilih.length === KODE_HARI.length) return "Setiap hari";

  const kelompok: string[] = [];
  let awal = dipilih[0];
  let sebelumnya = dipilih[0];
  const tutup = () => {
    kelompok.push(
      awal === sebelumnya
        ? LABEL_HARI[awal]
        : `${LABEL_HARI[awal]}–${LABEL_HARI[sebelumnya]}`,
    );
  };
  for (const kode of dipilih.slice(1)) {
    if (KODE_HARI.indexOf(kode) === KODE_HARI.indexOf(sebelumnya) + 1) {
      sebelumnya = kode;
      continue;
    }
    tutup();
    awal = kode;
    sebelumnya = kode;
  }
  tutup();
  return kelompok.join(", ");
}

export function tautanWa(nomor: string): string | null {
  const digit = nomor.replace(/\D/g, "");
  if (!digit) return null;
  return `https://wa.me/${digit.startsWith("0") ? `62${digit.slice(1)}` : digit}`;
}

/** URL /media/... dijadikan relatif agar mengikuti origin frontend (proxy Next.js). */
function logoRelatif(url: string | null): string | null {
  if (!url) return null;
  try {
    const jalur = new URL(url, "http://lokal").pathname;
    return jalur.startsWith("/media/") ? jalur : url;
  } catch {
    return url;
  }
}

export function infoToko(publik: PengaturanPublik | null): InfoToko {
  const nama = publik?.nama_toko?.trim() || SITUS.nama;
  const telepon = publik?.telepon?.trim() || SITUS.wa;
  const alamatBagian = [
    publik?.alamat?.trim(),
    [publik?.kota?.trim(), publik?.provinsi?.trim()].filter(Boolean).join(", "),
    publik?.kode_pos?.trim(),
  ].filter(Boolean);
  const hari = formatHariOperasional(publik?.hari_operasional ?? []);
  const buka = jamTampil(publik?.jam_buka ?? null);
  const tutup = jamTampil(publik?.jam_tutup ?? null);
  const jamLayanan = hari && buka && tutup ? `${hari}, ${buka}–${tutup}` : SITUS.jamLayanan;

  return {
    nama,
    logoUrl: logoRelatif(publik?.logo_url ?? null),
    deskripsi: publik?.deskripsi?.trim() || SITUS.deskripsi,
    alamat: alamatBagian.join(", ") || SITUS.alamat,
    telepon,
    wa: telepon,
    waLink: tautanWa(telepon) ?? SITUS.waLink,
    email: publik?.email?.trim() || SITUS.email,
    jamLayanan,
    pengumuman: publik?.pengumuman?.trim() || SITUS.pengumuman,
  };
}
