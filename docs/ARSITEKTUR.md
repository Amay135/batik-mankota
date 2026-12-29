# Arsitektur — Sistem Toko Batik Mankota

Versi: 1.1 (rencana B: backend dan frontend terpisah) · Pendamping `docs/PRD.md`

---

## 1. Prinsip Arsitektur

1. **Dua aplikasi, satu kontrak.** Backend (API) dan frontend dibangun dan di-deploy terpisah, berkomunikasi hanya lewat REST API yang terdokumentasi (OpenAPI).
2. **Backend = satu-satunya sumber kebenaran.** Aturan bisnis, stok, uang, dan izin ada di backend. Frontend hanya menampilkan dan mengirim data; tidak pernah dipercaya untuk keamanan.
3. **Satu sumber kebenaran stok.** POS dan e-commerce memakai layanan inventory yang sama di satu database. Tidak ada "sinkronisasi antar sistem".
4. **Ledger append-only.** Stok dan keuangan dicatat sebagai entri yang tidak diubah; saldo adalah hasil turunan.
5. **Idempoten dan atomik.** Operasi uang dan stok dalam transaksi database dengan kunci idempotensi.
6. **Monolit modular di backend.** Satu aplikasi Django, satu database, banyak modul. Bukan microservices.

---

## 2. Pilihan Teknologi

### Backend (`backend/`)

| Lapisan | Pilihan | Alasan |
|---|---|---|
| Bahasa & framework | **Python 3.12 + Django 5** | ORM, auth, migrasi, sesi |
| API | **Django REST Framework (DRF)** | Serializer, permission, throttling, pagination |
| Dokumentasi API | **drf-spectacular** (OpenAPI 3) | Skema dipakai frontend untuk generate tipe TypeScript |
| Auth | **Sesi Django + CSRF** (cookie `sessionid` HttpOnly) | Tanpa token di JavaScript; aman dari pencurian token lewat XSS |
| Hash password | Argon2 (`argon2-cffi`), fallback PBKDF2 | Kuat terhadap brute force; hash lama tetap login dan di-upgrade otomatis |
| Anti brute force | Throttle DRF + lockout berbasis cache (Redis) | Batasi percobaan login/2FA per IP dan kunci akun setelah gagal berulang |
| 2FA admin | TOTP sendiri (`apps/accounts/totp.py`) | Lindungi akun paling berkuasa tanpa dependensi tambahan |
| CORS | `django-cors-headers` | Hanya origin frontend |
| Database | **PostgreSQL 16** | Transaksi, `SELECT … FOR UPDATE`, constraint |
| Tugas latar | Management command + cron/Task Scheduler | Kadaluarsa reservasi (`batalkan_pesanan_kedaluwarsa`); Celery belum dipasang |
| Cache / throttle | Redis via `config.cache.RedisCacheAman` | Wajib di produksi; cache publik fail-open, auth/throttle/2FA fail-closed saat Redis mati |
| Barcode Code 128 | `reportlab.graphics.barcode.code128` (sudah terpasang) | Generate SVG/PNG/PDF tanpa dependensi baru |
| QR lama (transisi) | `qrcode` + `Pillow` | Tetap melayani label lama |
| Laporan | `ReportLab` (PDF) + OOXML minimal via stdlib `zipfile` (XLSX) | Ekspor; `openpyxl` belum dipakai |
| Pengujian | `pytest-django` (data uji dibuat langsung) | Alur stok dan izin wajib teruji; `factory_boy` belum dipakai |

### Frontend (`frontend/`)

| Lapisan | Pilihan | Alasan |
|---|---|---|
| Framework | **Next.js 15 (App Router) + TypeScript** | SSR untuk SEO katalog, routing, rewrite API same-origin |
| UI | **React 19** | Komponen dipakai ulang |
| Styling | **Tailwind CSS** | Responsif cepat |
| Komponen | **shadcn/ui** (Radix) | Tabel, dialog, form untuk dashboard dan kasir |
| Data fetching | Server Components (halaman publik) + fetch client + state lokal di komponen; `QueryClientProvider` (TanStack Query) terpasang di dashboard tetapi hook query belum dipakai | Sederhana; cache tamu dikelola backend |
| Form & validasi | Input terkendali + validasi server; React Hook Form tersedia, Zod terpasang tetapi belum dipakai di komponen | Validasi utama selalu di serializer backend |
| Klien API | Tipe dari `openapi-typescript` (generate dari skema backend) | Tipe selalu sinkron dengan API |
| Scan barcode | Scanner USB/Bluetooth (mode keyboard, akhiran Enter) + input manual; kamera opsional | Tidak butuh izin kamera untuk scanner fisik |
| Grafik | SVG/CSS kustom | Dashboard laporan (Recharts tidak dipakai) |
| Pengujian | Vitest (logika/util) + **Playwright** (alur kasir, checkout, dashboard) | Alur kritis end-to-end |

### Infrastruktur

| Kebutuhan | Pilihan |
|---|---|
| Kontainer | Docker Compose untuk PostgreSQL 16 & Redis 7 (lokal) | Backend/frontend dijalankan langsung; Dockerfile produksi belum ada |
| Reverse proxy | Nginx atau Caddy (HTTPS otomatis) |
| Edge | Cloudflare (DNS, WAF, anti-DDoS) |
| Foto produk | Penyimpanan lokal `MEDIA_ROOT` (S3/R2 belum diimplementasikan) |
| Pembayaran | Midtrans atau Xendit (webhook) |
| Ongkir/resi | Biteship (dipilih) |
| Pemantauan | `SENTRY_DSN` sudah ada di env; integrasi Sentry belum dipasang |
| CI | GitHub Actions |

> Windows + Anaconda: backend `conda create -n mankota python=3.12`; frontend butuh Node.js 20+ (`node -v`); PostgreSQL dan Redis lewat Docker Desktop. Uji konkurensi stok **wajib** di PostgreSQL.

---

## 3. Gambaran Sistem

```mermaid
flowchart LR
    subgraph Klien
        T[Tamu / User - Browser]
        K[Kasir - Tablet/PC + scanner]
        A[Admin - Browser]
    end

    T --> CF[Cloudflare]
    K --> CF
    A --> CF
    CF --> PX[Nginx / Caddy]

    PX -->|mankota.id| W[Next.js<br/>frontend]
    PX -->|api.mankota.id| API[Django + DRF<br/>backend]

    W -->|fetch server-side<br/>& dari browser| API

    API --> PG[(PostgreSQL)]
    API --> R[(Redis)]
    API --> S[(Object Storage<br/>foto & barcode)]
    R -. opsional .-> WK[Job cron/Task Scheduler<br/>batalkan_pesanan_kedaluwarsa]
    WK --> PG

    API <--> PGW[Payment Gateway]
    API <--> SHP[Ongkir/Resi API]
    WK --> EM[Email / WhatsApp]
```

Domain yang disarankan: `mankota.id` (frontend) dan `api.mankota.id` (backend). Satu domain induk **memudahkan cookie `SameSite=Lax`** dan menghindari kerumitan lintas situs.

---

## 4. Struktur Repo (monorepo, dua aplikasi)

```
mankota/
├── backend/                      # Backend Django
│   ├── config/                   # settings (base/dev/prod), urls, cache.py
│   ├── apps/
│   │   ├── accounts/             # User kustom, role, auth sesi, 2FA
│   │   ├── catalog/              # Product, Variant (SKU, barcode, QR token lama), kategori, motif
│   │   ├── inventory/            # Stock, StockMovement, reservasi, opname  ← INTI STOK
│   │   ├── pos/                  # shift, pembayaran offline, struk
│   │   ├── orders/               # keranjang, checkout, pesanan, pembayaran, pengiriman
│   │   ├── procurement/          # supplier, PO, penerimaan barang
│   │   ├── finance/              # pengeluaran operasional (rekening & hutang belum)
│   │   ├── crm/                  # pelanggan (member, poin, voucher belum)
│   │   ├── reports/              # laporan & ekspor
│   │   ├── audit/                # audit log
│   │   ├── notifications/        # notifikasi internal (idempoten, email opsional)
│   │   └── store/                # pengaturan toko
│   ├── tests/
│   └── requirements/ (base, dev)
├── frontend/                     # Frontend Next.js
│   ├── src/
│   │   ├── app/
│   │   │   ├── page.tsx          # redirect ke /koleksi
│   │   │   ├── (auth)/           # masuk, daftar
│   │   │   ├── verifikasi-2fa/   # verifikasi TOTP admin
│   │   │   ├── (akun)/           # katalog publik, produk/[slug], checkout, pesanan, profil [user]
│   │   │   ├── q/                # redirect QR lama ke produk
│   │   │   ├── kasir/            # POS terintegrasi backend                    [kasir, admin]
│   │   │   └── dashboard/        # dashboard, pesanan, produk, inventaris, laporan, keuangan, pengadaan, karyawan, absensi, pelanggan, akun, audit, pengaturan [admin]
│   │   ├── components/ (ui/ dari shadcn, fitur/)
│   │   ├── lib/ (API client, auth helper, format Rupiah)
│   │   └── types/api.d.ts        # DIGENERATE dari OpenAPI, jangan diedit manual
│   └── tests/ e2e/
├── docs/                         # PRD.md, ARSITEKTUR.md
├── docker-compose.yml
└── CLAUDE.md
```

