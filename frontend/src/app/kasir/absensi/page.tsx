"use client";

import { useState } from "react";

import { tanggalAbsen, useAbsensi, useAbsensiSaya } from "@/lib/absensi";
import { LABEL_STATUS_ABSENSI } from "@/lib/absensi-admin";
import { tanggalJakarta } from "@/lib/format";
import { useKaryawan } from "@/lib/karyawan";

const th = "whitespace-nowrap px-2 py-2.5 font-semibold lg:px-3";
const td = "whitespace-nowrap px-2 py-3 lg:px-3";
const tombol =
  "h-7 cursor-pointer rounded-md border-0 bg-[#6b2430] px-3 text-[11px] font-semibold text-white disabled:cursor-not-allowed disabled:opacity-40";

const jam = (iso?: string | null) =>
  iso
    ? new Date(iso).toLocaleTimeString("id-ID", { hour: "2-digit", minute: "2-digit", timeZone: "Asia/Jakarta" })
    : "-";

export default function AbsensiPage() {
  const karyawan = useKaryawan();
  // null = hari ini
  const [dipilih, setDipilih] = useState<string | null>(null);

  const hariIni = tanggalAbsen(new Date());
  const tanggal = dipilih ?? hariIni;
  const { daftar, siap, sibuk, galat, catat } = useAbsensi(tanggal);
  const riwayatSaya = useAbsensiSaya(daftar);

  return (
    <main className="flex-1 px-4 pb-3 pt-6 lg:px-8">
      <h1 className="mb-1 text-[26px] font-normal">Absensi</h1>
      <p className="mb-4 text-[#8a7f73]">Catat jam masuk dan pulang karyawan.</p>

      {galat && (
        <div role="alert" className="mb-3 text-[11px] text-[#6b2430]">
          {galat}
        </div>
      )}

      <>
          <label className="mb-3 flex items-center gap-2 text-[11px]">
            Tanggal
            <input
              type="date"
              className="h-8 rounded-md border border-[#e8dfcf] bg-white px-2"
              value={tanggal}
              max={hariIni}
              onChange={(e) => setDipilih(e.target.value || null)}
            />
          </label>

          <div className="overflow-x-auto rounded-lg border border-[#e8dfcf] bg-white">
            <table className="w-full border-collapse text-left text-[11px]">
              <thead className="border-b border-[#e8dfcf] text-[10px] uppercase tracking-wide text-[#8a7f73]">
                <tr>
                  <th className={th}>Nama karyawan</th>
                  <th className={th}>Jam masuk</th>
                  <th className={th}>Jam pulang</th>
                  <th className={th}>Status</th>
                  <th className={th}>Aksi</th>
                </tr>
              </thead>
              <tbody>
                {karyawan.length === 0 && (
                  <tr>
                    <td colSpan={5} className="px-3 py-6 text-center text-[#8a7f73]">
                      Belum ada data karyawan.
                    </td>
                  </tr>
                )}
                {karyawan.map((k) => {
                  const a = daftar.find((x) => x.karyawan_id === k.id && x.tanggal === tanggal);
                  // Absen hanya untuk hari ini; tanggal lama hanya bisa dilihat.
                  const bisaAbsen = tanggal === hariIni && siap && !sibuk;
                  const status = a?.status ?? "hadir";
                  const izinSakit = status === "izin" || status === "sakit";
                  const statusTampil = !a
                    ? "Belum absen"
                    : izinSakit
                      ? LABEL_STATUS_ABSENSI[status]
                      : a.pulang
                        ? "Sudah pulang"
                        : LABEL_STATUS_ABSENSI[status];
                  return (
                    <tr key={k.id} className="border-b border-[#e8dfcf] last:border-b-0">
                      <td className={`${td} font-semibold`}>{k.nama}</td>
                      <td className={td}>{jam(a?.masuk)}</td>
                      <td className={td}>{jam(a?.pulang)}</td>
                      <td className={td}>{statusTampil}</td>
                      <td className={td}>
                        <div className="flex gap-2">
                          <button type="button" className={tombol} disabled={!bisaAbsen || !!a} onClick={() => catat("masuk", k.id)}>
                            Masuk
                          </button>
                          <button
                            type="button"
                            className={tombol}
                            disabled={!bisaAbsen || !a || !!a.pulang || izinSakit}
                            onClick={() => catat("pulang", k.id)}
                          >
                            Pulang
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          <section className="mt-6" aria-labelledby="judul-riwayat-saya">
            <h2 id="judul-riwayat-saya" className="mb-2 text-[15px] font-semibold">
              Riwayat absensi saya
            </h2>
            {riwayatSaya.length === 0 ? (
              <p className="text-[11px] text-[#8a7f73]">
                Belum ada riwayat absensi untuk akun ini.
              </p>
            ) : (
              <div className="overflow-x-auto rounded-lg border border-[#e8dfcf] bg-white">
                <table className="w-full border-collapse text-left text-[11px]">
                  <thead className="border-b border-[#e8dfcf] text-[10px] uppercase tracking-wide text-[#8a7f73]">
                    <tr>
                      <th className={th}>Tanggal</th>
                      <th className={th}>Jam masuk</th>
                      <th className={th}>Jam pulang</th>
                      <th className={th}>Status</th>
                      <th className={th}>Keterangan</th>
                    </tr>
                  </thead>
                  <tbody>
                    {riwayatSaya.map((r) => (
                      <tr
                        key={r.id ?? `${r.tanggal}-${r.karyawan_id}`}
                        className="border-b border-[#e8dfcf] last:border-b-0"
                      >
                        <td className={td}>
                          {tanggalJakarta(`${r.tanggal}T00:00:00+07:00`)}
                        </td>
                        <td className={td}>{jam(r.masuk)}</td>
                        <td className={td}>{jam(r.pulang)}</td>
                        <td className={td}>{LABEL_STATUS_ABSENSI[r.status]}</td>
                        <td className={td}>{r.keterangan || "-"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>
      </>
    </main>
  );
}
