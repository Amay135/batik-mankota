# PRD — Sistem Toko Batik Mankota (E-Commerce + POS + Back Office)

Versi: 1.0 (draft) · Tanggal: 16 Oktober 2026

---

## 1. Ringkasan

Batik Mankota membutuhkan satu sistem terpadu yang menggabungkan **toko online (e-commerce)** dan **toko fisik (kasir/POS)** dengan **satu sumber data stok**. Setiap penjualan di toko fisik langsung mengurangi stok yang tampil di e-commerce, dan sebaliknya. Sistem juga mencakup persediaan, pengadaan dari supplier, keuangan, dan CRM/member.

### Tujuan
1. Stok online dan offline selalu sinkron (tidak ada oversell).
2. Pelanggan bisa menjelajahi katalog tanpa login, dan didorong login untuk melihat detail lengkap.
3. Kasir bisa transaksi cepat dengan scan barcode Code 128 produk.
4. Pemilik/admin melihat laporan penjualan, stok, dan keuangan secara real time.
5. Pelanggan setia terkelola lewat program member.

### Di luar cakupan (v1)
- Aplikasi mobile native (cukup web responsif/PWA).
- Marketplace multi-toko / multi-cabang (disiapkan di arsitektur, belum diaktifkan).
- Akuntansi penuh (jurnal umum, neraca). v1 hanya laporan keuangan usaha sederhana.
- Integrasi marketplace pihak ketiga (Tokopedia, Shopee).

---

## 2. Peran Pengguna (Role)

Hanya **3 role**. Pengunjung yang belum login bukan role, hanya status "tamu".

| Role | Siapa | Ringkasan akses |
|---|---|---|
| **Admin** | Pemilik / manajer toko | Akses penuh semua modul, kelola akun kasir, lihat keuangan & laporan |
| **Kasir** | Penjaga toko | POS, scan barcode, lihat stok, input pelanggan/member di kasir. Tidak bisa lihat keuangan & harga beli |
| **User** | Pelanggan online | Belanja, keranjang, checkout, riwayat pesanan, profil & poin member |
| *(Tamu)* | Pengunjung tanpa login | Landing page + katalog terbatas |

### Matriks hak akses

| Fitur | Tamu | User | Kasir | Admin |
|---|:--:|:--:|:--:|:--:|
| Landing page & katalog ringkas | ✔ | ✔ | ✔ | ✔ |
| Detail produk lengkap (semua varian, status stok, bahan, panduan ukuran, ulasan) | ✘ | ✔ | ✔ | ✔ |
| Keranjang & checkout | ✘ | ✔ | ✘ | ✘ |
| Riwayat pesanan & poin sendiri | ✘ | ✔ | ✘ | ✘ |
| POS (transaksi offline) | ✘ | ✘ | ✔ | ✔ |
| Scan barcode & lihat stok | ✘ | ✘ | ✔ | ✔ |
| Stok opname / penyesuaian stok | ✘ | ✘ | ✘ | ✔ |
| Kelola produk, harga, cetak barcode | ✘ | ✘ | ✘ | ✔ |
| Supplier & purchase order | ✘ | ✘ | ✘ | ✔ |
| Keuangan & laporan | ✘ | ✘ | ✘ | ✔ |
| Kelola pelanggan/member | ✘ | ✘ | lihat & daftar | ✔ |
| Kelola akun & role | ✘ | ✘ | ✘ | ✔ |
| Pengaturan toko (profil & operasional) | ✘ | ✘ | ✘ | ✔ |

---

## 3. Alur Utama

### 3.1 Pelanggan online
1. Buka landing page → klik katalog.
2. Lihat kartu produk: foto, nama, kisaran harga, kategori, label motif. **Stok, varian lengkap, bahan, panduan ukuran, ulasan terkunci** dengan ajakan "Masuk untuk melihat detail lengkap".
3. Daftar / login sebagai User.
4. Pilih varian (ukuran/warna) → keranjang → checkout (alamat, ongkir, pembayaran).
5. Stok **direservasi** saat pesanan dibuat; dilepas jika tidak dibayar dalam batas waktu.
6. Pembayaran sukses → stok resmi berkurang → pesanan diproses admin → dikirim.

### 3.2 Pembeli offline (kasir)
1. Kasir scan barcode Code 128 barang (scanner USB/Bluetooth mode keyboard; kamera opsional) → item masuk keranjang kasir.
2. Opsional: cari/daftarkan pelanggan sebagai member (dapat poin).
3. Pilih metode bayar (tunai / QRIS / transfer / debit) → cetak/kirim struk.
4. **Saat transaksi tersimpan, stok langsung berkurang** dan angka di e-commerce ikut berubah.

### 3.3 Pengadaan
1. Admin buat Purchase Order ke supplier.
2. Barang datang → penerimaan barang (goods receipt) → stok bertambah, label barcode dicetak untuk varian baru.
3. Tagihan supplier tercatat sebagai hutang di keuangan; pelunasan dicatat sebagai pengeluaran.

---

## 4. Kebutuhan Fungsional per Modul

### 4.1 Landing Page & Storefront (publik)
- **F-LP-01** Landing page: hero, koleksi unggulan, produk terbaru, cerita/tentang Batik Mankota, kontak & lokasi toko, CTA daftar/login.
- **F-LP-02** Katalog dengan filter (kategori, motif, rentang harga, ukuran) dan pencarian.
- **F-LP-03** Tamu hanya melihat info ringkas; detail lengkap butuh login (lihat matriks 2).
- **F-LP-04** SEO dasar (judul, meta, URL bersih, sitemap) dan tampilan responsif mobile.
- **F-LP-05** Halaman detail produk tersedia bagi User: varian, status stok (Tersedia / Tinggal sedikit / Habis; angka persis hanya untuk Admin dan Kasir), deskripsi, bahan, perawatan, panduan ukuran, ulasan.

### 4.2 E-Commerce (User)
- **F-EC-01** Registrasi (email + password, verifikasi email), login, lupa password.
- **F-EC-02** Keranjang, wishlist.
- **F-EC-03** Checkout: alamat tersimpan, kalkulasi ongkir, kode voucher, metode bayar.
- **F-EC-04** Pembayaran online via payment gateway (virtual account, QRIS, e-wallet) + opsi ambil di toko.
- **F-EC-05** Status pesanan: menunggu bayar → dibayar → diproses → dikirim → selesai / dibatalkan.
- **F-EC-06** Reservasi stok saat checkout dengan batas waktu (default 1 jam, dapat diatur admin).
- **F-EC-07** Notifikasi email (dan WhatsApp opsional) untuk status pesanan.
- **F-EC-08** Ulasan produk setelah pesanan selesai.

### 4.3 Kasir & Penjualan (POS)
- **F-POS-01** Layar kasir cepat: scan barcode/QR, cari manual, ubah qty, diskon item/total (batas diskon sesuai izin).
- **F-POS-02** Metode bayar: tunai (hitung kembalian), QRIS, transfer, kartu debit; bayar campuran.
- **F-POS-03** Struk (cetak thermal 58/80 mm atau PDF/WhatsApp).
- **F-POS-04** Shift kasir: buka shift (modal awal), tutup shift (rekonsiliasi kas, selisih tercatat). Hanya satu shift terbuka; pengeluaran dari laci dicatat per shift.
- **F-POS-05** Tahan transaksi (hold), batalkan, retur/refund (butuh persetujuan admin).
- **F-POS-06** **Stok berkurang otomatis dan atomik saat transaksi POS disimpan**; transaksi ditolak jika stok tersedia tidak cukup.
- **F-POS-07** Cari/daftarkan member di kasir; poin otomatis bertambah.

### 4.4 Persediaan & Stok (Inventory)
- **F-INV-01** Master produk → varian (SKU unik, ukuran, warna), kategori, motif, foto, harga jual, harga beli. SKU dibuat otomatis dari inisial nama produk + kode warna + ukuran (dapat diedit admin, tidak berubah saat data produk diedit), dan produk baru dapat disimpan bersama banyak foto dalam satu transaksi. Slug produk dibuat otomatis dari nama (unik; slug produk lama tidak berubah saat nama diedit). Kategori, motif, teknik, bentuk, dan warna utama dapat ditambah langsung dari form produk dan tersimpan sebagai master data.
- **F-INV-02** **Barcode Code 128 per varian**: dibuat otomatis dan permanen (tidak berubah saat SKU/harga diedit), unik di seluruh varian, dapat dicetak sebagai label (ukuran label dipilih, cetak massal per produk/penerimaan). QR lama tetap dilayani selama masa transisi.
- **F-INV-03** Buku stok (stock ledger): semua perubahan stok tercatat (masuk, keluar online, keluar POS, retur, opname, penyesuaian) lengkap dengan siapa, kapan, dan referensi dokumen.
- **F-INV-04** Stok opname: hitung fisik vs sistem, selisih menjadi penyesuaian (butuh admin).
- **F-INV-05** Stok minimum & peringatan stok menipis.
- **F-INV-06** Stok tersedia = stok fisik − stok tereservasi. Itulah angka yang ditampilkan ke User.
- **F-INV-07** Opsional: lokasi rak/gudang.