### Aturan dependensi (backend)
- `inventory` tidak bergantung pada `pos`/`orders`; keduanya **memanggil** `inventory.services`.
- `reports` dan `finance` saat ini **membaca** model transaksi (`orders`, `procurement`, `finance`) lewat selector (query-based). Event-driven `finance_transaction` belum diterapkan; jangan menambah listener hanya untuk menyesuaikan dokumen.
- Akses data modul lain lewat `services.py`/`selectors.py`, bukan impor model sembarangan.
- View DRF tipis; logika di `services.py`.

---

## 5. Model Data Inti

### 5.1 Ringkasan entitas

```mermaid
erDiagram
    USER ||--o| CUSTOMER : "punya profil"
    PRODUCT ||--|{ VARIANT : "memiliki"
    VARIANT ||--|| STOCK : "saldo"
    VARIANT ||--o{ STOCK_MOVEMENT : "riwayat"
    VARIANT ||--o{ ORDER_ITEM : "dijual"
    ORDER ||--|{ ORDER_ITEM : "berisi"
    ORDER ||--o{ PAYMENT : "dibayar"
    CUSTOMER ||--o{ ORDER : "membeli"
    CUSTOMER ||--o{ POINT_LEDGER : "poin"
    CASH_SHIFT ||--o{ ORDER : "transaksi POS"
    SUPPLIER ||--o{ PURCHASE_ORDER : "dipesan"
    PURCHASE_ORDER ||--|{ PO_ITEM : "berisi"
    PURCHASE_ORDER ||--o{ GOODS_RECEIPT : "diterima"
    GOODS_RECEIPT ||--|{ STOCK_MOVEMENT : "menambah stok"
    ORDER ||--o{ STOCK_MOVEMENT : "mengurangi stok"
    ORDER ||--o{ STOCK_RESERVATION : "menahan stok"
    VARIANT ||--o{ STOCK_RESERVATION : "ditahan"
```

### 5.2 Tabel kunci

| Tabel | Kolom penting |
|---|---|
| `accounts_user` | id, email (unik), phone, password_hash, **role** (`admin`/`kasir`/`user`), is_active, otp_enabled |
| `catalog_product` | id, name, slug, category_id, motif_id, type, technique, shape, main_color, description, material, care, is_published |
| `catalog_atributproduk` | id, type (`teknik`/`bentuk`/`warna`), name, slug, sort_order, is_active — master untuk pilihan yang dapat ditambah dari form produk |
| `catalog_variant` | id, product_id, **sku (unik)**, size, color, price, cost_price, **barcode (10 digit, unik, tetap)**, qr_token (unik, tetap, transisi), is_active |
| `inventory_stock` | variant_id (PK), **qty_on_hand**, **qty_reserved**, min_stock, version — `CHECK (qty_on_hand >= 0 AND qty_reserved >= 0 AND qty_reserved <= qty_on_hand)` |
| `inventory_stockmovement` | id, variant_id, type (`PURCHASE_IN`, `POS_OUT`, `ONLINE_OUT`, `RETURN_IN`, `ADJUST`, `OPNAME`), qty_delta (+/−), ref_type, ref_id, actor_id, note, created_at — **append-only** |
| `inventory_stockreservation` | id, variant_id, order_id, qty, expires_at, status (`ACTIVE`/`CONSUMED`/`RELEASED`/`EXPIRED`) |
| `inventory_stockopname` | id, status (`DRAFT`/`APPLIED`), note, actor_id, created_at, applied_at |
| `inventory_stockopnameitem` | id, opname_id, variant_id, system_qty (snapshot), counted_qty, unik `(opname_id, variant_id)` |
| `orders_pesanan` | id, nomor (unik), **channel** (`ONLINE`/`POS`), user_id (pembeli online), kasir_id (POS), pelanggan_id, shift_id, status, metode_bayar, subtotal, ongkir, promo_ongkir, diskon, total, idempotency_key (unik), idempotency_hash, batas_bayar, dibuat |
| `orders_itempesanan` | pesanan_id, varian_id, nama, slug, sku, warna, ukuran, harga (snapshot), unit_cost (snapshot HPP), jumlah |
| `orders_riwayatstatuspesanan` | pesanan_id, status_sebelum, status_sesudah, sumber, aktor_id, catatan, dibuat |
| `pos_cashshift` | id, employee_id, holder_name, opened_by_id, closed_by_id, opened_at, closed_at, opening_cash, counted_cash, is_open |
| `pos_cashexpense` | id, shift_id, amount, description, recorded_by_id, created_at |
| `pos_employee`, `pos_attendance` | data karyawan (boleh tertaut akun kasir/admin) dan absensi harian (check_in/out, status, recorded_by) |
| `procurement_supplier` | id, nama, kontak, telepon, email, alamat, catatan, aktif, dibuat |
| `procurement_purchaseorder` | id, nomor (unik), supplier_id, tanggal, status (`draft`/`diajukan`/`diterima_sebagian`/`ditutup`/`selesai`/`dibatalkan`), catatan, total, dibuat_oleh |
| `procurement_purchaseorderitem` | pesanan_id, varian_id, qty, qty_diterima, unit_cost (snapshot), unik `(pesanan_id, varian_id)` |
| `procurement_goodsreceipt` | id, nomor (unik), pesanan_id, tanggal, catatan, dibuat_oleh |
| `procurement_goodsreceiptitem` | penerimaan_id, item_id, qty, unik `(penerimaan_id, item_id)` |
| `finance_expense` | id, nomor (unik), tanggal, kategori, deskripsi, nominal, metode, status (`draft`/`dikonfirmasi`), catatan, dibuat_oleh, dikonfirmasi_oleh/pada |
| `crm_pelanggan` | id, nama, telepon (unik bila diisi), email, alamat, catatan, dibuat, diperbarui |
| `store_storesettings` | id (selalu 1), nama_toko, logo, deskripsi, alamat, kota, provinsi, kode_pos, telepon, email, jam_buka, jam_tutup, hari_operasional, pengumuman, diperbarui |
| | `audit_auditlog` | actor_id, action, entity, entity_id, before, after, ip, created_at |
| `notifications_notification` | id, user_id, kind, title, message, link, key, is_read, created_at; unik `(user, key)` |

Pesanan online dan POS memakai **satu tabel `orders_pesanan`** dengan `channel`, sehingga laporan gabungan cukup satu query.

Tahap 3 (pelanggan) direalisasikan sebagai `crm_pelanggan` (nama, telepon, email, alamat, catatan, dibuat, diperbarui) dan `orders_pesanan.pelanggan_id` (nullable, `ON DELETE PROTECT`). Statistik dan riwayat dihitung langsung dari pesanan, bukan snapshot. `tier`, `points_balance`, dan `crm_pointledger` belum dibuat karena fitur member belum masuk lingkup.

---

## 6. Alur Kritis

### 6.1 Penjualan POS mengurangi stok e-commerce

```mermaid
sequenceDiagram
    participant K as Kasir (Next.js /kasir)
    participant A as API (DRF)
    participant I as inventory.services
    participant DB as PostgreSQL
    participant W as Web (Next.js)

    K->>A: GET /kasir/varian/{barcode}/ (hasil scan barcode)
    A-->>K: data varian (nama, harga, stok)
    K->>A: POST /kasir/transaksi/ (Idempotency-Key)
    A->>DB: BEGIN
    A->>I: consume_direct(items, ref=order)
    I->>DB: SELECT stock ... FOR UPDATE
    alt tersedia (on_hand - reserved) >= qty
        I->>DB: UPDATE stok + INSERT stockmovement(POS_OUT)
        A->>DB: INSERT order(channel=POS) + payment
        A->>DB: COMMIT
        A-->>K: 201 + struk
        Note over A,W: Cache tamu 60 dtk di API; bukan ISR Next.js
    else tidak cukup
        A->>DB: ROLLBACK
        A-->>K: 409 stok tidak cukup
    end
```

Setelah COMMIT, API katalog langsung menghitung `qty_on_hand − qty_reserved` dari tabel yang sama. Halaman Next.js meminta data ke API per request (`cache: "no-store"`); cache 60 detik untuk tamu ada di API dan diinvalidasi lewat versi katalog (6.4). Badge stok di halaman detail user diambil tanpa cache.

**Kebijakan konflik stok POS vs reservasi online:** POS hanya boleh menjual stok tersedia (`qty_on_hand − qty_reserved`). POS tidak boleh mengambil stok yang sudah direservasi pesanan online yang belum dibayar dan tidak otomatis membatalkan pesanan online. Konsekuensinya, stok yang ditahan pesanan online (sampai dibayar, dibatalkan pembeli, atau dilepas job kedaluwarsa) tidak terlihat tersedia bagi kasir; bila kasir harus menjualnya, pesanan online terkait harus dibatalkan/ditunggu kedaluwarsa lebih dulu.

### 6.2 Checkout online dengan reservasi

