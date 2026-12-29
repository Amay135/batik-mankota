import type { StatusAbsensi } from "@/types/skema";

export const LABEL_STATUS_ABSENSI: Record<StatusAbsensi, string> = {
  hadir: "Hadir",
  terlambat: "Terlambat",
  izin: "Izin",
  sakit: "Sakit",
  belum: "Belum Absen",
};

export const KELAS_BADGE_ABSENSI: Record<StatusAbsensi, string> = {
  hadir: "border-emerald-200 bg-emerald-50 text-emerald-800",
  terlambat: "border-amber-200 bg-amber-50 text-amber-800",
  izin: "border-sky-200 bg-sky-50 text-sky-800",
  sakit: "border-violet-200 bg-violet-50 text-violet-800",
  belum: "border-dash-border bg-dash-bg-alt text-dash-text-muted",
};

const tanggalIso = (d: Date) => d.toISOString().slice(0, 10);

export type PeriodeRekap = "harian" | "mingguan" | "bulanan" | "rentang";

/** Rentang tanggal lokal (inklusif) untuk rekap; null bila isian belum lengkap. */
export function rentangRekap(
  periode: PeriodeRekap,
  isian: { tanggal: string; bulan: string; dari: string; sampai: string },
): { dari: string; sampai: string } | null {
  if (periode === "harian") {
    return isian.tanggal ? { dari: isian.tanggal, sampai: isian.tanggal } : null;
  }
  if (periode === "mingguan") {
    if (!isian.tanggal) return null;
    const d = new Date(`${isian.tanggal}T00:00:00Z`);
    const geser = (d.getUTCDay() + 6) % 7; // Senin = awal minggu
    const awal = new Date(d);
    awal.setUTCDate(d.getUTCDate() - geser);
    const akhir = new Date(awal);
    akhir.setUTCDate(awal.getUTCDate() + 6);
    return { dari: tanggalIso(awal), sampai: tanggalIso(akhir) };
  }
  if (periode === "bulanan") {
    if (!/^\d{4}-\d{2}$/.test(isian.bulan)) return null;
    const [tahun, bulan] = isian.bulan.split("-").map(Number);
    if (bulan < 1 || bulan > 12) return null;
    const akhir = new Date(Date.UTC(tahun, bulan, 0)).getUTCDate();
    return {
      dari: `${isian.bulan}-01`,
      sampai: `${isian.bulan}-${String(akhir).padStart(2, "0")}`,
    };
  }
  if (!isian.dari || !isian.sampai || isian.dari > isian.sampai) return null;
  return { dari: isian.dari, sampai: isian.sampai };
}

/** Jam WIB "08.30" untuk tampilan. */
export const jamWib = (iso?: string | null) =>
  iso
    ? new Date(iso).toLocaleTimeString("id-ID", {
        hour: "2-digit",
        minute: "2-digit",
        timeZone: "Asia/Jakarta",
      })
    : "-";

/** Nilai untuk <input type="time"> dalam WIB ("08:30"), termasuk jika DATA tersimpan "08:30:45". */
export const jamInput = (iso?: string | null) =>
  iso
    ? new Date(iso).toLocaleTimeString("en-GB", {
        hour: "2-digit",
        minute: "2-digit",
        timeZone: "Asia/Jakarta",
      })
    : "";

// shortcut: jam pulang selalu di tanggal absensi; ubah bila butuh lintas hari.
export const keIso = (tanggal: string, jam: string) =>
  jam ? `${tanggal}T${jam}:00+07:00` : null;

type StatusOpsi = { nilai: StatusAbsensi; label: string };

export const OPSI_FILTER_STATUS: StatusOpsi[] = [
  { nilai: "hadir", label: "Hadir" },
  { nilai: "terlambat", label: "Terlambat" },
  { nilai: "izin", label: "Izin" },
  { nilai: "sakit", label: "Sakit" },
  { nilai: "belum", label: "Belum Absen" },
];