### 4.5 Pengadaan & Supplier (Procurement)
- **F-PRC-01** Master supplier (kontak, alamat, termin bayar).
- **F-PRC-02** Purchase Order: draft → dikirim → diterima sebagian/penuh → selesai/batal.
- **F-PRC-03** Penerimaan barang menambah stok dan mencatat harga beli aktual (dipakai untuk HPP).
- **F-PRC-04** Hutang supplier, jatuh tempo, pelunasan.
- **F-PRC-05** Riwayat harga beli per supplier.

### 4.6 Keuangan & Pelaporan Usaha
- **F-FIN-01** Pencatatan otomatis dari penjualan (online & POS), pembelian, dan pengeluaran operasional.
- **F-FIN-02** Pengeluaran operasional manual (listrik, gaji, sewa, dll.) dengan kategori.
- **F-FIN-03** Kas & bank: saldo per akun, mutasi, rekonsiliasi shift kasir.
- **F-FIN-04** Piutang/hutang sederhana.
- **F-FIN-05** Laporan: penjualan harian/bulanan per channel (online vs offline), laba kotor (pakai HPP), laba rugi sederhana, arus kas, nilai persediaan, produk terlaris, stok menipis, kinerja kasir.
- **F-FIN-06** Ekspor laporan ke Excel dan PDF.

### 4.7 CRM & Member
- **F-CRM-01** Profil pelanggan terpadu (online dan offline digabung lewat nomor HP/email).
- **F-CRM-02** Tingkatan member (mis. Reguler, Silver, Gold) berdasar total belanja.
- **F-CRM-03** Poin: dapat per belanja, tukar sebagai potongan.
- **F-CRM-04** Riwayat belanja dan preferensi (motif/ukuran favorit).
- **F-CRM-05** Voucher/promo, ulang tahun member.
- **F-CRM-06** Segmentasi sederhana (pelanggan pasif, top spender) dan pengiriman kampanye (email/WhatsApp) — fase lanjut.

### 4.8 Administrasi
- **F-ADM-01** Kelola akun Kasir dan Admin; reset password; nonaktifkan akun.
- **F-ADM-02** Pengaturan toko (nama, alamat, logo, pajak, format struk, batas reservasi, aturan poin). Fase 5 baru mencakup profil toko (termasuk logo), jam/hari operasional, dan pemberitahuan toko. Pajak, format struk, batas reservasi, aturan poin, serta kredensial pembayaran belum termasuk; penyedia/kurir pengiriman (Biteship) dan metode pembayaran ditampilkan read-only dari konfigurasi yang sudah dipakai.
- **F-ADM-03** Audit log tindakan sensitif (ubah harga, penyesuaian stok, void/retur, ubah role).
- **F-ADM-19** Data karyawan toko (admin menambah/mengubah; kasir hanya melihat nama) dan absensi masuk/pulang dengan jam server. Karyawan tidak harus punya akun login.

> Registry ID admin: `ADM-xx` memetakan kemampuan PRD (F-ADM-xx → ADM-xx), `SEC-xx` untuk kendali keamanan lintas fitur tanpa fitur PRD. `ADM-02` sengaja tidak dipakai; F-ADM-02 (Pengaturan toko) memakai **ADM-31**, F-INV-01 (Kelola katalog) memakai **ADM-10**. 2FA = **SEC-01**, reset 2FA = **SEC-02**. Ringkasan dashboard admin memakai **ADM-17** (F-FIN-05: penjualan harian dan stok menipis).

---

## 5. Aturan Bisnis Penting

1. **Satu sumber kebenaran stok.** Semua perubahan stok lewat satu layanan inventory dan dicatat di stock ledger; tidak ada kode lain yang mengubah angka stok langsung.
2. **Anti-oversell.** Pengurangan stok memakai transaksi database dengan penguncian baris; jika tersedia < diminta, transaksi gagal dengan pesan jelas.
3. **Stok tersedia = fisik − reservasi.** Pesanan online yang belum dibayar menahan stok sementara; kadaluarsa otomatis melepas reservasi.
4. **Prioritas kasir.** Pembelian fisik di tangan pelanggan tidak boleh kalah dengan reservasi online yang belum dibayar; reservasi online yang belum lunas boleh dilepas oleh sistem bila stok fisik tinggal itu saja (aturan dapat dikonfirmasi pemilik).
5. **Harga beli tersembunyi dari kasir dan user.**
6. **Void/retur** mengembalikan stok lewat entri ledger baru, bukan menghapus riwayat.
7. **Data transaksi tidak dihapus**, hanya dibatalkan/di-void (soft delete).
8. Mata uang Rupiah (IDR), bilangan bulat; zona waktu Asia/Jakarta.
9. Setiap varian punya tepat satu barcode Code 128 permanen (tidak berubah walau SKU/harga berubah). `qr_token` lama dipertahankan selama masa transisi.
10. Tamu dan User tidak pernah melihat jumlah stok persis maupun harga beli. Status stok yang tampil: **0 = Habis**, **1–5 = Tinggal sedikit**, **>5 = Tersedia**. Angka stok persis hanya untuk Admin dan Kasir, termasuk di teks galat.

---

## 6. Barcode & QR Code Produk

- **Barcode utama:** Code 128, nilai 10 digit angka yang dibuat sekali per varian dan tidak pernah dihitung ulang. Unik di seluruh varian (unique constraint DB). Format angka dipilih karena Code 128 subset C memadatkan pasangan digit sehingga barcode tetap lebar di label 40x30 mm.
- **Di kasir:** scanner USB/Bluetooth (mode keyboard) mengirim nilai barcode + Enter → lookup varian → tambah ke keranjang POS. Lookup juga menerima `qr_token` lama dan SKU mentah; barcode diperiksa lebih dulu.
- **Varian nonaktif** tidak bisa dipakai bertransaksi (respons 409 `VARIAN_NONAKTIF`).
- **QR lama (transisi):** `qr_token` tetap disimpan dan endpoint QR tetap ada. QR berisi `https://<domain>/q/<qr_token>`; jangan dihapus sebelum label QR lama habis di lapangan.
- **Di luar kasir (pelanggan scan QR lama):** membuka halaman produk; tamu diarahkan melihat ringkasan dan ajakan login.
- Cetak label: nama, SKU + ukuran, harga, barcode Code 128 + nilai angka; cetak massal dari penerimaan barang atau daftar produk.
- Barcode tidak mengubah stok dan tidak membuat transaksi; ia hanya mencari varian.

---

## 7. Kebutuhan Non-Fungsional

| Area | Target |
|---|---|
| Kinerja | Halaman katalog < 2 dtk (p95); scan → item masuk keranjang kasir < 500 ms |
| Ketersediaan | 99,5% saat jam toko; backup DB harian + uji pemulihan berkala |
| Keamanan | HTTPS, token di cookie HttpOnly, hash password kuat, 2FA admin, proteksi CSRF/XSS/SQL injection, rate limit login, RBAC di server (API), audit log |
| Privasi | Patuh UU PDP: data pelanggan minimal, dapat diekspor/dihapus atas permintaan |
| Kegunaan | Responsif (HP/tablet/desktop), UI kasir ramah layar sentuh, bahasa Indonesia |
| Integritas data | Transaksi atomik, ledger append-only, idempotensi pada pembayaran & POS |
| Skalabilitas | Cukup untuk ribuan SKU dan ratusan transaksi/hari pada satu server; dapat naik tanpa ubah arsitektur |

---

## 8. Integrasi Eksternal

| Kebutuhan | Opsi |
|---|---|
| Payment gateway | Midtrans atau Xendit |
| Ongkos kirim & resi | Biteship (dipilih; JNE, J&T, SiCepat, AnterAja) |
| Email transaksional | SMTP / layanan email |
| WhatsApp (opsional) | WhatsApp Business API / penyedia lokal |
| Printer struk | ESC/POS thermal via browser (WebUSB/print dialog) atau PDF |

---

## 9. Roadmap Rilis

| Fase | Isi | Hasil |
|---|---|---|
| **0. Fondasi** | Setup proyek, autentikasi, 3 role, skema dasar | Login & RBAC berjalan |
| **1. Inventory + barcode** | Produk, varian, stock ledger, barcode Code 128 & cetak label (QR lama masa transisi) | Stok terkelola |
| **2. POS** | Kasir, scan, bayar, struk, shift, stok berkurang | Toko fisik beroperasi |
| **3. Storefront + E-commerce** | Landing, katalog, gating login, keranjang, checkout, reservasi stok, pembayaran | Toko online hidup & sinkron |
| **4. Procurement + Keuangan** | Supplier, PO, penerimaan, hutang, laporan | Laba rugi & kas |
| **5. CRM & Member** | Poin, tier, voucher, segmentasi | Retensi pelanggan |
| **6. Penyempurnaan** | Notifikasi WA, retur lanjut, optimasi, PWA | Siap skala |