1. `POST /api/v1/pesanan/` dengan header `Idempotency-Key` wajib → transaksi: kunci baris `Keranjang` pembeli, cek ulang idempotensi, hitung ulang ongkir/harga/diskon di server, kunci baris stok (`inventory.services.reserve`, urutan id), cek `qty_on_hand − qty_reserved`, `qty_reserved += qty`, buat `StockReservation(ACTIVE, expires_at = batas_bayar)`, order `menunggu_pembayaran`. Semua dalam satu `transaction.atomic()`; gagal di titik mana pun = rollback tanpa reservasi yatim.
2. `POST /api/v1/pembayaran/<nomor>/snap/` (baris pesanan dikunci selama pembuatan token) → frontend membuka Snap Midtrans.
3. Webhook `POST /api/v1/pembayaran/webhook/` (signature SHA512 diverifikasi; status **dicek ulang** ke API Midtrans dan nominal dicocokkan; baris pesanan dikunci `select_for_update`) → bila resmi `settlement`/`capture+accept`, reservasi `CONSUMED`, `qty_on_hand −= qty`, `qty_reserved −= qty`, ledger `ONLINE_OUT` satu kali, order `dibayar`. Bila `expire`/`cancel`/`failure` → `release`, reservasi `RELEASED`/`EXPIRED`, order `dibatalkan`.
4. Job `python manage.py batalkan_pesanan_kedaluwarsa` (cron/Task Scheduler tiap 5–10 menit; Celery beat belum dipasang) menutup pesanan lewat `batas_bayar`: pesanan tanpa Snap token/transaksi Midtrans ditutup lokal tanpa memanggil Midtrans; pesanan dengan jejak Midtrans memeriksa status resmi di luar kunci lebih dulu, lalu baris pesanan dikunci dan status dicek ulang. Pesanan dengan jejak Midtrans tidak dibatalkan saat Midtrans tak terjangkau (dilewati, dicoba lagi); status pending ditunda; Snap token yang terbit bersamaan diperiksa dulu. Aman bersamaan dengan webhook/pembatalan; reservasi dilepas paling banyak sekali.
5. Transisi status final tidak bisa dibalik: pesanan lunas tidak turun karena notifikasi terlambat; pesanan batal tidak berubah menjadi lunas (pembayaran setelah batal/kedaluwarsa ditandai `perlu_refund` + riwayat + notifikasi admin untuk refund manual; stok tidak berubah dan tidak negatif). Bila `consume_reserved` gagal, transaksi di-rollback sehingga status tetap `menunggu_pembayaran` dan webhook bisa diulang.

**Idempotensi checkout online:** `Pesanan.idempotency_key` (unique, nullable) dipakai bersama oleh POS dan checkout online; channel dan hash payload (`idempotency_hash`) membedakan keduanya. Key + payload sama mengembalikan pesanan yang sama (HTTP 200, tanpa reservasi baru); key + payload/user/channel berbeda → 409 `IDEMPOTENCY_KEY_KONFLIK`; key kosong/terlalu panjang → 400 `IDEMPOTENCY_KEY_TIDAK_VALID`. Unique constraint DB adalah perlindungan utama; baris keranjang dikunci + cek ulang menangani request bersamaan dari pembeli yang sama, dan jalur `IntegrityError` membaca pesanan pemenang setelah rollback. POS memakai kolom yang sama dengan payload hash sendiri (`pos.services.buat_transaksi_pos`), tidak berubah.

**Idempotensi pengiriman Biteship (6.6):** `buat_pengiriman` mengklaim baris dengan penanda `biteship_order_id = "menunggu_biteship"` (di-commit sebelum panggilan jaringan) sehingga klik ganda/request bersamaan tidak membuat dua shipment. Respons sukses wajib berisi `id` order dan `courier.tracking_id`; respons 200 tanpa field itu dianggap ambigu. Penolakan pasti Biteship (4xx) melepas penanda; hasil ambigu (timeout/5xx/respons tidak lengkap) mempertahankan penanda dan menolak retry agar tidak ada shipment kedua (pencocokan manual di dashboard Biteship; lihat `docs/MARKETPLACE.md`). Webhook Biteship memakai secret bersama untuk payload berisi data (body kosong = ping registrasi tanpa efek), menulis status perantara, dan baru menetapkan `status_kirim=delivered`/pesanan `selesai` setelah tracking resmi mengonfirmasi `delivered`; idempoten lewat kunci baris pesanan.

### 6.3 Penerimaan barang

`procurement.services.terima_barang(pesanan_id, items)` → satu transaksi: kunci PO + item (`select_for_update`), validasi sisa, `inventory.add_stock(...)` (ledger `PURCHASE_IN`, `ref_type="purchase_order"`), simpan `qty_diterima`, catat `GoodsReceipt`/item, lalu status `diterima_sebagian` atau `selesai`. Penerimaan melebihi sisa ditolak `409`. Harga beli disimpan sebagai snapshot `unit_cost` pada item PO; `Varian.harga_beli` tidak diubah otomatis. Hutang supplier belum dicatat (fase lanjut).

PO yang diterima sebagian dapat ditutup lewat `POST /pengadaan/pesanan/{id}/tutup/` (status `ditutup`). Penutupan hanya mengubah status; `qty_diterima`, `GoodsReceipt`, `StockMovement`, dan stok tidak berubah. Sisa pesanan dianggap dibatalkan dan dilaporkan terpisah dari "belum diterima".

### 6.4 Gating login di katalog + cache

- Backend memakai **serializer bertingkat**: `PublicProductCard` (tamu) vs `FullProductDetail` (login). Tamu tidak pernah menerima data sensitif (bukan sekadar disembunyikan di UI).
- Tamu: foto, nama, kisaran harga, kategori, motif. User: + semua varian, bahan, ukuran, ulasan, **status stok** (Tersedia / Tinggal sedikit / Habis). Angka persis hanya admin/kasir.
- Next.js:
  - Daftar katalog dan kartu publik: Server Component memanggil API dengan cookie diteruskan dan `cache: "no-store"`; cache tamu 60 detik di backend memakai kunci versi katalog.
  - Detail lengkap dan status stok untuk user: `cache: "no-store"` dengan meneruskan cookie sesi ke API.
  - Tombol "Lihat detail lengkap" → `/masuk?next=<url>`; setelah login kembali ke produk.
  - `middleware.ts` hanya mengarahkan UX (cek cookie ada); **penegakan sebenarnya di API**.
- Invalidasi: signal `post_save`/`post_delete` pada model katalog dan `Stock` menaikkan `katalog:versi` di cache, sehingga respons tamu lama tidak dipakai. Route `/api/revalidate` dan ISR Next.js belum ada; `WEB_REVALIDATE_URL`/`REVALIDATE_SECRET` belum dipakai.

### 6.5 Barcode Code 128 (dan QR lama)

- **Barcode utama:** `catalog_variant.barcode`, 10 digit angka, dibuat sekali oleh `generate_barcode()` (default field, `editable=False`), unik lewat constraint DB, divalidasi regex `^\d{10}$`. Dipilih angka karena Code 128 subset C memadatkan pasangan digit sehingga bar tetap lebar di label 40x30 mm.
- **Permanen:** barcode hanya diisi saat varian dibuat; mengedit nama/SKU/harga tidak mengubahnya. Tidak ada endpoint regenerasi.
- **Gambar & PDF:** `apps/catalog/barcode.py` mengubah pola Code 128 dari ReportLab menjadi SVG (`GET /katalog/varian/{id}/barcode/`) dan menggambar batang langsung ke PDF label. Zona sunyi 10 modul di kiri/kanan, tanpa teks menutupi barcode.
- **Scan POS:** scanner USB/Bluetooth mengetik nilai + Enter. Frontend mengekstrak token dari URL `/q/<token>` atau nilai mentah, lalu `GET /kasir/varian/{token}/`. Backend mencari barcode → `qr_token` → SKU; varian/produk nonaktif mengembalikan 409 `VARIAN_NONAKTIF`, tidak ditemukan 404 `VARIAN_TIDAK_DITEMUKAN`. Scan tidak mengubah stok.
- **QR lama:** `qr_token` dan endpoint `GET /katalog/varian/{id}/qr/` dipertahankan; token lama juga diterima endpoint scan POS. Halaman `frontend /q/[token]` sudah ada: memanggil `GET /katalog/qr/{token}/` lalu redirect ke `/produk/{slug}` (slug divalidasi satu segmen). QR boleh dihapus setelah seluruh label fisik lama tidak dipakai dan tidak ada klien yang memanggil endpoint QR; hapus dalam migrasi tersendiri.
- **Label:** PDF `POST /katalog/label/` berisi nama, SKU + ukuran, harga, barcode, dan nilai barcode. Cetak massal per produk atau varian terpilih, maksimal 500 halaman per cetak. Permintaan tanpa varian aktif (produk kosong/nonaktif atau daftar varian kosong) ditolak 400; PDF tidak pernah dibuat dengan 0 halaman. Teks yang melebihi lebar label dipotong dengan elipsis.
- **Deploy/migrasi:** migrasi `catalog.0006_varian_barcode` menambah kolom nullable, mengisi barcode unik untuk semua varian lama, lalu memasang unique constraint. Urutan aman:
  1. Backup database.
  2. Aktifkan maintenance mode atau hentikan traffic tulis yang relevan. **Hentikan semua proses yang bisa membuat varian** (admin/procurement) selama migrasi.
  3. Jalankan `python manage.py migrate` dari backend baru.
  4. Verifikasi `SELECT count(*) FROM catalog_varian WHERE barcode IS NULL` = 0 dan jumlah barcode unik = jumlah varian.
  5. Jalankan `python manage.py check`, `makemigrations --check`, dan test.
  6. Jalankan backend versi baru, lalu `npm run gen:api` dan deploy frontend.
  7. Buka kembali traffic.
  Jangan membuat varian pada langkah 3–5; backend lama yang masih menulis dapat membuat baris `barcode = NULL` dan membuat `AlterField` gagal. Label QR lama tetap berlaku; cetak label barcode bertahap dan hentikan QR setelah label lama habis.

