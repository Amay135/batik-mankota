# Marketplace Batik Mankota

Cakupan: katalog online, detail produk, keranjang, checkout, riwayat pesanan, profil + alamat tersimpan, ongkir + resi otomatis lewat Biteship (JNE, J&T, dll), pembayaran Midtrans Snap. POS, persediaan, pengadaan, keuangan, dan CRM belum dikerjakan.

## Autentikasi

Sesi Django (cookie `sessionid`, httpOnly) + CSRF (`csrftoken`, header `X-CSRFToken`). Semua endpoint marketplace memakai `IsAuthenticated`; hanya `auth/csrf`, `auth/daftar`, `auth/masuk` yang terbuka. Percobaan masuk/daftar dibatasi 10 per menit.

Gerbang di frontend ada dua lapis: `middleware.ts` (cek cookie) dan layout `(akun)` (validasi sesi ke API).

## Endpoint (`/api/v1/`)

| Method | Path | Keterangan |
| --- | --- | --- |
| GET | `auth/csrf/` | pasang cookie CSRF |
| POST | `auth/daftar/`, `auth/masuk/`, `auth/keluar/` | |
| GET/PATCH | `auth/saya/` | data akun (dipakai layout/header) |
| GET/PATCH | `auth/profil/` | profil pelanggan: `nama_lengkap`, `whatsapp`, `email` (email unik, WA divalidasi) |
| GET/POST | `auth/alamat/` | alamat tersimpan (maks 10/pelanggan). Alamat pertama otomatis utama |
| PATCH/DELETE | `auth/alamat/<id>/` | ubah / hapus; `utama: true` menurunkan alamat utama lama; hapus yang utama menaikkan berikutnya |
| GET | `ongkir/opsi/?kode_pos=` | opsi kurir + tarif + estimasi dari Biteship untuk isi keranjang (berat dari `Produk.berat_gram`) |
| PUT | `keranjang/tujuan/` | `{kode_pos, kurir_kode, layanan_kode}` pratinjau ongkir di keranjang; ganti kode pos = kurir dibuang |
| POST | `pesanan/<nomor>/pengiriman/` | **kasir/admin**: buat order Biteship, resi terisi otomatis, status -> `dikirim` (ADM-31) |
| GET | `pesanan/<nomor>/lacak/` | riwayat perjalanan paket dari Biteship (hanya milik sendiri) |
| POST | `pengiriman/webhook/` | notifikasi Biteship (tanpa sesi/CSRF; secret di header kustom) |
| POST | `pembayaran/<nomor>/snap/` | token Snap (idempoten) + `client_key` + `snap_js_url` |
| POST | `pembayaran/<nomor>/sinkron/` | tarik status resmi dari Midtrans (tombol "Cek status") |
| POST | `pembayaran/webhook/` | notifikasi Midtrans (tanpa sesi/CSRF; dilindungi signature) |
| GET | `katalog/kategori/` | kategori + jumlah produk |
| GET | `katalog/produk/` | filter: `kategori`, `q`, `harga_min`, `harga_maks`, `teknik`, `ukuran`, `warna` (boleh berulang), `urut` (`populer`, `terbaru`, `harga-terendah`, `harga-tertinggi`), `page`, `per_halaman` |
| GET | `katalog/produk/<slug>/` | detail, varian, foto, produk terkait |
| GET | `keranjang/` | isi keranjang + ringkasan harga |
| POST | `keranjang/item/` | `{varian_id, jumlah}` |
| PATCH/DELETE | `keranjang/item/<id>/` | ubah jumlah / hapus |
| POST/DELETE | `keranjang/voucher/` | `{kode}` / lepas |
| GET/POST | `pesanan/` | riwayat / buat pesanan dari keranjang |
| GET | `pesanan/<nomor>/` | detail (hanya milik sendiri) |

## Aturan bisnis