---

## 10. Metrik Keberhasilan
- Selisih stok sistem vs fisik saat opname < 2%.
- 0 kasus oversell per bulan.
- Waktu rata-rata transaksi kasir < 60 detik per 3 item.
- ≥ 30% pengunjung katalog yang melihat produk mendaftar/login.
- Laporan penjualan bulanan tersedia otomatis tanpa input manual ganda.

---

## 11. Asumsi & Pertanyaan Terbuka
1. Toko tunggal dulu (satu lokasi). Cabang baru → ditunda.
2. Stack teknologi pada `docs/ARSITEKTUR.md`: backend dan frontend terpisah (Django + DRF + PostgreSQL untuk API, Next.js untuk web). Backend dapat diganti NestJS bila tim lebih nyaman.
3. Perlu konfirmasi pemilik: aturan prioritas kasir vs reservasi online (poin 4 bagian 5), batas diskon kasir, nilai poin, dan lama reservasi.
4. Pajak (PPN) dikenakan atau tidak, dan format struk resmi.
5. Apakah pelanggan online bisa ambil di toko (click & collect)? PRD mengasumsikan ya.
6. Apakah perlu kasir bekerja saat internet putus (offline-first)? PRD v1 mengasumsikan **tidak**; jika perlu, masuk fase 6 (PWA + antrean sinkron).

---

## 12. Status Implementasi Tahap 7 — Pengadaan & Keuangan (9 Des 2026)

### Fitur selesai
- Master pemasok: daftar, tambah, ubah, cari, filter aktif/nonaktif, pagination. Pemasok tidak dihapus; gunakan status nonaktif agar riwayat pembelian tetap utuh.
- Pengadaan: nomor otomatis, draf, ajukan, batal, penerimaan sebagian/penuh, penutupan sisa, detail item, snapshot harga beli, total dihitung backend.
- Penerimaan barang: hanya lewat `procurement.services.terima_barang`; menambah stok via `inventory.add_stock` (ledger `PURCHASE_IN`), atomik dengan `select_for_update`, menolak jumlah melebihi sisa dan penerimaan ganda. PO yang diterima sebagian dapat ditutup; sisa dibatalkan tanpa mengubah histori penerimaan/stok.
- Pengeluaran operasional: nomor otomatis, draf/dikonfirmasi, kategori, metode, filter tanggal/kategori/status, pencarian, pagination. Draf bisa diubah/dihapus; yang dikonfirmasi tidak.
- Dashboard keuangan: ringkasan nilai PO, pembelian diterima, belum diterima, sisa dibatalkan, pengeluaran operasional, grafik, rekap harian/mingguan/bulanan/tahunan, filter periode, ekspor CSV/Excel/PDF.
- Laporan pengadaan, pemasok, pengeluaran, keuangan, penjualan gabungan, dan rekonsiliasi shift memakai mekanisme ekspor yang sama (`?format=csv|xlsx|pdf`).
- Audit log untuk perubahan pengadaan, penerimaan barang, dan pengeluaran.

### Sumber data keuangan (tanpa angka palsu)
- Penjualan: pesanan online dan transaksi POS berstatus dibayar/diproses/dikirim/selesai. Pesanan menunggu pembayaran dan dibatalkan tidak dihitung sebagai omzet.
- Nilai PO: seluruh item yang diajukan; draf dan batal tidak dihitung.
- Pembelian diterima: `Σ qty_diterima × unit_cost`.
- Belum diterima: sisa nilai PO yang masih berjalan (diajukan/diterima sebagian).
- Sisa dibatalkan: sisa nilai PO yang ditutup sebagian.
- Pengeluaran operasional: hanya pengeluaran berstatus dikonfirmasi.
- Omzet transaksi = `SUM(Pesanan.total)` transaksi lunas (memuat ongkir bersih setelah promo). Omzet/penjualan item = `Σ ItemPesanan.harga × jumlah` (snapshot) dan tidak memuat ongkir.
- HPP = `Σ ItemPesanan.unit_cost × jumlah` (snapshot saat transaksi). Laba kotor = penjualan item − HPP; margin = laba kotor ÷ penjualan item × 100%. Snapshot `unit_cost = 0` dianggap belum tersedia: laporan ditandai belum lengkap dan tidak memakai harga modal produk saat ini.
- Arus kas dan pembayaran pemasok belum tersedia sehingga dikembalikan kosong dengan catatan di API. Laporan dihitung query-based dari model transaksi aktual; belum ada event listener atau `finance_transaction`.

### Laporan & rekonsiliasi shift (tahap 4)
- Laporan penjualan gabungan (`/laporan/penjualan-gabungan/`) membaca satu sumber `orders.Pesanan` dengan filter tanggal, channel (`POS`/`ONLINE`), metode pembayaran, status pembayaran, dan nomor pesanan.
- Ringkasan metode pembayaran memisahkan Tunai POS, QRIS POS, Transfer Bank POS, dan Online (Midtrans). Nominal hanya menjumlahkan transaksi berhasil; transaksi belum dibayar/dibatalkan hanya dihitung jumlahnya.
- Rekonsiliasi shift POS memakai transaksi `channel=POS`, `status=dibayar`, `shift` terkait. QRIS dan transfer bank tidak dihitung sebagai uang tunai.
- Kas seharusnya = modal kas awal + penerimaan tunai − pengeluaran kas tunai (`CashExpense`). Selisih kas = kas aktual (`CashShift.counted_cash`) − kas seharusnya. Shift tertutup tidak dapat diubah atau menerima transaksi baru.
- Pengeluaran operasional `finance.Expense` tidak dikurangkan dari laci shift karena tidak terikat ke shift.
- Rekap shift (kasir, riwayat pembukuan, laporan admin, respons tutup shift) dihitung satu sumber di backend (`pos.selectors.rekap_shift_batch`). Kasir hanya dapat mengubah/menutup/menambah pengeluaran pada shift miliknya; admin terverifikasi 2FA dapat menangani semua shift. Penutupan mengunci baris shift, mengabaikan field rekap dari frontend, dan hanya menerima `uang_aktual` non-negatif; waktu dan petugas penutup berasal dari server.
- Pengaturan publik toko (`GET /pengaturan/publik/`) menjadi sumber header/footer/kontak storefront; perubahan admin tercermin tanpa build ulang, dan storefront memakai fallback bila API gagal.

### Batasan integrasi
- Pembayaran/hutang pemasok belum dicatat, sehingga nilai PO tidak sama dengan uang keluar.
- Valuasi stok tetap memakai `Varian.harga_beli` saat ini; hanya laba kotor penjualan yang memakai snapshot `unit_cost`.
- Koreksi penerimaan yang sudah tersimpan belum punya endpoint reversal; gunakan penutupan sisa PO atau penyesuaian stok dengan catatan (ledger tetap append-only).


## 13. Status Penyempurnaan Tahap 6 (25 Des 2026)

### 6.1 Integrasi POS dengan backend
- Layar `/kasir` kini membaca katalog dari `GET /kasir/produk/` (hanya produk & varian aktif, harga jual, stok tersedia `qty_on_hand − qty_reserved`, kategori, pencarian nama/SKU/barcode, paginasi "muat lebih banyak"). Tidak ada lagi `PRODUCTS` statis, keranjang contoh, diskon simulasi, atau nomor transaksi contoh.
- Keranjang memakai data varian dari backend; jumlah dibatasi stok tersedia. Total tampilan hanya informasi; backend menghitung ulang total saat transaksi disimpan.
- `POST /kasir/transaksi/` memakai header `Idempotency-Key` yang dipertahankan saat retry payload sama dan dibuat baru bila payload berubah. Klik ganda dicegah di UI (`sibukRef`) dan backend. Respons `409` (stok kurang, varian nonaktif, shift tidak aktif) ditampilkan dengan pesan backend dan keranjang tidak dihapus.
- Metode POS yang tersedia: tunai, QRIS, transfer bank. Kembalian tunai dihitung backend. QRIS/transfer dicatat lunas setelah kasir mengonfirmasi dana diterima secara manual; **belum ada verifikasi otomatis gateway untuk POS** dan UI menyatakannya.
- Struk diambil dari `GET /kasir/transaksi/{nomor}/struk/` dan dapat dicetak. Riwayat `/kasir/riwayat` membaca `GET /kasir/transaksi/` (pencarian nomor, filter metode, paginasi, detail item, tombol struk); `localStorage` riwayat dihapus.
- Shift, pengeluaran kas, dan pembukuan sudah memakai API sebelumnya dan tidak dihitung ulang di frontend; setelah transaksi sukses rekap shift dimuat ulang dari server.
- Belum tersedia (di luar kontrak POS saat ini): diskon per item/total di POS, hold/simpan transaksi, void/retur POS, kartu debit sebagai metode terpisah (pakai transfer bank), dan mode offline.

