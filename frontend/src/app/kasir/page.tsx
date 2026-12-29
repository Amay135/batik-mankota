"use client";

import { useMemo, useState } from "react";

import KartuSaldoAwal from "@/components/kasir/kartu-saldo-awal";
import PanelKeranjang from "@/components/kasir/panel-keranjang";
import PanelProduk from "@/components/kasir/panel-produk";
import type { BarisKeranjang, VarianJual } from "@/lib/kasir";

export default function KasirPage() {
  const [cart, setCart] = useState<BarisKeranjang[]>([]);
  const [segarkan, setSegarkan] = useState(0);

  const diKeranjang = useMemo(
    () => Object.fromEntries(cart.map((i) => [i.varianId, i.qty])),
    [cart],
  );

  function tambah(v: VarianJual) {
    setCart((c) => {
      const ada = c.find((i) => i.varianId === v.varianId);
      if (ada) {
        return c.map((i) =>
          i.varianId === v.varianId
            ? {
                ...i,
                ...v,
                qty: Math.max(1, Math.min(i.qty + 1, v.stok)),
              }
            : i,
        );
      }
      return [...c, { ...v, qty: 1 }];
    });
  }

  function ubahQty(varianId: number, qty: number) {
    setCart((c) =>
      c.flatMap((i) => {
        if (i.varianId !== varianId) return [i];
        if (qty <= 0) return [];
        return [{ ...i, qty: Math.min(qty, i.stok) }];
      }),
    );
  }

  return (
    <main className="flex-1 px-8 pb-3 pt-6">
      <h1 className="mb-1 text-[26px] font-normal">Kasir &amp; Penjualan</h1>
      <p className="mb-4 text-tinta-lembut">
        Transaksi cepat, perayaan hangat. Semua penjualan tercatat di satu tempat.
      </p>

      <KartuSaldoAwal />

      <div className="grid grid-cols-1 items-start gap-[22px] min-[1101px]:grid-cols-[minmax(0,1fr)_320px]">
        <PanelProduk
          onTambah={tambah}
          diKeranjang={diKeranjang}
          segarkan={segarkan}
        />
        <PanelKeranjang
          cart={cart}
          onChangeQty={ubahQty}
          onRemove={(id) => setCart((c) => c.filter((i) => i.varianId !== id))}
          onClear={() => setCart([])}
          onSegarkan={() => setSegarkan((n) => n + 1)}
        />
      </div>
    </main>
  );
}