- **Ongkir dari Biteship** (kurir dibatasi `BITESHIP_COURIERS`, default `jne,jnt,sicepat,anteraja`). Tarif dicari per **kode pos** tujuan (5 digit) dari kode pos toko (`TOKO_KODE_POS`). Pelanggan memilih satu layanan (mis. JNE Reguler) di checkout. Berat tiap barang = `Produk.berat_gram` (default 500 g, diatur admin). Hasil tarif di-cache 10 menit untuk pratinjau keranjang; saat checkout selalu bertanya ulang. Ringkasan keranjang memuat `status_ongkir` (`belum_dipilih` | `ok` | `tidak_tersedia`).
- **Ongkir dihitung ulang di server saat pesanan dibuat**, dari kode pos + kurir/layanan yang dikirim. Layanan tidak tersedia = 400 (field `kurir`); Biteship mati = 502; keduanya sebelum stok disentuh. Angka ongkir/total dari klien diabaikan.
- **Resi otomatis**: kasir/admin menekan "kirim" -> `pesanan/<nomor>/pengiriman/` membuat order Biteship (kurir menjemput di alamat toko `TOKO_ALAMAT`), menyimpan `resi`, `link_lacak`, `biteship_order_id`, lalu status `dikirim`. Baris pesanan dikunci agar klik ganda tidak membuat dua resi. Gagal ke Biteship = pesanan tetap `dibayar`, bisa dicoba lagi.
- **Penyelesaian**: webhook Biteship mencatat `status_kirim`/resi. Status `delivered` **dicek ulang ke endpoint tracking** sebelum pesanan jadi `selesai` (webhook hanya membawa secret bersama). Status lain (mis. `cancelled`, `rejected`, `courier_not_found`) hanya dicatat; kasir menangani manual. Kasir tetap bisa menyelesaikan pesanan manual bila kurir tidak mengabari.
- Gratis ongkir bila subtotal >= Rp750.000 (`GRATIS_ONGKIR_MIN`): ongkir tetap tercatat, `promo_ongkir` menutupnya. `ONGKIR_FLAT` dihapus.
- Voucher: persen atau nominal, ada minimal belanja dan batas diskon. Contoh: `SELAMATDATANG`, `HEMAT25`.
- **Alamat tersimpan**: maks 10 per pelanggan, maks satu `utama` (dijaga constraint database + kunci baris saat simpan). Provinsi/kota/kecamatan berupa isian teks; yang menentukan ongkir hanya **kode pos**. Server tidak memvalidasi nama wilayah.
- Stok dikunci (`select_for_update`) saat pesanan dibuat, jadi dua checkout bersamaan tidak bisa oversell. Stok berkurang saat pesanan dibuat (`ONLINE_OUT`). Pesanan yang **dibatalkan/kedaluwarsa** (Midtrans `cancel`/`expire`/`failure`, atau lewat batas bayar) mengembalikan stok sekali saja (`RETURN_IN`, dikunci `select_for_update` pada pesanan sehingga webhook ganda tidak melipatgandakan).
- Batas bayar 24 jam (`BATAS_BAYAR_JAM`, juga dikirim sebagai `expiry` Snap). `bisa_dibayar` = status menunggu dan belum lewat batas.

## Pembayaran Midtrans (Snap)

Alur: `POST pesanan/` (stok terpotong, status `menunggu_pembayaran`) -> `POST pembayaran/<nomor>/snap/` -> frontend memuat `snap.js` (hanya host `app(.sandbox).midtrans.com`) dan membuka `snap.pay(token)` -> Midtrans memanggil webhook -> status pesanan berubah. Metode bayar dipilih pelanggan di jendela Snap; `metode_bayar`, `bank`, `nomor_va` diisi dari notifikasi.