---

## 7. Kontrak API

- Basis: `https://api.mankota.id/api/v1/`, JSON, dokumentasi OpenAPI di `/api/schema/` (terbuka saat `DEBUG=True`; selain itu admin + 2FA).
- Frontend men-generate tipe: `npm run gen:api` (menjalankan `openapi-typescript`). **Perubahan API = regenerate tipe** lalu commit `frontend/src/types/api.d.ts`; CI (`repo-checks.yml` job `api-contract`) menghasilkan skema + tipe ke file sementara dan gagal bila `frontend/src/types/api.d.ts` tidak sinkron.
- Format error seragam: `{"code": "INSUFFICIENT_STOCK", "message": "...", "details": {...}}`.
- Pagination cursor/halaman, filter via query string, urutan eksplisit.
- Endpoint yang membuat order/pembayaran wajib header `Idempotency-Key`.
- **Aturan penamaan route:** nama sumber daya bahasa Indonesia, huruf kecil, tanda hubung bila perlu, tanpa jamak, garis miring di akhir. Prefiks `auth/` dan `audit/` dipertahankan karena sudah dipakai kode.

| Area | Endpoint | Akses | Status |
|---|---|---|---|
| Auth | `GET /auth/csrf/`; `POST /auth/daftar/`, `/auth/masuk/`, `/auth/keluar/`; `GET/PATCH /auth/saya/`; `POST /auth/2fa/setup/`, `/auth/2fa/verify/` | publik / login | sudah ada |
| Akun (admin) | `GET/POST /auth/akun/`, `GET/PATCH /auth/akun/{id}/`, `POST /auth/akun/{id}/reset-password/`, `/auth/akun/{id}/reset-2fa/` | admin (+2FA) | sudah ada |
| Katalog | `GET /katalog/kategori/`, `GET /katalog/motif/`, `GET /katalog/produk/`, `GET /katalog/produk/{slug}/` | tamu (ringkas), login (penuh) | sudah ada |
| Ulasan | `POST /katalog/produk/{slug}/ulasan/`; `PATCH/DELETE /katalog/ulasan/{id}/` | user (pembeli dengan pesanan selesai, milik sendiri) | sudah ada |
| Katalog (kelola) | `GET/POST /katalog/kelola/kategori/` dan `/{id}/`; idem `/motif/`; `GET/POST /katalog/kelola/produk/` dan `/{id}/`; `GET/POST /katalog/kelola/produk/{id}/varian/`; `POST /katalog/kelola/produk/{id}/foto/`; `GET/PUT/PATCH/DELETE /katalog/kelola/varian/{id}/`; `DELETE /katalog/kelola/foto/{id}/`; `GET /katalog/kelola/ulasan/`, `GET/PUT/PATCH /katalog/kelola/ulasan/{id}/`; `GET/POST /katalog/kelola/panduan-ukuran/`, `GET/PUT/PATCH/DELETE /katalog/kelola/panduan-ukuran/{id}/` | admin (+2FA) | sudah ada |
| Katalog (barcode) | `GET /katalog/varian/{id}/barcode/`, `POST /katalog/label/`, `GET /katalog/varian/{id}/qr/` (lama) | admin | sudah ada |
| Keranjang & pesanan | `GET /keranjang/`, `POST /keranjang/item/`, `PATCH/DELETE /keranjang/item/{id}/`, `POST/DELETE /keranjang/voucher/`; `GET/POST /pesanan/` (POST wajib `Idempotency-Key`), `GET /pesanan/{nomor}/`, `POST /pesanan/{nomor}/batalkan/`, `POST /pesanan/{nomor}/pengiriman/`, `GET /pesanan/{nomor}/lacak/` | user (milik sendiri); pengiriman kasir/admin | sudah ada |
| Pembayaran | `POST /pembayaran/{nomor}/snap/`, `POST /pembayaran/{nomor}/sinkron/`, `POST /pembayaran/webhook/` | user (milik sendiri) / gateway (signature) | sudah ada |
| Kasir (POS) | `GET /kasir/varian/{token}/` (barcode/QR/SKU), `GET /kasir/produk/` (katalog jual: produk & varian aktif, stok tersedia), `GET/POST /kasir/shift/` (GET kasir hanya shift miliknya), `PATCH /kasir/shift/{id}/`, `POST /kasir/shift/{id}/pengeluaran/`, `POST /kasir/shift/{id}/tutup/`, `GET/POST /kasir/transaksi/` (POST wajib `Idempotency-Key`, opsional `pelanggan_id`), `GET /kasir/transaksi/{nomor}/`, `GET /kasir/transaksi/{nomor}/struk/` | kasir (shift & transaksi miliknya), admin (+2FA) | sudah ada (void/retur belum) |
| Karyawan & absensi | `GET /kasir/karyawan/`, `POST /kasir/karyawan/`; `GET /kasir/absensi/`, `GET /kasir/absensi/saya/`, `POST /kasir/absensi/masuk/`, `POST /kasir/absensi/pulang/`; `GET/POST /kasir/kelola/karyawan/`, `GET /kasir/kelola/karyawan/jabatan/`, `GET/PATCH /kasir/kelola/karyawan/{id}/`; `GET/POST /kasir/kelola/absensi/`, `GET /kasir/kelola/absensi/ringkasan/`, `GET /kasir/kelola/absensi/rekap/`, `GET/PATCH /kasir/kelola/absensi/{id}/` | kasir (baca/absen), admin (+2FA) untuk kelola | sudah ada |
| Stok | `GET /stok/`, `GET /stok/menipis/`, `GET /stok/mutasi/`; `POST /stok/penyesuaian/`, `GET/POST /stok/opname/`; `GET /stok/opname/{id}/`, `POST /stok/opname/{id}/terapkan/`; `PATCH /stok/{varian_id}/minimum/` | kasir (stok & menipis), admin (+2FA) | sudah ada |
| Pengadaan | `GET/POST /pengadaan/pemasok/`, `GET/PATCH /pengadaan/pemasok/{id}/`; `GET/POST /pengadaan/pesanan/`, `GET/PATCH /pengadaan/pesanan/{id}/`; `POST /pengadaan/pesanan/{id}/ajukan/`, `/batal/`, `/tutup/`, `/terima/`; `GET /pengadaan/pesanan/{id}/penerimaan/` | admin (+2FA) | sudah ada |
| Keuangan | `GET/POST /keuangan/pengeluaran/`, `GET/PATCH/DELETE /keuangan/pengeluaran/{id}/`, `POST /keuangan/pengeluaran/{id}/konfirmasi/` | admin (+2FA) | sudah ada (rekening & hutang belum) |
| Laporan | `GET /laporan/penjualan/` (online), `/laporan/penjualan-gabungan/` (POS + online, HPP, metode pembayaran), `/laporan/shift/`, `/laporan/shift/{id}/` (rekonsiliasi shift), `/laporan/produk-terlaris/`, `/laporan/nilai-stok/`, `/laporan/stok-menipis/`, `/laporan/pengadaan/`, `/laporan/supplier/`, `/laporan/pengeluaran/`, `/laporan/keuangan/`, `/laporan/{nama}/ekspor/?format=csv|xlsx|pdf` (11 laporan, termasuk penjualan-gabungan & shift) | admin (+2FA) | sudah ada |
| Ringkasan dashboard | `GET /laporan/ringkasan/` (KPI hari ini, stok menipis/habis, aktivitas admin) | admin (+2FA) | sudah ada |
| Pelanggan (CRM) | `GET/POST /pelanggan/` (filter `q`, `segmentasi=bertransaksi|belum`, `sortir`, `arah`), `GET/PUT/PATCH/DELETE /pelanggan/{id}/`, `GET /pelanggan/ringkasan/`, `GET /pelanggan/{id}/pesanan/` | admin; kasir (cari/daftar) | sudah ada (tanpa member) |
| Pesanan admin | `GET /admin/pesanan/`, `GET /admin/pesanan/ringkasan/`, `GET /admin/pesanan/{nomor}/`, `POST /admin/pesanan/{nomor}/proses/` | admin (+2FA) | sudah ada |
| Notifikasi | `GET /notifikasi/` (milik sendiri + `jumlah_belum_dibaca`), `POST /notifikasi/{id}/baca/`, `POST /notifikasi/baca-semua/` | semua role login | sudah ada |
| Audit | `GET /audit/` | admin | sudah ada |
| Pengaturan toko | `GET/PATCH /pengaturan/`, `DELETE /pengaturan/logo/`; `GET /pengaturan/publik/` | admin (+2FA); publik (profil) | sudah ada |

### 7.1 Laporan admin (read-only, fase 4)