### 6.2 Pelanggan & CRM
- Transaksi POS dapat opsional ditautkan ke `crm.Pelanggan` (`pelanggan_id` pada `POST /kasir/transaksi/`, ikut hash idempotensi). Pembelian tamu tetap didukung (`pelanggan=null`).
- Di layar kasir tersedia pencarian pelanggan (`GET /pelanggan/?q=`) dan pendaftaran pelanggan baru (`POST /pelanggan/`), memakai endpoint CRM yang sama. Riwayat pesanan pelanggan (`GET /pelanggan/{id}/pesanan/`) menampilkan pesanan POS dan online.
- Daftar pelanggan admin mendapat filter `segmentasi=bertransaksi|belum` (berdasarkan jumlah pesanan berhasil) di samping pencarian dan sortir. Tidak ada tier/poin/voucher; pelanggan tidak digabung otomatis hanya karena nama sama.

### 6.3 Ekspor laporan
- `GET /laporan/{nama}/ekspor/?format=csv|xlsx|pdf` (default CSV) untuk: `penjualan`, `penjualan-gabungan`, `produk-terlaris`, `nilai-stok`, `stok-menipis`, `pengadaan`, `supplier`, `pengeluaran`, `keuangan`, `shift`, `absensi`.
- Semua angka berasal dari selector laporan yang sama dengan dashboard (filter periode/channel/metode/status/kategori/pencarian sama). File memuat nama toko, judul laporan, periode, waktu pembuatan (Asia/Jakarta); ringkasan nominal berformat Rupiah; baris detail memakai angka bulat agar bisa dihitung di Excel.
- Excel dibuat sebagai OOXML minimal tanpa dependensi baru (terbaca Excel/LibreOffice/openpyxl); PDF memakai ReportLab yang sudah ada. Ekspor disusun di memori (cukup untuk volume saat ini; pindah ke streaming bila ekspor rutin puluhan ribu baris).
- Endpoint tetap `IsAdmin` (admin + 2FA). Parameter `?format=` aman karena `URL_FORMAT_OVERRIDE` DRF dinonaktifkan.

### 6.4 Notifikasi
- App `apps.notifications`: notifikasi internal per pengguna (belum dibaca/dibaca, tautan ke pesanan/riwayat), endpoint `GET /notifikasi/`, `POST /notifikasi/{id}/baca/`, `POST /notifikasi/baca-semua/`. Lonceng tersedia di header dashboard admin, kasir, dan storefront (semua role hanya melihat notifikasinya sendiri).
- Peristiwa: pesanan online baru (admin), pembayaran berhasil (admin + pembeli), pesanan dibatalkan (admin + pembeli, termasuk kedaluwarsa), diproses/dikirim/selesai (pembeli), pembuatan & pembaruan pengiriman (admin), transaksi POS berhasil (kasir).
- Idempotensi memakai `(user, key)` unik per peristiwa; webhook/retry duplikat tidak membuat notifikasi ganda. Pembuatan notifikasi memakai savepoint dan kegagalannya hanya di-log sehingga transaksi tetap tersimpan.
- Email hanya dikirim bila `EMAIL_HOST` diisi (SMTP), dijadwalkan `on_commit`, dan kegagalannya tidak menggagalkan transaksi/notifikasi internal. Tanpa SMTP tidak ada email. WhatsApp bisnis, push, dan SMS belum terintegrasi.

### 6.5 UI/UX
- Keadaan memuat, kosong, dan galat (dengan tombol coba lagi) ditambahkan pada katalog kasir, keranjang, riwayat, struk, pemilih pelanggan, dan lonceng notifikasi.
- Dialog konfirmasi pembayaran menegaskan metode non-tunai belum diverifikasi gateway; tombol sibuk/disabled mencegah klik ganda; tombol ekspor tersedia dalam tiga format di laporan penjualan, gabungan, shift, keuangan, pengeluaran, pengadaan, pemasok, produk terlaris, nilai stok, stok menipis, dan rekap absensi.
- Tidak ada redesign besar; warna, tipografi, dan komponen mengikuti tampilan yang sudah ada.
- Catatan: E2E `dasbor.spec.ts` sudah diperbarui pada Tahap 7: menguji 17 menu admin termasuk tautan Pesanan (ADM-33) dan tidak ada lagi penanda "Segera".

---

## 14. Audit dan Finalisasi Tahap 7 (26 Des 2026)

