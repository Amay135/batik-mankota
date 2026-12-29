# POS Kasir — Integrasi Frontend & Backend (Tahap 6)

## Alur transaksi
1. Kasir login (role `kasir`/`admin` + 2FA untuk admin) lalu membuka shift lewat `POST /kasir/shift/` (`karyawan_id`, `saldo_awal`). Hanya satu shift terbuka.
2. Katalog dimuat dari `GET /kasir/produk/?q=&kategori=&page=&per_halaman=`:
   - hanya produk `aktif` yang punya varian `aktif`;
   - field: `id, slug, nama, kategori{slug,nama}, harga, foto_utama, varian[{id,warna,warna_label,ukuran,ukuran_label,sku,barcode,stok}], stok_total`;
   - `stok` = stok tersedia (`qty_on_hand − qty_reserved`) dari `inventory.selectors.available_for_variant`; harga beli tidak pernah dikirim.
3. Scan barcode/QR/SKU tetap memakai `GET /kasir/varian/{token}/` (barcode → `qr_token` → SKU, nonaktif = 409, tidak ditemukan = 404).
4. Keranjang menyimpan `varianId`, harga, dan stok dari backend; qty dibatasi stok tersedia. Frontend tidak mengirim total/diskon.
5. Pelanggan opsional: cari lewat `GET /pelanggan/?q=` (kasir boleh), daftar baru lewat `POST /pelanggan/`, lalu kirim `pelanggan_id` saat transaksi. Pembelian tamu = `pelanggan_id: null`.
6. `POST /kasir/transaksi/` (header `Idempotency-Key` wajib):
   ```json
   {
     "item": [{"varian_id": 1, "jumlah": 2}],
     "metode_bayar": "tunai | qris | transfer_bank",
     "uang_diterima": 500000,
     "pelanggan_id": null
   }
   ```
   - Backend (atomik): kunci shift aktif milik kasir, validasi varian aktif, hitung total dari `Produk.harga`, validasi uang tunai, buat `Pesanan(channel=POS, status=dibayar)`, snapshot item + `unit_cost`, potong stok via `inventory.services.consume_direct` (`POS_OUT`), audit log, notifikasi kasir.
   - `Idempotency-Key` sama + payload sama (termasuk `pelanggan_id`) mengembalikan pesanan yang sama (HTTP 200); payload berbeda = 409 `IDEMPOTENCY_KEY_KONFLIK`.
   - Gagal (stok kurang 409 `INSUFFICIENT_STOCK`, varian nonaktif 409 `VARIAN_NONAKTIF`, shift tidak aktif 409 `SHIFT_TIDAK_AKTIF`) = rollback tanpa stok berubah; frontend menampilkan `message` backend dan mempertahankan keranjang.
7. Struk: `GET /kasir/transaksi/{nomor}/struk/` (identitas toko, item, subtotal, total, metode, uang diterima, kembalian); dapat dicetak dari browser.
8. Riwayat: `GET /kasir/transaksi/?q=&metode_bayar=&dari=&sampai=&page=&per_halaman=`; kasir hanya melihat transaksinya sendiri; detail menyertakan item, pelanggan, shift, uang diterima, kembalian.
9. Rekap shift, pengeluaran kas, tutup shift memakai `/kasir/shift/*` dan `pos.selectors.rekap_shift_batch`; frontend tidak menghitung ulang total. Setelah transaksi sukses, rekap shift dan stok katalog dimuat ulang dari server. `GET /kasir/shift/` untuk kasir hanya mengembalikan shift miliknya (pembuka atau akun karyawan tertaut); admin terverifikasi 2FA melihat semua shift. Idempotency-Key POS terikat ke kasir pembuat: key yang sama dengan payload sama hanya mengembalikan transaksi kasir itu sendiri; dipakai kasir lain = 409 `IDEMPOTENCY_KEY_KONFLIK`.

## Batasan yang diketahui
- QRIS dan transfer bank dicatat lunas setelah kasir mengonfirmasi dana diterima secara manual. Belum ada verifikasi otomatis gateway untuk POS; UI menyatakan hal ini dan tidak menampilkan QR palsu.
- Diskon POS, hold transaction, void/retur POS, kartu debit terpisah, dan mode offline belum didukung backend sehingga tidak ditampilkan di UI.
- Katalog memuat 24 produk per halaman dengan tombol "Muat produk lain"; pencarian dilakukan di server.

## Berkas utama
- Backend: `apps/pos/views.py` (`ProdukKasirListView`, `TransaksiPosView`, `StrukTransaksiPosView`), `apps/pos/services.py` (`buat_transaksi_pos`), `apps/pos/serializers.py`, `apps/pos/selectors.py`.
- Frontend: `frontend/src/app/kasir/page.tsx`, `riwayat/page.tsx`, `components/kasir/panel-produk.tsx`, `panel-keranjang.tsx`, `modal-pembayaran.tsx`, `modal-struk.tsx`, `pilih-pelanggan.tsx`, `lib/kasir.ts`, `lib/pembukuan.ts`.
- File `components/kasir/data.ts` dan `riwayat-context.tsx` (mock/localStorage lama) sudah tidak diimpor; masih ada di working tree menunggu izin penghapusan.