Semua endpoint laporan hanya `GET` dengan `IsAdmin` (role admin + 2FA). Tidak ada
`POST/PUT/PATCH/DELETE`, tidak mengubah stok, pesanan, harga, atau pelanggan.
Ekspor CSV memakai filter yang sama dengan API dan tidak dibatasi paginasi.

| Laporan | Definisi |
|---|---|
| Penjualan | Omzet = `SUM(orders_pesanan.total)` untuk status `dibayar`, `diproses`, `dikirim`, `selesai`. `menunggu_pembayaran` dan `dibatalkan` tidak dihitung. Rata-rata = omzet ÷ jumlah transaksi (pembagian bulat). Item terjual = `SUM(item.jumlah)` dari pesanan yang sama. Grafik harian untuk rentang < 92 hari, bulanan untuk rentang lebih panjang. |
| Produk terlaris | Satu baris per varian (SKU), dihitung dari snapshot `ItemPesanan` (`harga × jumlah`) pada pesanan berstatus sama. Kontribusi = omzet item ÷ total omzet item periode. Produk batal tidak ikut. |
| Nilai stok | `qty_on_hand × harga_beli` varian saat ini. `qty_reserved` tidak mengurangi nilai; `stok_tersedia = qty_on_hand − qty_reserved` ditampilkan terpisah. Varian dengan `harga_beli = 0` dinilai 0 dan dihitung di `varian_tanpa_harga_modal`; harga jual tidak dipakai sebagai pengganti. |
| Stok menipis | `tersedia <= min_stock` per varian. `menipis` = 1..min_stock, `kritis` = fisik masih ada tetapi seluruhnya terpesan (`tersedia <= 0`), `habis` = `qty_on_hand = 0`. Urut tersedia terendah. |
| Penjualan gabungan (POS + online) | Satu query `orders.Pesanan` dengan filter tanggal (WIB), `channel`, `metode_bayar` (`tunai`/`qris`/`transfer_bank` = POS; `midtrans` = online), `status_bayar` (`lunas`/`menunggu`/`batal`), dan nomor. Ringkasan: jumlah transaksi total/POS/online, omzet (`SUM(total)` hanya status lunas), belum dibayar, dibatalkan, serta grafik harian/bulanan POS vs online. Daftar transaksi dipaginasi dan tidak memuat data pribadi pembeli. |
| HPP & laba kotor | Dari snapshot `ItemPesanan` transaksi lunas: penjualan item = `Σ harga × jumlah`; HPP = `Σ unit_cost × jumlah`; laba kotor = penjualan item − HPP; margin = laba kotor ÷ penjualan item × 100% (Decimal, 2 desimal). Ongkir tidak masuk penjualan item; diskon dan ongkir dilaporkan terpisah dari total transaksi sehingga tidak dihitung ganda. `unit_cost = 0` dianggap snapshot belum tersedia: `hpp_lengkap=false`, `item_tanpa_hpp`/`transaksi_tanpa_hpp` diisi, dan tidak diganti `Varian.harga_beli` saat ini. |
| Metode pembayaran | Dikelompokkan per channel + metode: Tunai POS, QRIS POS, Transfer Bank POS, dan Online (Midtrans). Nominal hanya dari transaksi lunas; transaksi belum dibayar/dibatalkan hanya dihitung jumlahnya. Pembayaran online tidak pernah masuk bucket POS. |
| Rekonsiliasi shift | Per `CashShift`: nama kasir (`holder_name`), waktu buka/tutup, modal awal, total tunai/QRIS/transfer dari `Pesanan` POS berstatus `dibayar` pada shift itu, total penjualan POS, pengeluaran kas tunai (`CashExpense`), kas seharusnya = modal awal + tunai − pengeluaran kas, kas aktual = `counted_cash`, selisih = kas aktual − kas seharusnya. QRIS/transfer tidak dihitung uang tunai; transaksi online tidak pernah masuk. Shift tertutup terkunci di service (tidak bisa diubah/ditambah transaksi). |

Tanggal periode memakai zona waktu `Asia/Jakarta`; batas tanggal dikonversi menjadi
rentang datetime `[awal 00:00, akhir+1 hari 00:00)` agar tidak bergeser akibat UTC.

Keterbatasan v1: laporan penjualan online (`/laporan/penjualan/`), produk terlaris,
dan valuasi stok tetap memakai definisi lamanya (online saja; nilai stok memakai
`Varian.harga_beli` saat ini). Belum ada refund (status batal bukan refund); diskon/ongkir
tidak dialokasikan per item pada laporan produk terlaris. Snapshot HPP 0 (data lama atau
harga beli kosong) ditandai belum lengkap. `finance.Expense` tidak dikurangkan dari kas
laci shift karena tidak terikat ke shift. Laporan dijalankan langsung tanpa cache/tabel
ringkasan harian; tambahkan `daily_sales_summary` bila volume transaksi sudah besar.

**Sumber tunggal rekap shift (tahap 5):** `apps/pos/selectors.py` (`rekap_shift_batch`)
menghitung seluruh angka rekap memakai Decimal: jumlah transaksi, total tunai/QRIS/transfer,
total penjualan, `pengeluaran_kas` (`CashExpense`), `kas_seharusnya = saldo_awal + total_tunai − pengeluaran_kas`,
`kas_aktual = counted_cash`, dan `selisih = kas_aktual − kas_seharusnya`. Fungsi ini dipakai
`GET /kasir/shift/` (serializer kasir) dan `GET /laporan/shift/` + `GET /laporan/shift/{id}/`
(admin), sehingga angka semua halaman konsisten. Hanya `Pesanan` channel `POS` status
`dibayar` yang terikat ke shift ikut dihitung; transaksi online, menunggu, dan batal tidak.
Penutupan (`pos.services.close_shift`) mengunci baris shift dengan `select_for_update`,
menolak shift yang sudah ditutup, menghitung ulang rekap dari database selagi terkunci, dan
mengisi `closed_at`/`closed_by` dari server. Kasir hanya boleh mengubah/menutup/menambah
pengeluaran pada shift miliknya (`opened_by` atau `employee.user`); admin terverifikasi 2FA
boleh menangani semua shift. Body `tutup/` hanya membaca `uang_aktual` (integer ≥ 0); field
rekap lain dari frontend diabaikan.

### 7.2 Pengaturan toko (fase 5, ADM-31)

- Satu baris `store_storesettings` (pk selalu 1) dimuat lewat `apps/store/services.pengaturan_toko()`
  dan dibuat otomatis saat pertama dibaca, jadi default selalu tersedia.
- `GET/PATCH /pengaturan/` hanya untuk admin dengan 2FA. `PATCH` parsial; logo diproses ulang
  dengan Pillow (JPEG/PNG/WEBP, maksimal 5 MB) dan dihapus lewat `DELETE /pengaturan/logo/`.
  Perubahan disimpan di database dan tidak menyentuh pesanan, stok, atau pembayaran.
- Zona waktu **tidak** disimpan per toko: sistem tetap memakai `TIME_ZONE = Asia/Jakarta`.
  Jam/hari operasional dan pemberitahuan bersifat informatif, belum membatasi transaksi.
- Biaya pengiriman dan metode pembayaran ditampilkan **read-only** dari sumber yang sudah
  dipakai (`BITESHIP_COURIERS`, `GRATIS_ONGKIR_MIN`, `Pesanan.Metode`). Tidak ada konfigurasi ganda
  dan tidak ada toggle metode yang tidak berefek. Kredensial gateway tetap di environment.
- `GET /pengaturan/publik/` (AllowAny) hanya mengembalikan profil toko yang aman untuk
  storefront: nama, logo, deskripsi, alamat, kontak, jam/hari operasional, pemberitahuan.
  Tidak ada nilai admin, pengiriman, pembayaran, atau kredensial.
- Respons publik di-cache singkat lewat `store.services.data_publik` (60 detik) dan
  diinvalidasi (`segarkan_publik`) setelah admin menyimpan pengaturan atau menghapus logo,
  jadi perubahan langsung terlihat dan tidak bergantung build ulang frontend.
- Katalog tamu (`GET /katalog/produk/`, `GET /katalog/produk/{slug}/`) di-cache 60 detik
  dengan kunci `katalog:{versi}:{path}`; versi naik lewat signal saat model katalog atau
  `Stock` berubah. Data privat/terautentikasi tidak pernah memakai cache ini.
- Laporan, transaksi, stok, shift, pelanggan, dan notifikasi tidak di-cache (selalu baca
  database terbaru). Saat `REDIS_URL` diisi, semua cache/throttle memakai `config.cache.RedisCacheAman`
  yang fail-open dan mencatat galat bila Redis tidak tersedia.
- Storefront Next (`app/(akun)/layout.tsx`) mengambil profil publik di Server Component
  lewat `lib/pengaturan-publik.ts` (`cache: no-store`), lalu membagikannya lewat
  `InfoTokoProvider` ke header, pengumuman, footer, checkout, dan filter katalog. Bila API
  gagal atau field kosong, `lib/situs.ts:infoToko` memakai fallback bawaan tanpa crash.
  Logo `/media/...` dijadikan URL relatif agar mengikuti proxy Next.js.
- Media sosial belum punya field di `StoreSettings`; Instagram tetap memakai nilai statis
  bawaan (`SITUS.instagram`). Field sensitif tetap hanya di environment backend.

---

