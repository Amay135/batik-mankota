import type { Metadata } from "next";

import { FormPengadaan } from "@/components/dasbor/form-pengadaan";

export const metadata: Metadata = { title: "Buat Pengadaan" };

export default function HalamanBuatPengadaan() {
  return (
    <div className="space-y-5">
      <header>
        <h1 className="text-2xl">Buat pengadaan</h1>
        <p className="mt-1 text-[12px] text-dash-text-muted">
          Isi pemasok dan item. Harga beli disimpan sebagai snapshot pada item
          pengadaan.
        </p>
      </header>
      <FormPengadaan />
    </div>
  );
}
