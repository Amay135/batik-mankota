"use client";

import { useState } from "react";
import KartuSaldoAwal from "@/components/kasir/kartu-saldo-awal";
import PanelKeranjang from "@/components/kasir/panel-keranjang";
import PanelProduk from "@/components/kasir/panel-produk";
import { PRODUCTS, type CartLine, type Product } from "@/components/kasir/data";
import type { VarianScan } from "@/types/skema";

export default function KasirPage() {
  const [cart, setCart] = useState<CartLine[]>([
    { id: 1, qty: 1 },
    { id: 2, qty: 1 },
  ]);

  function addProduk(produk: Product) {
    setCart((c) =>
      c.some((i) => i.id === produk.id)
        ? c.map((i) => (i.id === produk.id ? { ...i, qty: i.qty + 1 } : i))
        : [...c, { id: produk.id, qty: 1, produk }]
    );
  }

  const addItem = (id: number) => {
    const produk = PRODUCTS.find((p) => p.id === id);
    if (produk) addProduk(produk);
  };

  const tambahVarian = (varian: VarianScan) =>
    addProduk({
      // Beda namespace dari produk contoh agar tidak bertabrakan.
      id: 1_000_000 + varian.id,
      name: varian.nama,
      price: varian.harga,
      stock: varian.stok,
      cat: "",
      type: "Varian",
      size: varian.ukuran,
      tone: "#e8dfcf",
      img: "",
      warna: varian.warna,
    });
  const changeQty = (id: number, d: number) =>
    setCart((c) =>
      c.map((i) => (i.id === id ? { ...i, qty: i.qty + d } : i)).filter((i) => i.qty > 0)
    );
  const removeItem = (id: number) => setCart((c) => c.filter((i) => i.id !== id));

  return (
    <main className="flex-1 px-8 pb-3 pt-6">
      <h1 className="mb-1 text-[26px] font-normal">Kasir &amp; Penjualan</h1>
      <p className="mb-4 text-tinta-lembut">
        Transaksi cepat, perayaan hangat. Semua penjualan tercatat di satu tempat.
      </p>

      <KartuSaldoAwal />

      <div className="grid grid-cols-1 items-start gap-[22px] min-[1101px]:grid-cols-[minmax(0,1fr)_320px]">
        <PanelProduk onAdd={addItem} onScan={tambahVarian} />
        <PanelKeranjang
          cart={cart}
          onChangeQty={changeQty}
          onRemove={removeItem}
          onClear={() => setCart([])}
        />
      </div>
    </main>
  );
}