## 8. Autentikasi & Otorisasi

### 8.1 Alur login (sesi + CSRF)

1. Browser `GET /api/v1/auth/csrf/` → API memasang cookie `csrftoken` (tidak HttpOnly supaya JS bisa membacanya).
2. Browser `POST /api/v1/auth/masuk/` (`credentials: "include"`, header `X-CSRFToken`) → API memverifikasi (throttle + lockout), lalu memasang cookie sesi:
   - `sessionid` — `HttpOnly; Secure` (produksi); `SameSite=Lax`; `Domain=.mankota.id` lewat `COOKIE_DOMAIN`; umur 14 hari.
3. Server Components Next.js meneruskan cookie ke API lewat `cookies()` saat fetch di server; fetch di browser memakai `credentials: "include"`.
4. Tidak ada access/refresh token dan tidak ada rotasi. Logout (`POST /auth/keluar/`) menghapus sesi di server dan cookie di browser.
5. **CSRF wajib** untuk `POST/PUT/PATCH/DELETE`; frontend mengirim header `X-CSRFToken` hasil baca cookie `csrftoken`. `CSRF_TRUSTED_ORIGINS` dibaca dari env; produksi wajib mengisi origin https.
6. Admin wajib TOTP setelah password. Kode diverifikasi lewat `POST /auth/2fa/verify/`; sesi menyimpan `admin_2fa_user_id` + `admin_2fa_at`. Marker ini **dihapus di setiap login**, jadi admin harus verifikasi 2FA ulang tiap masuk. `IsAdmin` menolak permintaan bila marker tidak ada atau lebih tua dari 12 jam.
7. Hanya `2fa/setup/` dan `2fa/verify/` memakai `IsAdminBootstrap` (cek role tanpa verifikasi 2FA), karena dipakai untuk mendaftarkan perangkat.
8. Token untuk aplikasi mobile ditambahkan nanti bila perlu; endpoint dan izin tidak berubah.

### 8.2 Role dan izin

- Tiga role: `admin`, `kasir`, `user`. Tamu bukan role.
- DRF: `IsAdmin` (role admin **dan** 2FA terverifikasi), `IsKasirOrAdmin` (admin wajib 2FA), `IsAdminBootstrap` (role admin saja, khusus setup/verify 2FA), `IsUser`, `AllowAny` eksplisit; kepemilikan data dicek di queryset/service (mis. pesanan `user=request.user`, shift `opened_by`/`employee.user`, transaksi kasir `kasir=request.user`). Default permission = **menolak** (`IsAuthenticated` + eksplisit per view).
- Akun `kasir`/`admin` hanya dibuat admin. Registrasi publik selalu `user`.
- Belum ada izin granular per akun (batas diskon/void POS belum diimplementasikan); pembatasan kasir berbasis role dan kepemilikan data (shift, transaksi).
- Matriks izin di `docs/PRD.md` bagian 2 diuji otomatis di backend (tiap endpoint × tiap role).

### 8.3 Peta rute frontend

| Rute Next.js | Akses | Status |
|---|---|---|
| `/` | publik | redirect ke `/koleksi` |
| `/masuk`, `/daftar`, `/verifikasi-2fa` | publik | sudah ada |
| `/koleksi`, `/produk/[slug]`, `/produk/[slug]/ulasan`, `/q/[token]` | publik (ringkas; detail lengkap setelah login) | sudah ada |
| `/checkout`, `/profil`, `/pesanan`, `/pesanan/[nomor]` | `user` (middleware + layout) | sudah ada |
| `/403`, `/robots.txt` | publik | sudah ada |
| `/kasir`, `/kasir/absensi`, `/kasir/pembukuan`, `/kasir/pengeluaran`, `/kasir/riwayat` | `kasir`, `admin` (admin wajib 2FA di API) | sudah ada |
| `/dashboard` | `admin` + 2FA | ringkasan operasional dari database (tanpa HPP), aktivitas admin, navigasi cepat |
| `/dashboard/pesanan`, `/dashboard/produk`, `/dashboard/inventaris`, `/dashboard/ulasan`, `/dashboard/panduan-ukuran`, `/dashboard/supplier`, `/dashboard/pengadaan`, `/dashboard/pelanggan`, `/dashboard/keuangan`, `/dashboard/pengeluaran`, `/dashboard/laporan`, `/dashboard/karyawan`, `/dashboard/absensi`, `/dashboard/rekap-absensi`, `/dashboard/akun`, `/dashboard/audit`, `/dashboard/pengaturan` | `admin` + 2FA | sudah ada |

Inventaris menggabungkan stok, mutasi, opname, stok menipis, dan label barcode sebagai tab. Rute lama (`/dashboard/stok`, `/dashboard/stok-menipis`, `/dashboard/opname`, `/dashboard/label`) dialihkan ke tab terkait agar tautan lama tetap berfungsi.

`kasir` yang membuka `/dashboard/*` mendapat 403. Matriks izin di `docs/PRD.md` bagian 2 menang atas aturan lama "sebagian baca saja".

---

## 9. Keamanan

**Aplikasi (backend)**
- Sesi Django di cookie `sessionid` (`HttpOnly`, `Secure`, `SameSite=Lax`); token **tidak** di `localStorage`/`sessionStorage`.
- CSRF wajib untuk semua metode non-GET (`X-CSRFToken`). `CSRF_TRUSTED_ORIGINS` dibaca dari env; produksi wajib diisi dan hanya boleh origin https.
- Password memakai **Argon2** (`argon2-cffi` di `requirements/base.txt`); hash PBKDF2 lama tetap bisa login dan otomatis di-upgrade saat login. Tanpa reset password manual.
- Throttle DRF: 10/menit per IP untuk login, daftar, reset password; 5/menit untuk 2FA; lockout 5 kode 2FA salah → kunci 15 menit; endpoint provider eksternal (ongkir 20/menit, checkout 10/menit, Snap/Sinkron/Pembatalan/Pengiriman 10/menit, lacak 30/menit, keranjang 60/menit) per pengguna/IP. Webhook tidak di-throttle. **Redis wajib di produksi** (`prod.py` menolak `REDIS_URL` kosong). Saat Redis mati: cache publik (`RedisCacheAman`) tetap fail-open (katalog, pengaturan publik, QR jalan; galat dicatat di log), sedangkan login, daftar, 2FA, lockout, dan throttle provider eksternal **fail-closed** dengan 503 `CACHE_KEAMANAN_TIDAK_TERSEDIA`. Saat Redis pulih, semuanya otomatis aktif kembali.
- Reset password oleh admin mencabut semua sesi akun target. `client_ip` memakai `REMOTE_ADDR` kecuali `TRUST_PROXY_HEADERS=True` (aktifkan hanya di belakang reverse proxy tepercaya).
- 2FA admin: TOTP sendiri (`apps/accounts/totp.py`): 6 digit, langkah 30 detik, jendela ±1. Verifikasi terikat ke sesi, diulang tiap login, batas keras 12 jam.
- Django admin **tidak dipasang** karena melewati 2FA. Admin pertama dibuat dengan `python manage.py buat_admin`. Foto produk dan data master dikelola lewat API/dashboard.
- CORS: hanya origin dari `CORS_ALLOWED_ORIGINS` dengan credentials; jangan `*`.
- `prod.py`: `SECURE_SSL_REDIRECT`, `SECURE_HSTS_SECONDS=31536000`, `SECURE_REFERRER_POLICY`, `SESSION/CSRF_COOKIE_SECURE`, `SECURE_PROXY_SSL_HEADER`. `X_FRAME_OPTIONS=DENY` dan `SECURE_CONTENT_TYPE_NOSNIFF` memakai bawaan Django.
- Validasi semua input lewat serializer; ORM parametris; query mentah dilarang kecuali direview.
- Upload foto: whitelist tipe dan ukuran, proses ulang dengan Pillow, simpan di storage terpisah, nama acak.
- Webhook pembayaran: verifikasi signature, idempoten, cek ulang status ke gateway. Data kartu tidak pernah menyentuh server (halaman bayar milik gateway).
- Audit log: ubah harga, penyesuaian stok, void/retur, ubah role, reset password staf (`password_reset`, atomik dengan perubahan password + pencabutan sesi, tanpa mencatat kredensial), login admin, reset 2FA.
- Perangkat TOTP hilang: admin lain yang sudah terverifikasi me-reset 2FA lewat `POST /auth/akun/{id}/reset-2fa/` (tanpa kode pemulihan); aksi dicatat di audit log dan semua sesi target dicabut. Admin tunggal memerlukan akses server.

**Frontend (Next.js)**
- Header keamanan lewat `next.config.ts`: `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy`; `poweredByHeader` dimatikan.
- **CSP** dipasang di `middleware.ts` (`src/lib/csp.ts`) dengan nonce per request; root layout memanggil `headers()` agar render dinamis dan seluruh script Next memakai nonce. Produksi: `script-src 'self' 'nonce-...' https://app.midtrans.com https://app.sandbox.midtrans.com` (tanpa `unsafe-inline`/`unsafe-eval`). `style-src` masih `'unsafe-inline'` karena atribut style React dan overlay Snap; `connect-src`/`frame-src` mengizinkan host Midtrans; `img-src 'self' data: blob:`; `NEXT_PUBLIC_API_URL` absolut (bila diisi) ditambahkan ke `connect-src`/`img-src`. Mode dev menambah `'unsafe-eval'` dan websocket HMR. Karena nonce, semua halaman dirender dinamis (tidak ada prerender statis).
- Rahasia hanya di backend. Variabel `NEXT_PUBLIC_*` terlihat publik; jangan isi rahasia.
- Hindari `dangerouslySetInnerHTML`; bila terpaksa, sanitasi (DOMPurify).
- `REVALIDATE_SECRET`/`WEB_REVALIDATE_URL` masih ada di env tetapi belum dipakai (belum ada revalidasi cache Next.js).
- Pemeriksaan role di UI hanya untuk pengalaman pengguna; keputusan akhir selalu di API.