### Perbaikan yang diterapkan
- **Izin/keamanan:** `GET /kasir/shift/` untuk kasir hanya mengembalikan shift miliknya (pembuka atau akun karyawan tertaut); admin terverifikasi 2FA tetap melihat semua. `Idempotency-Key` POS terikat ke kasir pembuat (key sama milik kasir lain = 409 `IDEMPOTENCY_KEY_KONFLIK`). Reset password oleh admin mencabut semua sesi akun target. `PATCH /auth/saya/` menormalkan email huruf kecil dan menolak duplikat case-insensitive. `client_ip` hanya memakai `X-Forwarded-For` bila env `TRUST_PROXY_HEADERS=True` (default `False`). `config.settings.prod` menolak `SECRET_KEY` kosong/placeholder, menambah HSTS 1 tahun dan `Referrer-Policy`; `next.config.ts` menambah `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, dan mematikan `X-Powered-By`.
- **Ketahanan cache:** `config.cache.RedisCacheAman` membungkus backend Redis agar kegagalan koneksi tidak membuat request 500 (katalog, pengaturan publik, login, dan simpan produk tetap jalan). Galat dicatat di log dengan jeda 60 detik. Kebijakan fail-open untuk auth/throttle/2FA pada bagian ini **diganti** pada bagian 15: cache publik tetap fail-open, tetapi login/2FA/throttle fail-closed.
- **Performa:** serializer shift meng-cache hasil rekap per objek (sebelumnya rekap diulang hingga sembilan kali); daftar shift dibatasi 100 terbaru. Halaman detail produk Next.js dan `penggunaSaatIni` memakai React `cache()` sehingga fetch yang sama dalam satu request tidak diulang.
- **Frontend:** error boundary global `src/app/error.tsx`; E2E `dasbor.spec.ts` menguji 17 menu admin termasuk Pesanan (ADM-33), bukan angka lama 16.

### Temuan yang belum ditutup / batasan
- **CSP ketat** dan **Argon2** sudah ditutup pada bagian 15 (Tahap 7.8).
- Daftar pesanan milik pembeli (`GET /pesanan/`) belum berpaginasi; laporan dengan rentang tanggal `custom` belum dibatasi panjang rentangnya (khusus admin).
- Gambar produk masih `<img>` biasa (belum `next/image`/CDN); sitemap dan `loading.tsx` per rute belum ada. `components/kasir/data.ts` dan `riwayat-context.tsx` (mock lama) tidak diimpor tetapi masih disimpan menunggu izin penghapusan.
- Integrasi Midtrans, Biteship, dan email diuji memakai klien palsu/SMTP console; belum diuji dengan kredensial sandbox/produksi nyata. Sentry, Xendit, object storage S3/R2, Dockerfile produksi, dan pipeline CI lengkap belum tersedia.
- Fitur POS lanjutan (diskon, hold, void/retur, offline), member/poin/voucher, serta arus kas/hutang/pembayaran pemasok belum diimplementasikan (sesuai batasan tahap sebelumnya).

### Hasil verifikasi (26 Des 2026)
- Backend: `python manage.py check` lulus (0 isu); `python manage.py makemigrations --check --dry-run` → `No changes detected`; `ruff check .` → `All checks passed`; `ruff format --check .` → 8 file lama belum terformat (tidak diubah agar diff tetap terarah; semua file baru sudah diformat). `pytest` penuh di PostgreSQL test database terpisah: **580 passed** (19 menit; termasuk 1 test probe performa sementara yang kemudian dihapus; suite proyek saat ini 579 test). Test upload gambar yang dijalankan terpisah setelah penyuntingan terakhir: 11 passed.
- Frontend: `npm run typecheck` lulus; `npm test` → 23 file, 86 test lulus; `npm run build` lulus; `npm run gen:api` lulus (tipe tersinkron).
- E2E Playwright (mock API + Next dev): **52 passed** (3,7 menit). Pada run pertama saat bersamaan dengan pytest, 1 test login sempat timeout (flaky); run bersih lulus semua. E2E memakai mock API, bukan backend/DB nyata; integrasi backend diuji pytest.
- Pengukuran performa (probe sementara di PostgreSQL test DB; dataset 12 produk/24 varian/10 pesanan online lunas/5 transaksi POS; satu request APIClient): katalog tamu cache dingin 6 query/429 ms, cache hangat 0 query/1,1 ms; detail tamu dingin 4/22,5 ms, hangat 0/0,9 ms; katalog kasir 6/33,4 ms; riwayat POS kasir 5/29,1 ms; shift kasir 6/24,0 ms; ringkasan dashboard admin 9/30,4 ms; laporan penjualan gabungan 10/85,1 ms; laporan keuangan 7/40,6 ms; laporan shift admin 6/30,8 ms; ekspor CSV gabungan 10/44,4 ms; ekspor XLSX keuangan 8/44,3 ms. Angka waktu termasuk overhead test client dan bukan benchmark beban.
- Migrasi: tidak ada migrasi baru. Migrasi untracked yang sudah ada sebelumnya hanya diterapkan pada database uji (`test_mankota`, lalu dihapus); database pengembangan/utama `mankota` tidak dimigrasikan atau diubah.

---

## 15. Penutupan Temuan Keamanan dan Verifikasi Final (Tahap 7.8, 26 Des 2026)

### Perubahan
- **Redis & throttle (fail-closed):** `config.cache.RedisCacheAman.tersedia()` + `cache_tersedia()` mendeteksi Redis mati dengan operasi baca nyata. Login, daftar, reset password, 2FA (throttle + lockout `periksa_kode_2fa`), dan throttle endpoint provider eksternal menolak dengan `503 CACHE_KEAMANAN_TIDAK_TERSEDIA` saat Redis mati; saat Redis pulih, throttle aktif kembali. Cache publik (`katalog`, `pengaturan/publik`, QR, tarif ongkir) tetap fail-open sehingga storefront tetap jalan. `config/settings/prod.py` menolak `REDIS_URL` kosong.
- **CSP:** `frontend/src/middleware.ts` + `src/lib/csp.ts` memasang CSP per request dengan nonce; root layout dinamis (`headers()`). Produksi tanpa `unsafe-inline`/`unsafe-eval` di `script-src`; host Midtrans Snap diizinkan di `script-src`, `connect-src`, `frame-src`; `style-src` memakai `'unsafe-inline'` untuk atribut style React dan overlay Snap; `NEXT_PUBLIC_API_URL` absolut ditambahkan ke `connect-src`/`img-src`; dev menambah `'unsafe-eval'` + websocket HMR.
- **Argon2:** `argon2-cffi>=23.1` ditambahkan ke `requirements/base.txt`; `PASSWORD_HASHERS` memakai Argon2 lebih dulu dengan PBKDF2 sebagai fallback. Hash PBKDF2 lama tetap bisa login dan otomatis di-upgrade saat login (tanpa reset password manual).
- **Throttle provider eksternal:** scope per pengguna/IP (fail-closed): `ongkir` 20/menit, `keranjang` 60/menit, `checkout` 10/menit, `snap`/`sinkron`/`pembatalan`/`pengiriman` 10/menit, `lacak` 30/menit. Webhook pembayaran/pengiriman tidak di-throttle.
- **Perbaikan race UI:** debounce pencarian `pesanan.tsx` tidak lagi membuat objek filter baru saat nilai sama, sehingga klik paginasi cepat tidak ter-reset ke halaman 1 (ditemukan lewat E2E).

### Verifikasi akhir (26 Des 2026)
- Backend: `pytest` penuh 588 test di PostgreSQL test database terpisah → **588 passed** (27:03); `ruff check .` lulus; `manage.py check` 0 isu; `makemigrations --check --dry-run` → `No changes detected`.
- Frontend: `npm run typecheck` lulus; `npm test` → 24 file, **89 test lulus**; `npm run build` lulus; Playwright **52 passed** (4,6 menit, termasuk E2E 17 menu admin). Build produksi diverifikasi menyajikan `Content-Security-Policy` dengan nonce dan semua `<script>` memakai nonce.
- Backup/restore (PostgreSQL sementara, data sintetis/demo): `pg_dump -Fc` (180.499 byte, 400 entri TOC, SHA256 cocok kontainer↔host `a6f571…cc99`), `pg_restore --exit-on-error` ke DB terpisah, jumlah data 9 tabel kunci identik, 6 cek relasi yatim = 0, ORM Django membaca relasi & login akun hasil restore (hash Argon2) berhasil. DB sementara dihapus setelah uji; database utama `mankota` tidak disentuh.
- Sisa risiko/batasan: alur Midtrans Snap nyata belum diuji dengan kredensial sandbox (CSP mengizinkan host resmi; E2E memakai mock); `style-src` masih `'unsafe-inline'`; seluruh halaman kini dirender dinamis karena nonce; temuan lain di bagian 14 tetap berlaku.

---

## 16. Production Readiness & Deployment Audit (Tahap 8, 26 Des 2026)

**Status:** belum siap produksi penuh — kode dan dokumentasi siap dengan catatan, tetapi konfigurasi server, migrasi pending, dan verifikasi sandbox Midtrans/Biteship masih harus diselesaikan manual.

### Temuan yang ditutup
- **Guard konfigurasi prod (`config/settings/prod.py`):** menolak start bila `DATABASE_URL` kosong/bukan PostgreSQL (sebelumnya bisa fallback SQLite), `ALLOWED_HOSTS` kosong/`*`, `CSRF_TRUSTED_ORIGINS` kosong/bukan https/`*`, `CORS_ALLOWED_ORIGINS` bukan https/`*`, `SITE_URL` bukan https publik. HSTS includeSubDomains + preload aktif; `SESSION_COOKIE_HTTPONLY=True` eksplisit; `CONN_HEALTH_CHECKS=True`.
- **Logging & monitoring:** `LOGGING` console dengan `LOG_LEVEL`, middleware `X-Request-ID` + filter log `[request_id]`, log penolakan webhook signature/secret, log galat HTTP/jaringan Midtrans & Biteship tanpa kunci/payload, log email tidak lagi memuat alamat penerima; error boundary frontend mencatat `console.error`. `SENTRY_DSN` belum diimplementasikan (rekomendasi di `docs/DEPLOYMENT.md`).
- **Midtrans:** `status_transaksi()` kini menangani HTTP 404 transaksi belum ada sebagai `None` (sebelumnya HTTPError menjadi `GatewayError`, berisiko job kedaluwarsa melewati pesanan tanpa transaksi selamanya); diuji unit.
- **Dokumentasi:** `docs/DEPLOYMENT.md` (topologi, env vars, reverse proxy termasuk kewajiban melayani `/media/` saat `DEBUG=False`, Redis/job, logging, rollback, langkah manual sandbox) dan `docs/BACKUP_RESTORE.md` (jadwal/retensi/offsite/enkripsi/uji restore/pemulihan). README, CLAUDE.md, ARSITEKTUR, MARKETPLACE, PESANAN, `.env.example` disinkronkan.

### Status per area
- **Konfigurasi prod:** guard aktif; env produksi belum diisi; `DEBUG=False`, cookie Secure/HttpOnly/SameSite Lax, HTTPS redirect, HSTS 1 tahun, CSP nonce (script ketat; `style-src 'unsafe-inline'` masih diperlukan).
- **Redis & job:** tidak ada Celery; job `batalkan_pesanan_kedaluwarsa` wajib dijadwalkan cron/systemd timer tiap 5 menit; Redis wajib prod; Redis mati → cache publik fail-open, auth/throttle/2FA fail-closed 503.
- **Midtrans/Biteship:** semua alur diuji dengan klien palsu; **belum dapat diverifikasi** dengan kredensial sandbox (tidak tersedia di environment). Checklist manual di `docs/DEPLOYMENT.md` §8.
- **Database/backup:** SOP tersedia; restore teruji di Tahap 7.8 (DB sementara, hash cocok, relasi 0 yatim, ORM/login berhasil); database utama tidak disentuh.
- **Deployment:** belum ada Dockerfile/Nginx/pipeline; topologi manual + contoh Nginx didokumentasikan. `/media/` harus dilayani proxy/storage. `API_INTERNAL_URL` dibaca saat build Next.
- **Migrasi:** `makemigrations --check` bersih, tetapi 6 file migrasi masih untracked dan wajib di-commit + diterapkan ke DB produksi setelah backup: `audit 0006–0008`, `notifications 0001`, `orders 0005–0006`, `pos 0003`.
- **Keamanan secret:** tidak ditemukan secret di file tracked; `.env`/`.env.*` diabaikan; `.env.example` hanya placeholder.

### Verifikasi (26 Des 2026)
- Backend: `pytest` penuh → **600 passed** (18:44) di PostgreSQL test DB terpisah; `ruff check .` → All checks passed; format file yang diubah bersih; `manage.py check` 0 isu; `manage.py check --deploy` dengan env dummy → 0 peringatan `security.*`, tersisa 27 peringatan skema `drf_spectacular` (tidak memblokir).
- Frontend: `npm run typecheck` lulus; `npm test` → 24 file, **89 test lulus**; `npm run build` lulus; Playwright → **52 passed** (3,0 menit, mock API).
- Integrasi nyata (Midtrans/Biteship/email/SMTP/domain/SSL) **belum diuji**; tidak ada transaksi/order produksi atau biaya nyata yang dibuat.

### Pekerjaan manual wajib sebelum rilis
1. Commit perubahan & 6 migrasi untracked ke branch/PR (tanpa atribusi AI), review, merge.
2. Siapkan VPS/layanan: PostgreSQL 16 privat (SSL), Redis privat, volume `media/`, Gunicorn systemd, `next build` dengan `API_INTERNAL_URL`, `next start`, Nginx/Caddy HTTPS + aturan `/api/` dan `/media/`.
3. Isi `backend/.env` produksi (semua variabel wajib di `docs/DEPLOYMENT.md` §5) dan env frontend; `collectstatic`; backup awal; `migrate`; `buat_admin` + aktifkan 2FA.
4. Isi kredensial **sandbox** Midtrans & Biteship, jalankan checklist manual `docs/DEPLOYMENT.md` §8 (termasuk popup Snap nyata, webhook HTTPS, retry, 404/expired, idempotensi, resi/tracking), baru ganti ke kunci produksi.
5. Konfigurasikan SMTP bila email dikehendaki; uji kirim.
6. Jadwalkan backup harian + offsite/terenkripsi + uji restore berkala; jadwalkan job kedaluwarsa + alert.
7. Pasang monitoring eksternal/uptime + alert (Redis, job, disk, DB); evaluasi Sentry/GlitchTip bila disetujui; health check endpoint direkomendasikan.
8. Uji rollback aplikasi dan prosedur restore di staging; batasi akses SSH/firewall.

---

## 17. Staging Environment Setup & Verification (Tahap 10, 26 Des 2026)

**Status:** staging **lokal** terisolasi sudah disiapkan dan diuji nyata; **staging publik belum selesai** karena server/VPS, domain, DNS, dan SSL publik tidak tersedia. Detail lengkap, daftar kebutuhan, dan langkah manual ada di [docs/STAGING.md](STAGING.md).

### Yang diverifikasi
- **Isolasi:** Docker Compose terpisah (`mankota-staging`): PostgreSQL 16 `mankota_staging`, Redis 7 berpassword, media `...\mankota-staging\media`, backend salinan kode memakai `config.settings.prod` + Gunicorn 2 worker, Caddy lokal (CA internal) + Next.js production di host. Database development `mankota`, Redis dev, dan `backend/media` tidak berubah. Tidak ada modul `config.settings.staging` baru.
- **Migrasi:** `makemigrations --check --dry-run` bersih; 57 migrasi diterapkan hanya ke `mankota_staging`; `manage.py check` 0 isu; trigger `inventory_stockmovement_append_only`, constraint/index penting, dan seed `AtributProduk` (15) terverifikasi. Backup pra-migrasi dibuat lebih dulu.
- **Redis:** cache publik tersimpan di Redis staging; throttle auth (10→429) dan provider `ongkir` (20→429); Redis mati → katalog/pengaturan publik tetap 200 (fail-open), login/daftar/2FA/throttle provider & keranjang 503 `CACHE_KEAMANAN_TIDAK_TERSEDIA`; pulih → aktif kembali (23 pemeriksaan lulus).
- **HTTPS/reverse proxy/media (lokal):** HTTP→HTTPS 308, HSTS, cookie `Secure`/`HttpOnly`/`SameSite=Lax`, CSRF tertutup untuk POST/PATCH terautentikasi, CSP nonce tanpa `unsafe-inline`/`unsafe-eval` di `script-src`, `/api/*` → Gunicorn, `/media/*` → volume media, upload foto dummy + akses ulang berhasil, traversal tidak membocorkan berkas.
- **Temuan deployment:** `API_INTERNAL_URL` langsung ke Gunicorn HTTP gagal karena `SECURE_SSL_REDIRECT=True` (SSR 301 ke HTTPS); solusi loopback reverse proxy yang menyetel `X-Forwarded-Proto: https` terbukti. `docs/DEPLOYMENT.md` §3 diperbarui.
- **Backup/restore:** `backup-staging.sh` (pg_dump -Fc + tar media + SHA256 + verifikasi + rotasi 7); dump DB 190.725 byte / 385 entri TOC, 8 berkas media; restore ke DB sementara: 43 tabel & jumlah baris kunci identik, relasi yatim 0, ORM/`rekonsiliasi_stok` 439 varian cocok, hash media cocok; DB sementara dihapus, backup disimpan.
- **Aplikasi:** 115 pemeriksaan fungsional lulus — admin (2FA, dashboard, produk, stok, pengaturan, pesanan, laporan + ekspor CSV/XLSX/PDF, karyawan, akun, audit), kasir (shift, scan, tunai/QRIS/transfer simulasi, idempotensi, struk, riwayat, pengeluaran, tutup shift dengan rekap benar), pembeli (registrasi, katalog gating tamu vs login, keranjang, tujuan, halaman Next). **Checkout tertunda 502** karena kredensial Biteship sandbox tidak tersedia; Midtrans/Biteship/email belum diuji.

### Batasan & kebutuhan sebelum UAT publik
- Belum ada VPS/server staging, domain/subdomain + DNS, sertifikat SSL publik, kredensial sandbox Midtrans/Biteship, SMTP, scheduler job kedaluwarsa, backup terjadwal/offsite, monitoring/health endpoint aplikasi, dan uji browser nyata.
- **Tahap 10 belum selesai penuh** dan **belum layak UAT menyeluruh** sampai kebutuhan di `docs/STAGING.md` §11 disediakan dan diverifikasi. Staging lokal layak untuk uji internal terbatas (admin, kasir, keamanan, stok, backup/restore).
- Catatan keamanan yang tidak diubah: `LoginView`/`RegisterView` memakai `authentication_classes=[]` sehingga POST tamu tidak melewati CSRF DRF; perlu ditinjau terpisah di luar Tahap 10.

---

## 18. Security Hardening & Integration Remediation (Tahap 11.5, 27 Des 2026)

**Status:** temuan kode yang dapat diperbaiki tanpa layanan eksternal sudah ditutup dan teruji dengan klien palsu; integrasi nyata Midtrans/Biteship/SMTP tetap **BLOCKED** (belum ada kredensial sandbox valid, webhook HTTPS publik, atau persetujuan kirim email). Tidak ada commit/push, tidak ada migrasi ke database development/production.

### Perbaikan
- **CSRF login/daftar:** `LoginView`/`RegisterView` memakai `CsrfWajib` (turun dari `SessionAuthentication`) yang selalu memeriksa token + Origin walau pengguna anonim; tanpa token/Origin asing = 403, token valid = 200/201 + cookie sesi `HttpOnly; SameSite=Lax`. `GET /auth/csrf/` selalu merotasi token; frontend `api()` menyegarkan token lalu mengulang POST **sekali** bila menerima 403 CSRF (tidak ada retry tanpa batas). Endpoint auth terautentikasi tetap diperiksa CSRF lewat `SessionAuthentication`; webhook tetap tanpa sesi/CSRF dengan signature/secret.
- **Biteship:** respons `POST /orders` wajib berupa objek JSON dengan `id` dan `courier.tracking_id` (dan bukan `success:false`); respons 200 tidak lengkap/JSON non-objek menjadi galat ambigu (`menunggu_biteship` dipertahankan). Webhook `delivered` tidak lagi menulis `status_kirim=delivered` dari payload — tracking resmi harus mengonfirmasi `delivered` dulu, baru `status_kirim=delivered` dan pesanan `selesai`; tanpa `tracking_id` status tidak berubah; webhook ganda tidak menambah riwayat/notifikasi. Ping body kosong dijawab 200 tanpa secret (tidak mengubah data); payload berisi data tetap wajib secret.
- **Midtrans:** webhook tanpa `MIDTRANS_SERVER_KEY` atau dengan kunci yang tidak sesuai mode (`SB-` = sandbox) ditolak 403 (bukan 502); Snap juga 502 bila kunci server/client tidak sesuai mode. `order_id` status resmi harus cocok dengan nomor pesanan. Pembayaran masuk setelah pesanan batal/kedaluwarsa tidak mengubah status/stok, tetapi menandai `Pesanan.perlu_refund`, menyimpan `id_transaksi`/metode, mencatat riwayat, dan mengirim notifikasi `manual_refund` ke admin (idempoten); ditampilkan sebagai "Perlu refund manual" di dashboard pesanan (admin API + UI).
- **SMTP:** `EMAIL_TIMEOUT` (default 10 detik, env) membatasi koneksi/operasi SMTP. Kegagalan email tetap hanya di-log sebagai jenis galat (tanpa alamat email/password) dan tidak membatalkan transaksi; tidak ada retry email otomatis sehingga operasi idempoten tidak menggandakan email.
- **Operasional:** endpoint health `GET /api/v1/health/` (DB `SELECT 1` + cache/Redis; 200/503 `{"status": ...}` tanpa detail) dan liveness Next `GET /health`. SOP backup/restore menegaskan verifikasi checksum sebelum restore; `docs/DEPLOYMENT.md` menambah prosedur rollback migrasi darurat. Job `batalkan_pesanan_kedaluwarsa` sudah ada dan teruji (termasuk kegagalan putaran tidak mematikan mode `--ulangi`), tetapi **penjadwalan belum aktif** (perlu cron/systemd timer/Task Scheduler di server). Redis mati/pulih sudah teruji (publik fail-open, auth/throttle/2FA fail-closed 503, pulih otomatis).

### Migrasi baru (belum diterapkan ke DB dev/prod)
- `orders 0007_pesanan_perlu_refund`: `AddField` `perlu_refund` Boolean default `False` (reversibel; rollback menghapus tanda refund yang sudah tercatat).
- `notifications 0002_alter_notification_kind`: menambah pilihan `manual_refund` (tidak mengubah data/skema kolom di PostgreSQL).
- Diterapkan hanya pada database uji terisolasi saat pytest; pemilik perlu backup lalu `migrate` setelah persetujuan.

### Verifikasi (27 Des 2026)
- Backend: `pytest` penuh di database uji PostgreSQL → **638 passed** (21:54); `manage.py check` 0 isu; `makemigrations --check --dry-run` → `No changes detected`; `ruff check .` → All checks passed.
- Frontend: `npm run typecheck` lulus; `npm test` → 25 file, **92 test lulus** (termasuk 3 tes retry CSRF basi); `npm run build` lulus; `npm run gen:api` lulus (`types/api.d.ts` sinkron); Playwright E2E (mock API) → **52 passed**.
- Integrasi nyata: **belum diuji** — Midtrans sandbox (kredensial valid/HTTPS publik), Biteship sandbox (kredensial valid/ping & webhook asli), SMTP nyata (tanpa persetujuan kirim email), dan staging publik tetap BLOCKED. Semua tes provider memakai klien palsu/mock.

---

## 19. Final Remediation & Hardening (Tahap 11.6, 27 Des 2026)

**Status:** SEBAGIAN SELESAI — seluruh temuan kode yang dapat diperbaiki sudah ditangani dan diuji lokal; validasi nyata Midtrans/Biteship/SMTP, webhook publik, staging publik, scheduler aktif, dan monitoring eksternal tetap **BLOCKED** (butuh kredensial/persetujuan pemilik).

### Perbaikan
- **Refund manual Midtrans:** model `Pesanan` menambah `refund_selesai_pada`, `refund_diproses_oleh` (FK admin, `PROTECT`), `refund_catatan` (maks 300) lewat migrasi `orders 0008` (non-destruktif). Endpoint baru `POST /api/v1/admin/pesanan/{nomor}/refund/` (admin + 2FA; body `{catatan}` opsional) dan filter `GET /api/v1/admin/pesanan/?status_refund=perlu|selesai` + detail baru (`id_transaksi`, `refund_*`). Penandaan idempoten: permintaan ulang mengembalikan data sama tanpa menambah riwayat/audit/notifikasi; menyimpan waktu + admin + catatan, menambah riwayat admin dan audit log `manual_refund` (migrasi `audit 0009`); status pesanan tetap `dibatalkan`, stok/pembayaran tidak berubah; penandaan bukan bukti dana sudah dikembalikan Midtrans. UI dashboard pesanan menambah filter status refund, panel/catatan refund, dan tombol "Tandai refund selesai".
- **Biteship:** respons `POST /orders` dibedakan: sukses lengkap (`id` + tracking), sukses tanpa tracking (`id` ada, `courier`/`tracking_id` belum ada → disimpan sebagai dikirim, resi menyusul), ditolak (4xx atau `success:false` tanpa `id` → penanda dilepas), ambigu (timeout/5xx/JSON rusak/tanpa `id`/`success:false` ber-`id`/`courier` rusak → 502, penanda `menunggu_biteship` dipertahankan). Webhook memvalidasi secret, `event` (`order.status`/`order.waybill_id`), `order_id`, kecocokan `courier_tracking_id`, daftar status resmi Biteship (`confirmed`…`delivered`, `cancelled`, `rejected`, `returned`, `courier_not_found`, `disposed`, `scheduled`, `in_transit`, `on_hold`, `return_in_transit`), mencegah status mundur, mengabaikan duplikat/status asing, tidak menulis `delivered` dari payload, dan memverifikasi `GET /trackings/{id}` resmi (respons valid + identitas cocok) sebelum `delivered`/`selesai`. Keterbatasan replay (tanpa signature body/timestamp; `X-Biteship-Delivery-Id` hanya dedupe antar-retry) didokumentasikan beserta mitigasinya.
- **Midtrans:** `config.settings.prod` menolak start bila server/client key hanya satu terisi atau tidak sesuai `MIDTRANS_IS_PRODUCTION` (`SB-` = sandbox). Status `transaction_status` di luar daftar resmi ditolak 400 tanpa mengubah data; status lunas tidak bisa mundur; webhook duplikat tetap mengonsumsi stok sekali; pembayaran terlambat setelah batal tetap ke refund manual. Temuan konfigurasi `.env`: `MIDTRANS_SERVER_KEY`, `MIDTRANS_CLIENT_KEY`, dan `DATABASE_URL` tertulis dua kali; kemunculan terakhir kedua kunci Midtrans kosong sehingga kunci efektif kosong (dan kunci client pertama tidak berawalan sandbox) — tidak diubah karena dilarang; perlu dibersihkan manual.
- **SMTP/notifikasi:** tanpa `EMAIL_HOST`, backend email memakai `dummy` (bukan `console`) agar isi/alamat email tidak bocor ke log; produksi menolak console backend. Email tetap dikirim sinkron di `on_commit` dengan `EMAIL_TIMEOUT`; tidak ada antrean/retry (Celery belum tersedia) dan keterbatasannya didokumentasikan. Kegagalan SMTP hanya di-log sebagai jenis galat tanpa PII/secret dan tidak membatalkan transaksi (diuji untuk gagal/timeout/koneksi/auth/idempoten).
- **Scheduler:** job `batalkan_pesanan_kedaluwarsa` tetap memakai lock + cek ulang status (aman diulang/bersamaan, reservasi dilepas sekali, pesanan lunas tidak dibatalkan); tiap putaran mencatat ringkasan hasil, kegagalan single-run keluar non-nol, kegagalan `--ulangi` dicatat jenis galatnya tanpa pesan sensitif. Dokumentasi cron/systemd/Task Scheduler Windows (tanpa menjalankan ganda) ditambahkan di `docs/PESANAN.md` & `docs/DEPLOYMENT.md`.
- **Health & monitoring:** `GET /api/v1/health/live/` (liveness Django), `GET /api/v1/health/ready/` + alias lama `GET /api/v1/health/` (readiness DB + Redis, 200/503 tanpa detail), `GET /health` (liveness Next). Kegagalan readiness dicatat (`db=... cache=...`, tanpa secret); pola log monitoring (provider, email, job, webhook, refund) didokumentasikan. Tidak ada layanan monitoring eksternal dipasang.
- **Backup/restore & migrasi:** SOP backup/restore diperkuat (checksum, offsite/retensi, verifikasi restore, migrasi destruktif wajib backup + persetujuan, rollback dapat menghapus kolom/data, nomor rollback `orders 0007/0006`, `notifications 0001`, `audit 0008`). `docs/STAGING.md` mencatat 4 migrasi pending staging (total 61; staging 57) dan rencana penerapannya setelah backup + persetujuan; staging tidak dimigrasikan.
- **Migrasi baru:** `orders 0008_pesanan_refund_catatan_pesanan_refund_diproses_oleh_and_more` dan `audit 0009_alter_auditlog_action` (untracked, belum di-commit; wajib di-commit sebelum rilis). Keduanya non-destruktif (AddField nullable/blank + AlterField pilihan).

### Verifikasi (27 Des 2026)
- **Backend:** `pytest` penuh di database uji PostgreSQL terpisah (`--create-db`) → **672 passed** (19:38). `manage.py check` → 0 isu; `makemigrations --check --dry-run` → `No changes detected`; `ruff check .` → All checks passed. Test refund manual (8), Biteship/Midtrans hardening, health, guard konfigurasi prod, dan scheduler lulus.
- **Frontend:** `npm run typecheck` lulus; `npm test` → 25 file, **92 test lulus**; `npm run build` lulus; `npm run gen:api` (via Python env proyek) sinkron; Playwright penuh (mock API) → **53 passed** (termasuk alur filter + tandai refund manual).
- **Migrasi (DB sementara di container PostgreSQL staging, terpisah dari `mankota_staging`):** 61 migrasi diterapkan, 0 pending; `manage.py check` 0 isu; kolom `perlu_refund` + 3 kolom refund terverifikasi; uji baris lama: rollback `orders 0008` menghapus kolom refund (baris pesanan tetap) lalu terapkan ulang berhasil dengan `refund_catatan=''`; DB sementara dihapus. Migrasi tidak dijalankan ke DB development/production/staging utama.
- **Backup/restore (staging dibackup read-only, restore ke DB sementara terpisah):** `pg_dump -Fc` 200.461 byte, 385 entri TOC, SHA256 OK; restore `--no-owner --no-privileges --exit-on-error` sukses; jumlah 43 tabel & data kunci identik (users 32, produk 56, varian 439, stok 439, mutasi 392, pesanan 20, item 20, audit 51, notifikasi 44); relasi yatim 0; DB sementara + dump sementara dihapus; `mankota_staging` tidak diubah (tetapi belum memuat migrasi Tahap 11.5/11.6).
- **BLOCKED / belum terverifikasi:** Midtrans sandbox/produksi nyata (tidak ada kunci valid; `.env` duplikat), Biteship API/webhook nyata dari internet (tidak ada kunci/akses publik; hanya mock), SMTP nyata (tidak ada persetujuan kirim email; hanya mock SMTP), server/domain/SSL staging publik, scheduler/backup terjadwal aktif, monitoring eksternal, dan peluncuran staging setelah migrasi. Semua pengujian provider/SMTP yang lulus memakai klien palsu/mock.

---

## 20. Final Remediation & CI Hardening (Tahap 13A, 27 Des 2026)

**Status:** temuan kode yang dapat ditutup lewat kode sudah diperbaiki dan diuji lokal; integrasi nyata Midtrans/Biteship/SMTP, perbaikan manual duplikasi `.env`, dan staging publik tetap **BLOCKED** (butuh kredensial/persetujuan pemilik). Tidak ada deployment, migrasi ke database development/staging/produksi, perubahan `.env`, commit, atau push.

### Perbaikan
- **Validasi konfigurasi Midtrans:** `config.settings.prod` dan klien runtime memvalidasi pasangan server/client key (bersama-sama atau kosong), mode sandbox/produksi, dan prefix sandbox `SB-` (kontrak resmi Midtrans; kode tidak memaksa prefix produksi selain bukan `SB-`). Konfigurasi tidak lengkap, tercampur, atau salah mode ditolak dengan pesan aman tanpa nilai kunci; kedua kunci kosong = pembayaran online nonaktif (Snap 502 dengan pesan jelas). `MIDTRANS_SERVER_KEY` hanya di backend; frontend hanya menerima `client_key` lewat API Snap. Test matrix mencakup key kosong, pasangan sandbox/sandbox, produksi/produksi, tercampur, mode tidak sesuai prefix, dan konfigurasi tidak lengkap.
- **Validasi mode Biteship:** menambah setting `BITESHIP_IS_PRODUCTION` (default `False`, `.env.example` diperbarui). Prefix resmi Biteship `biteship_test.` (uji) dan `biteship_live.` (produksi) divalidasi di `config.settings.prod` (saat start) dan di `orders.biteship._api_key()` sebelum request provider; key kosong/prefix tak dikenal/mode tidak cocok ditolak tanpa membocorkan nilai key dan tanpa memanggil jaringan.
- **Kedaluwarsa & pembatalan pesanan:** pesanan tanpa Snap token/transaksi Midtrans (`snap_token`, `id_transaksi`, `status_gateway` kosong) ditutup lokal oleh pembeli maupun job kedaluwarsa tanpa memanggil Midtrans, melepas reservasi lewat `inventory.services` sekali saja, idempoten. Pesanan dengan jejak Midtrans tetap memeriksa status resmi; Midtrans tak terjangkau/timeout = dilewati dan reservasi dipertahankan; status pending = ditunda; settlement/capture diterapkan sebagai lunas; status 404 resmi = transaksi belum ada lalu ditutup lokal. Locking baris + cek ulang status/jejak menangani Snap token yang terbit bersamaan, webhook bersamaan, pembatalan duplikat, dan pelepasan reservasi ganda. Pembayaran terlambat setelah batal tetap ditandai `perlu_refund` (tidak mengubah status/stok).
- **Audit reset password staf:** `accounts.services.reset_password` kini atomik (dalam `transaction.atomic()` bersama perubahan password dan pencabutan sesi) dan mencatat `AuditLog` action `password_reset` berisi aktor, referensi internal target (`entity="User"`, `entity_id=pk`), IP, waktu otomatis, serta `before`/`after` status perubahan tanpa password/token/kredensial. Hanya admin terverifikasi 2FA yang dapat mereset akun staf; kasir/user/tamu dan target non-staf ditolak.
- **CI GitHub Actions (`.github/workflows/repo-checks.yml`):** mempertahankan pemeriksaan private-files, atribusi AI, dan gitleaks; menambah job `backend` (PostgreSQL 16 service, Django check, `ruff check`, `makemigrations --check --dry-run`, full `pytest`), `frontend` (`npm ci`, typecheck, Vitest, production build; Node 20 + cache npm), dan `api-contract` (generate OpenAPI + tipe ke `$RUNNER_TEMP`, lalu `diff` dengan `frontend/src/types/api.d.ts`; gagal bila tidak sinkron tanpa mengubah file kerja). Tidak bergantung pada secret tambahan; pemeriksaan yang belum dijalankan di CI didokumentasikan (Playwright E2E, `bandit`, `npm audit`, `ruff format --check`, layanan nyata Midtrans/Biteship/SMTP). Workflow divalidasi YAML lokal dan langkah generate/diff diuji lokal.
- **Dokumentasi:** `docs/STAGING.md` diperbarui (staging lokal vs publik, status konfigurasi tersedia/tidak tersedia/belum diverifikasi tanpa mengklaim isi `.env`, 5 migrasi pending = 4 dari audit terakhir + migrasi audit baru, prosedur backup sebelum migrasi, prosedur sinkronisasi kode + build ulang frontend, endpoint health). `docs/DEPLOYMENT.md`, `docs/MARKETPLACE.md`, `docs/PESANAN.md`, `docs/ARSITEKTUR.md`, `CONTRIBUTING.md`, dan `backend/.env.example` disinkronkan. `frontend/src/types/api.d.ts` di-generate ulang (enum action audit menambah `password_reset`); `daftar-audit.tsx` menampilkan label "Reset password".
- **Audit file legacy:** `frontend/src/components/kasir/data.ts`, `frontend/src/components/kasir/riwayat-context.tsx`, dan direktori kosong `backend;C` tidak diimpor/direferensi (termasuk dynamic import/test/dokumen selain catatan riwayat); direkomendasikan dihapus setelah persetujuan pemilik. Belum ada yang dihapus pada tahap ini.

### Migrasi baru
- `audit 0010_alter_auditlog_action`: menambah pilihan action `password_reset` (AlterField, non-destruktif; tidak mengubah data/skema kolom di PostgreSQL). Belum diterapkan ke database development/staging/produksi.

### Verifikasi Tahap 13A
- **Backend:** `python manage.py check` → 0 isu; `python manage.py makemigrations --check --dry-run` → `No changes detected`; `ruff check .` → All checks passed; test konfigurasi + audit reset password (85 passed); suite pesanan/kedaluwarsa (`test_pembatalan_pesanan`, `test_ongkir_midtrans`, `test_reservasi_online`, `test_keamanan_transaksi`) → **105 passed** (20:37); full `pytest` di database uji PostgreSQL terisolasi (`test_mankota`, bukan `mankota`) → **717 passed** (27:49).
- **Frontend:** `npm run typecheck` lulus; `npm test` → 25 file, **92 test lulus**; `npm run build` lulus; generate tipe API ke file sementara dan `diff` dengan `src/types/api.d.ts` sinkron; Playwright (mock API) → **53 passed** (5,7 menit).
- **Keamanan data:** tidak ada migrasi ke database development/staging/produksi, tidak ada perubahan `.env`, tidak ada commit/push, tidak ada panggilan nyata ke Midtrans/Biteship/SMTP.
- **BLOCKED / belum terverifikasi:** duplikasi kunci di `backend/.env` harus diperbaiki manual oleh pemilik (aplikasi tidak menulis ulang `.env`); integrasi nyata Midtrans/Biteship/SMTP sandbox; server/domain/SSL staging publik; scheduler/backup terjadwal aktif; monitoring eksternal. Seluruh test provider memakai mock/fake tanpa jaringan.
