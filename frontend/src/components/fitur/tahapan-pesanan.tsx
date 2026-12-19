import { TAHAPAN_PESANAN, posisiTahapan } from "@/lib/pengiriman";

/** Garis tahapan pesanan: menunggu bayar → dibayar → diproses → dikirim → selesai. */
export function TahapanPesanan({ status }: { status: string }) {
  if (status === "dibatalkan") {
    return <p className="mt-5 text-[12px] text-tinta-lembut">Pesanan dibatalkan. Stok produk sudah dikembalikan.</p>;
  }
  const aktif = posisiTahapan(status);
  return (
    <ol className="mt-6 flex items-start" aria-label="Tahapan pesanan">
      {TAHAPAN_PESANAN.map((t, i) => {
        const lewat = i < aktif;
        const sekarang = i === aktif;
        return (
          <li key={t.kode} className="relative flex flex-1 flex-col items-center text-center" aria-current={sekarang ? "step" : undefined}>
            {i > 0 && (
              <span aria-hidden className={`absolute right-1/2 top-[7px] h-px w-full ${i <= aktif ? "bg-marun" : "bg-garis"}`} />
            )}
            <span
              aria-hidden
              className={`relative z-10 h-[15px] w-[15px] rounded-full border ${
                sekarang ? "border-marun bg-marun ring-4 ring-marun/15" : lewat ? "border-marun bg-marun" : "border-[#C9BEAB] bg-white"
              }`}
            />
            <span className={`mt-2 text-[10.5px] ${sekarang ? "font-semibold text-tinta" : lewat ? "text-tinta" : "text-tinta-lembut"}`}>{t.label}</span>
          </li>
        );
      })}
    </ol>
  );
}