**Infrastruktur**
- Cloudflare di depan (WAF, anti-bot, anti-DDoS). Hanya port 80/443 terbuka; PostgreSQL dan Redis tanpa IP publik.
- SSH hanya dengan kunci, login root dimatikan, `fail2ban`, update OS otomatis.
- Backup PostgreSQL harian terenkripsi + uji restore berkala.
- Rahasia di environment/secret manager, tidak di repo.

**Proses**
- CI (`.github/workflows/repo-checks.yml`): larangan file lokal pribadi, pemeriksaan atribusi AI pada commit/PR, dan gitleaks; job `backend` (PostgreSQL service, Django check, `ruff check`, `makemigrations --check --dry-run`, `pytest`), job `frontend` (`npm ci`, typecheck, Vitest, production build), dan job `api-contract` (generate OpenAPI + tipe ke file sementara lalu `diff` dengan `frontend/src/types/api.d.ts`; gagal bila tidak sinkron, tanpa mengubah file kerja). Playwright E2E, `bandit`, `npm audit`, dan uji sandbox nyata Midtrans/Biteship/SMTP belum berjalan di CI (manual/terkendala kredensial; lihat bagian 12 dan `docs/DEPLOYMENT.md`).
- Kepatuhan UU PDP: persetujuan privasi, ekspor/hapus data pelanggan, log tanpa data sensitif.

---

## 10. Konkurensi dan Integritas Stok

- Semua perubahan stok hanya lewat `inventory.services` (`reserve`, `release`, `consume_reserved`, `consume_direct`, `add_stock`, `adjust`).
- `Stock.objects.select_for_update().filter(variant_id__in=...)` dengan urutan id tetap (hindari deadlock).
- Constraint `CHECK` di tabel stok sebagai jaring pengaman terakhir.
- `idempotency_key` unik di `Pesanan` mencegah dobel submit checkout online dan transaksi POS (channel + hash payload memisahkan keduanya).
- Ledger `StockMovement` tanpa `UPDATE`/`DELETE`.
- Uji wajib: 50 thread membeli SKU berstok 10 → tepat 10 berhasil, stok akhir 0. Uji konkurensi/failure recovery transaksi online ada di `backend/apps/orders/tests/test_keamanan_transaksi.py` (checkout key sama, webhook ganda, pembayaran vs kedaluwarsa, konsumsi gagal + retry, pengiriman Biteship ganda/timeout) dan wajib PostgreSQL.
- Rekonsiliasi harian: `SUM(qty_delta)` ledger = `qty_on_hand`; selisih memicu alert.
- Opname menyimpan snapshot `qty_on_hand` saat sesi dibuat; selisih = hitungan fisik − snapshot dan diterapkan sebagai **delta** (bukan set ke hitungan), sehingga perubahan stok setelah sesi dibuat (mis. penjualan) tetap dipertahankan. Penerapan ditolak `409` bila hasilnya negatif atau di bawah `qty_reserved`.

---

## 11. Keuangan (desain ringkas)

- Ringkasan `/laporan/keuangan/` membaca sumber aktual, tanpa angka karangan:
  - **Penjualan** = pesanan online + transaksi POS berstatus dibayar/diproses/dikirim/selesai (`penjualan_pos` dan `penjualan_online` dipisah).
  - **Omzet produk** = `Σ ItemPesanan.harga × jumlah` transaksi lunas; **Total HPP** = `Σ ItemPesanan.unit_cost × jumlah` (snapshot). **Laba kotor** = omzet produk − total HPP; **margin** = laba kotor ÷ omzet produk × 100%. Snapshot `unit_cost = 0` ditandai `hpp_lengkap=false` dan tidak diganti harga modal saat ini.
  - **Nilai PO** = seluruh item yang diajukan (draf & batal tidak dihitung).
  - **Pembelian diterima** = `Σ qty_diterima × unit_cost`.
  - **Belum diterima** = sisa nilai PO yang masih berjalan (status diajukan/diterima sebagian).
  - **Sisa dibatalkan** = sisa nilai PO yang ditutup sebagian (status `ditutup`).
  - **Pengeluaran operasional** = `Expense` berstatus dikonfirmasi.
- Pemasukan tercatat = penjualan POS + online; pengeluaran tercatat = pengeluaran operasional. Nilai PO dan pembelian diterima **bukan** pembayaran ke pemasok. Ongkir bersih (ongkir − promo) masuk omzet transaksi, bukan pendapatan produk.
- **Arus kas** tetap `null` karena saldo akun kas/bank dan pembayaran pemasok belum dicatat.
- Laporan gabungan (`/laporan/penjualan-gabungan/`), HPP/laba kotor, metode pembayaran, dan rekonsiliasi shift (`/laporan/shift/`) dijelaskan di bagian 7.1.
- Ekspor laporan memakai mekanisme yang sama (`/laporan/{nama}/ekspor/?format=csv|xlsx|pdf`); CSV tetap default. Semua format memuat metadata (toko, laporan, periode, waktu dibuat WIB) dan ringkasan Rupiah, dihitung dari selector laporan yang sama dengan halaman dashboard. Excel ditulis sebagai OOXML minimal via `zipfile` (tanpa dependensi baru); PDF via ReportLab. Ringkasan bagian 13 (Tahap 6) di PRD memuat batasan ukuran ekspor.
- HPP stok saat ini tetap memakai `Varian.harga_beli` untuk valuasi persediaan; penerimaan barang tidak mengubahnya otomatis.

---

## 12. Deployment, Backup, dan Operasi

Panduan lengkap ada di [DEPLOYMENT.md](DEPLOYMENT.md) dan SOP backup/restore di [BACKUP_RESTORE.md](BACKUP_RESTORE.md). Ringkasan kondisi aktual:

**Yang tersedia di repo:** `docker-compose.yml` hanya untuk PostgreSQL 16 (port 5433) dan Redis 7 (port 6379) pengembangan. Dockerfile produksi, konfigurasi Nginx/Caddy, dan pipeline deploy otomatis **belum ada**; deployment masih manual (Gunicorn + `next start` + reverse proxy HTTPS).

### Development & pengujian
1. `docker compose up -d db redis`; salin `backend/.env.example` → `.env` dan `frontend/.env.example` → `.env.local`.
2. Backend: `pip install -r requirements/dev.txt`, `python manage.py migrate`, `python manage.py buat_admin`, `python manage.py runserver`.
3. Frontend: `npm install`, `npm run dev`.
4. Job kedaluwarsa: `python manage.py batalkan_pesanan_kedaluwarsa` (cron/Task Scheduler/systemd timer tiap 5 menit) atau `--ulangi --interval 300`. Pesanan tanpa Snap token/transaksi Midtrans ditutup lokal tanpa memanggil Midtrans; pesanan dengan jejak Midtrans ditunda/dilewati bila status belum dapat diverifikasi. Tanpa job ini reservasi pesanan kedaluwarsa tidak dilepas. Celery/beat tidak dipakai.
5. Rekonsiliasi stok manual: `python manage.py rekonsiliasi_stok`.
6. Backend test memakai `config.settings.test` (turunan dev) dengan `MD5PasswordHasher` agar cepat; produksi memakai Argon2. Test konkurensi wajib PostgreSQL. `pytest.ini` membuat database uji berprefiks `test_`.
7. Frontend: `npm run typecheck` (ESLint belum dipasang), `npm test`, `npm run build`, `npm run gen:api`, `npm run e2e` (Playwright memakai Next dev + mock API `e2e/mock-api.mjs`, bukan backend nyata).