- Konfigurasi (env backend, lihat `.env.example`): `MIDTRANS_SERVER_KEY`, `MIDTRANS_CLIENT_KEY`, `MIDTRANS_IS_PRODUCTION`. Tanpa server key, `snap/` menjawab 502. Server key tidak pernah dikirim ke klien.
- **Webhook** `POST /api/v1/pembayaran/webhook/`: (1) verifikasi `signature_key` = SHA512(`order_id`+`status_code`+`gross_amount`+server key), salah = 403; (2) status **dicek ulang ke API Midtrans** dan hanya status resmi itu yang dipakai, bukan isi payload; (3) nominal gateway harus sama dengan `total` pesanan (beda = 400, tidak ditandai dibayar); (4) idempoten: hanya pesanan `menunggu_pembayaran` yang berubah. `settlement` atau `capture` + `fraud_status=accept` -> `dibayar`; `expire`/`cancel`/`failure` -> `dibatalkan` + stok kembali. `deny` (kartu ditolak) hanya dicatat di `status_gateway` karena pelanggan masih bisa mencoba kartu lain; pesanannya ditutup oleh job kedaluwarsa bila tidak jadi dibayar. Pembayaran yang masuk setelah pesanan batal hanya dicatat (log warning) dan perlu refund manual.
- Daftarkan URL webhook di dashboard Midtrans (Settings > Payment > Notification URL): `https://<domain-api>/api/v1/pembayaran/webhook/`. Harus bisa dijangkau publik langsung ke Django (bukan lewat login). Untuk uji lokal pakai tunnel (mis. ngrok).
- `pembayaran/<nomor>/sinkron/` dipakai tombol "Cek status pembayaran" dan otomatis sekali setelah jendela Snap ditutup, untuk kasus webhook terlambat.
- Test memakai Midtrans palsu (`orders.midtrans._request` diganti), tanpa jaringan. Uji sandbox sungguhan belum dilakukan: butuh kunci sandbox.

## Pengiriman Biteship

- Konfigurasi (env backend, lihat `.env.example`): `BITESHIP_API_KEY` (kunci uji berawalan `biteship_test.`, produksi `biteship_live.`), `BITESHIP_WEBHOOK_SECRET`, `BITESHIP_WEBHOOK_HEADER`, `BITESHIP_COURIERS`, `TOKO_NAMA`, `TOKO_TELEPON`, `TOKO_ALAMAT`, `TOKO_KODE_POS`. Kunci tidak pernah dikirim ke klien.
- Webhook: daftarkan `https://<domain-api>/api/v1/pengiriman/webhook/` di dashboard Biteship dengan header kustom `X-Mankota-Webhook: <BITESHIP_WEBHOOK_SECRET>` (nama header ikut `BITESHIP_WEBHOOK_HEADER`). Tanpa secret terkonfigurasi, semua webhook ditolak (403). Body kosong (uji registrasi Biteship) dijawab 200.
- Test memakai Biteship palsu (`orders.biteship._request` diganti, fixture di `backend/conftest.py`), tanpa jaringan. **Belum diuji dengan kunci Biteship sungguhan**: bentuk respons mengikuti dokumentasi, cek sekali di mode uji sebelum produksi.
- Kasir (halaman buatan orang lain) cukup memanggil `POST pesanan/<nomor>/pengiriman/`; logika ada di `orders.services.buat_pengiriman`.

## Job kedaluwarsa pesanan

Pesanan yang Snap-nya tidak pernah dibuka tidak menghasilkan notifikasi Midtrans, jadi stoknya harus dilepas oleh job:

```bash
python manage.py batalkan_pesanan_kedaluwarsa
```

Jadwalkan tiap 5-10 menit (cron di server, atau Task Scheduler di Windows). Perintah ini aman dijalankan berulang dan bersamaan dengan webhook: pesanan yang sudah punya transaksi di Midtrans mengikuti status resmi Midtrans (bisa saja sudah dibayar di menit terakhir), gagal menghubungi Midtrans = dilewati dan dicoba lagi, dan stok hanya dikembalikan sekali. Tanpa `MIDTRANS_SERVER_KEY`, semua pesanan akan dilewati.
- Item pesanan menyimpan snapshot nama, harga, SKU.
- Identifikasi varian di katalog publik tetap memakai `sku`/slug. Barcode Code 128 per varian bersifat operasional (label & POS) dan tidak dikirim ke endpoint katalog publik.

## Gambar produk

Model `FotoProduk.gambar` opsional. Jika kosong, frontend menggambar ilustrasi motif (`components/ui/seni-produk.tsx`). Foto asli diunggah lewat API/dashboard admin (rencana `POST /api/v1/katalog/produk/<slug>/foto/`; Django admin tidak dipakai) dan ilustrasi otomatis diganti.

## Belum ada

Halaman Cerita Kami dan Panduan Batik, favorit (tombol hati baru visual), poin loyalitas (teks di checkout hanya tampilan), data kecamatan di luar Solo Raya, refund, header `Idempotency-Key` pada pembuatan pesanan.