### Produksi (ringkas)
- Backend: `DJANGO_SETTINGS_MODULE=config.settings.prod`; `config.settings.prod` menolak start bila `SECRET_KEY` placeholder, `REDIS_URL` kosong, `DATABASE_URL` bukan PostgreSQL, `ALLOWED_HOSTS` kosong/`*`, `CSRF_TRUSTED_ORIGINS` kosong/bukan https, `CORS_ALLOWED_ORIGINS` bukan https/`*`, `SITE_URL` bukan https publik, pasangan `MIDTRANS_SERVER_KEY`/`MIDTRANS_CLIENT_KEY` tidak lengkap, Server Key tidak cocok `MIDTRANS_IS_PRODUCTION` (`SB-` = sandbox; guard sementara karena prefix belum kontrak resmi), Client Key `SB-` dipakai saat produksi (Client Key non-SB diterima di sandbox; prefix bukan bukti environment), `MIDTRANS_SIGNATURE_KEY`/`MIDTRANS_SIGNATURE_KEY_PREVIOUS` diisi tanpa Server Key, atau `BITESHIP_API_KEY` tidak berawalan `biteship_test.`/`biteship_live.` sesuai `BITESHIP_IS_PRODUCTION`. Verifikasi webhook memakai `MIDTRANS_SIGNATURE_KEY` bila ada, atau `MIDTRANS_SERVER_KEY` sebagai kompatibilitas lama; `MIDTRANS_SIGNATURE_KEY_PREVIOUS` hanya sementara saat rotasi; Client Key tidak pernah dipakai untuk signature; secret tidak pernah dikirim ke frontend. `DEBUG=False`, cookie `Secure`, `HttpOnly` (sesi), `SameSite=Lax`, `SECURE_SSL_REDIRECT`, HSTS 1 tahun + includeSubDomains + preload, `Referrer-Policy`, `CONN_HEALTH_CHECKS=True`.
- Frontend: `API_INTERNAL_URL` dibaca saat build (SSR + rewrite `/api`, `/media`); `NEXT_PUBLIC_SITE_URL` https; `NEXT_PUBLIC_API_URL` kosong = same-origin proxy. `SITE_URL` (origin publik untuk QR lama dan callback Midtrans) wajib https di produksi. CSP nonce per request dari middleware; semua halaman dinamis.
- Reverse proxy: `/api/` ke Gunicorn dengan `Host`, `X-Forwarded-Proto`, `X-Forwarded-For`; `/media/` **wajib** dilayani proxy/storage dari `MEDIA_ROOT` karena Django tidak menyajikan media saat `DEBUG=False`; `/` ke Next. `TRUST_PROXY_HEADERS=True` hanya di belakang proxy tepercaya; `COOKIE_DOMAIN=.mankota.id` bila lintas subdomain.
- Variabel lingkungan lengkap (wajib/opsional) ada di `docs/DEPLOYMENT.md` §5 dan `.env.example`; `LOG_LEVEL` mengatur level log; `X-Request-ID` tersedia di header respons dan log. `SENTRY_DSN`/Xendit/object storage belum diimplementasikan.
- Backup: `pg_dump -Fc` harian + media, retensi/offsite/enkripsi, uji restore berkala di DB terpisah (SOP di `docs/BACKUP_RESTORE.md`). Rollback aplikasi = deploy versi sebelumnya; migrasi tidak di-rollback otomatis, backup sebelum migrasi wajib.
- Integrasi eksternal: Midtrans/Biteship/email diuji dengan klien palsu/SMTP console; **belum diuji dengan kredensial sandbox nyata** (langkah manual di `docs/DEPLOYMENT.md` §8).

---

## 13. Kinerja

- Indeks: constraint unik pada `variant.sku`, `variant.barcode`, `variant.qr_token`, `pesanan.nomor`, `pesanan.idempotency_key`; indeks FK bawaan (mis. `itempesanan.pesanan_id`, `stockmovement.variant_id`); `stockreservation(order_ref, expires_at)`; `notification(user, is_read)`. Indeks komposit khusus laporan (`dibuat`+`channel`/`status`) belum ditambahkan; ukur dulu sebelum membuat migrasi indeks.
- Katalog publik: cache 60 detik di API (memori/Redis) dengan kunci versi katalog untuk tamu; halaman Next.js memanggil API per request (`cache: "no-store"`) dan memakai React `cache()` untuk deduplikasi fetch dalam satu request. Gambar produk belum memakai `next/image`/CDN (masih `<img>` dari `MEDIA_ROOT`).
- Kasir: katalog dimuat per halaman dari `GET /kasir/produk/` (24 item/halaman) dengan prefetch varian+stok; keranjang menyimpan data backend; total dihitung ulang di server.
- Laporan memakai agregasi database (SUM/Count) dan paginasi; belum ada tabel ringkasan harian (`daily_sales_summary`) atau cache laporan. Ekspor menyusun seluruh baris di memori (cukup untuk volume saat ini).
- Daftar shift kasir dibatasi 100 terbaru dan kasir hanya menerima shift miliknya; rekap shift dihitung batch (`rekap_shift_batch`) dan serializer meng-cache hasilnya per objek.
- Target: katalog < 2 dtk (p95); scan → item masuk keranjang kasir < 500 ms.

---

## 14. Keputusan dan Trade-off

| Keputusan | Alasan | Konsekuensi |
|---|---|---|
| Backend dan frontend terpisah (rencana B) | Tim bisa kerja paralel; API siap dipakai mobile kelak; SEO tetap bagus lewat Next.js SSR | Dua codebase, kontrak API harus dijaga, auth lintas aplikasi lebih rumit |
| Monorepo | Satu repo, satu PR untuk perubahan API + UI, mudah bagi pemula | Perlu CI per folder |
| Domain induk sama (`mankota.id` / `api.mankota.id`) | Cookie `SameSite=Lax` jalan, tanpa token di JS | Perlu atur `COOKIE_DOMAIN`, `CSRF_TRUSTED_ORIGINS`, dan CORS dengan benar |
| Cookie HttpOnly, bukan localStorage | Token tak bisa dicuri lewat XSS | Wajib CSRF protection |
| Tipe TS digenerate dari OpenAPI | Frontend dan backend tidak melenceng | Wajib regenerate tiap API berubah |
| Order POS dan online satu tabel | Laporan dan CRM terpadu | Field khusus channel nullable |
| Reservasi stok saat checkout | Cegah oversell tanpa memotong stok sebelum bayar | Perlu job kadaluarsa yang andal |
| Kasir butuh internet | Konsistensi stok sederhana | Offline-first = fase lanjut (PWA + antrean sinkron) |

---

## 15. Pengembangan Lanjut

- Multi-cabang (tambah `store_id` pada stok, order, shift).
- PWA kasir offline dengan antrean sinkron dan resolusi konflik.
- Aplikasi mobile (React Native/Expo) memakai API yang sama (auth token untuk mobile ditambahkan di samping cookie frontend).
- Integrasi marketplace (Tokopedia/Shopee) lewat adapter yang memanggil `inventory.services`.
- Rekomendasi produk dan segmentasi CRM berbasis riwayat belanja.


---

## 16. Notifikasi Internal (Tahap 6)

- App `apps.notifications`: model `Notification` (user, kind, title, message, link, key, is_read, created_at) dengan constraint unik `(user, key)` untuk idempotensi per peristiwa per penerima.
- Service `apps/notifications/services.py` dipanggil dari service transaksi (bukan view/frontend): `orders.services` (buat pesanan, webhook/status gateway, batal, kedaluwarsa, proses, pengiriman, selesai) dan `pos.services` (transaksi POS). Webhook duplikat menghasilkan key sama sehingga tidak menggandakan notifikasi.
- Penulisan notifikasi memakai savepoint `transaction.atomic()` di dalam try/except; kegagalan layanan notifikasi hanya di-log dan tidak melempar keluar sehingga transaksi bisnis tetap berhasil.
- Email opsional: hanya bila `EMAIL_HOST` terisi (SMTP); `django.core.mail.send_mail` dijadwalkan lewat `transaction.on_commit` dan galatnya di-log. Tanpa SMTP tidak ada email; tidak ada WhatsApp/SMS/push.
- Konten tidak memuat token/secret/data sensitif; notifikasi pelanggan hanya untuk `pesanan.user` pemilik pesanan, tautan memakai path frontend internal.
- Admin melihat notifikasi lewat endpoint yang sama (hanya baris miliknya; service membuat baris per akun admin aktif).

---

## 17. CRM / Pelanggan (kondisi aktual)

- Tabel `crm_pelanggan`: `nama`, `telepon` (dinormalkan ke format `08xx`; unik bila diisi), `email`, `alamat`, `catatan`, `dibuat`, `diperbarui`. Tidak ada tabel member/tier/poin/voucher; fitur itu belum diimplementasikan.
- Pelanggan dibuat otomatis dari kontak checkout (`crm.services.pelanggan_dari_kontak`: cocokkan nomor telepon, lalu email; tanpa keduanya buat baru) dan dapat ditautkan dari transaksi POS (`pelanggan_id`, opsional; transaksi tamu tetap sah).
- Izin: kasir boleh `GET/POST /pelanggan/` (cari & daftar pelanggan untuk POS); admin (+2FA) mengelola detail, ubah, hapus (`DELETE` ditolak 409 `PELANGGAN_PUNYA_TRANSAKSI` bila sudah punya pesanan), riwayat pesanan, ringkasan, dan filter segmentasi (`segmentasi=bertransaksi|belum`, `sortir`, `arah`).
- Statistik pelanggan (`jumlah_transaksi`, `total_belanja`, `terakhir_belanja`, `rata_rata_transaksi`, `transaksi_selesai`) dihitung query-based dari `orders_pesanan` berstatus `dibayar`/`diproses`/`dikirim`/`selesai`, bukan snapshot.
- Data pelanggan hanya dapat diakses lewat endpoint terautentikasi (`IsKasirOrAdmin`/`IsAdmin`); tidak ada endpoint publik yang mengembalikan daftar pelanggan. Pembeli online hanya melihat data pesanannya sendiri.
- Ekspor laporan terkait (`/laporan/supplier/`, `/laporan/pengeluaran/`, dll.) tidak memuat data pelanggan; daftar pelanggan tidak punya ekspor khusus.
