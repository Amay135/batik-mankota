# CLAUDE.md — Batik Mankota (E-Commerce + POS + Back Office)

Panduan untuk Claude Code di repo ini. Baca bersama `docs/PRD.md` (apa yang dibangun) dan `docs/ARSITEKTUR.md` (bagaimana dibangun). Jika ada konflik, `docs/PRD.md` menang untuk perilaku bisnis, `docs/ARSITEKTUR.md` untuk keputusan teknis.

## Ringkasan Proyek

Sistem terpadu toko batik: landing page + e-commerce, kasir (POS), persediaan, pengadaan, keuangan, CRM/member. **Satu database, satu sumber stok.** Penjualan di kasir langsung mengurangi stok yang tampil di e-commerce.

Arsitektur: **monorepo dengan dua aplikasi terpisah**: `backend/` (backend) dan `frontend/` (frontend), berkomunikasi hanya lewat REST API (OpenAPI).

Bahasa UI/produk: **Bahasa Indonesia**. Kode, nama variabel, commit: **bahasa Inggris**. Komentar boleh Indonesia atau Inggris, konsisten per file.

## Stack

- **Backend (`backend/`)**: Python 3.12 · Django 5 · Django REST Framework · drf-spectacular · auth sesi Django + CSRF · PostgreSQL 16 · Redis (cache/throttle) · pytest-django.
- **Frontend (`frontend/`)**: Next.js 15 (App Router) · TypeScript · React 19 · Tailwind CSS · shadcn/ui · TanStack Query · React Hook Form + Zod · openapi-typescript · Vitest · Playwright.
- **Infra**: Docker Compose · Nginx/Caddy · Cloudflare · GitHub Actions.

## Struktur

```
backend/
  config/              settings (base/dev/prod), urls, cache (Redis aman saat Redis mati)
  apps/accounts/       User kustom, role, auth cookie, 2FA
  apps/catalog/        Product, Variant (SKU, barcode, qr_token lama)
  apps/inventory/      Stock, StockMovement, reservasi, opname   ← INTI STOK
  apps/pos/            shift, pembayaran offline, struk
  apps/orders/         checkout, pesanan, pembayaran
  apps/procurement/    supplier, PO, penerimaan barang
  apps/finance/        kas/bank, pengeluaran, hutang
  apps/crm/            customer, member, poin, voucher
  apps/reports/        laporan & ekspor
  apps/audit/          audit log
  apps/notifications/  notifikasi internal (idempoten, email opsional via SMTP)
frontend/src/
  app/(publik)/        landing, katalog, produk/[slug], q/[token]
  app/(auth)/          masuk, daftar, verifikasi-2fa
  app/(akun)/          koleksi, produk/[slug], checkout, pesanan   [user]
  app/kasir/           POS terintegrasi backend (katalog, transaksi, struk, shift) [kasir, admin]
  app/dashboard/       akun, audit, stok, pengadaan, keuangan, laporan, pelanggan  [admin]
  components/ lib/ types/api.d.ts (DIGENERATE, jangan diedit)
docs/                  PRD.md, ARSITEKTUR.md
```

> backend dan frontend = nama folder, service, dan job CI. api.mankota.id = domain; /api/v1/ = path URL. Keduanya bukan nama folder.

Tiap app backend punya: `models.py`, `services.py` (logika bisnis), `selectors.py` (query baca), `serializers.py`, `views.py`, `urls.py`, `tests/`.

## Perintah Umum

```bash
# Infra lokal
docker compose up -d db redis

# Backend (Windows + Anaconda)
conda create -n mankota python=3.12 -y && conda activate mankota
cd backend
pip install -r requirements/dev.txt
cp .env.example .env
python manage.py migrate
python manage.py buat_admin
python manage.py runserver                 # http://localhost:8000
python manage.py batalkan_pesanan_kedaluwarsa --ulangi --interval 300  # job kadaluarsa reservasi (cron/Task Scheduler menggantikan Celery beat)
ruff check . && ruff format .
pytest                                     # semua test
pytest apps/inventory -k concurrency       # test konkurensi stok
python manage.py makemigrations --check    # migrasi tidak boleh tertinggal
python manage.py spectacular --file schema.yml   # ekspor OpenAPI

# Frontend (Node 20+)
cd frontend
npm install
cp .env.example .env.local
npm run gen:api        # generate tipe TS dari schema backend
npm run dev            # http://localhost:3000
npm run lint && npm run typecheck && npm test
npm run e2e            # Playwright (alur kasir & checkout)
```

> Test stok/konkurensi **harus di PostgreSQL**, bukan SQLite.

## Role (hanya 3)

`admin`, `kasir`, `user`. Tamu = belum login, **bukan role**. Jangan menambah role baru tanpa persetujuan user.

- Penegakan izin **di backend** (DRF permission class). Menyembunyikan menu di Next.js hanya untuk UX, bukan keamanan.
- Default permission DRF = menolak; tiap view menyatakan izinnya secara eksplisit.
- Akun `kasir`/`admin` hanya dibuat admin. Registrasi publik selalu menghasilkan `user`. Admin wajib 2FA (TOTP).
- Akun `admin` pertama dibuat dengan `python manage.py buat_admin`. Django admin tidak dipasang (melewati 2FA); kelola akun, foto produk, dan data master lewat API/dashboard.
- Kasir tidak boleh melihat `cost_price`, keuangan, atau laporan laba.
- Tiap endpoint punya test izin untuk setiap role (matriks `docs/PRD.md` bagian 2).

## Aturan Wajib: Stok

1. **Jangan pernah** mengubah `Stock.qty_on_hand` / `qty_reserved` langsung (`.save()`, `.update()`, `F()` di luar inventory). Gunakan **hanya** `backend/apps/inventory/services.py`: `reserve`, `release`, `consume_reserved`, `consume_direct`, `add_stock`, `adjust`.
2. Setiap perubahan stok = satu baris `StockMovement` (append-only, tidak di-update/delete).
3. Operasi stok dalam `transaction.atomic()` + `select_for_update()`, urutkan id agar bebas deadlock.
4. Stok tersedia = `qty_on_hand − qty_reserved`.
5. POS: saat transaksi disimpan, stok langsung berkurang (`POS_OUT`); gagal (409) jika tidak cukup.
6. Online: reservasi saat checkout → konsumsi saat pembayaran sukses → lepas saat kadaluarsa/batal.
7. Void/retur = entri ledger baru, bukan menghapus riwayat.
8. Fitur yang menyentuh stok **wajib** punya test, termasuk konkurensi (50 pembeli untuk stok 10 → tepat 10 sukses).
9. Frontend tidak pernah menghitung atau mengubah stok; ia hanya menampilkan hasil API.
10. Penerimaan pengadaan **hanya** lewat `procurement.services.terima_barang` → `inventory.add_stock` (ledger `PURCHASE_IN`). Jangan menambah stok langsung dari Purchase Order.

## Aturan Wajib: Uang & Transaksi

- Rupiah = **integer** (`BigIntegerField`/`Decimal` 0 desimal). Jangan `float` (backend maupun frontend).
- Snapshot `unit_price` dan `unit_cost` di `OrderItem` saat transaksi.
- Endpoint pembuat order/pembayaran wajib header `Idempotency-Key` (unik). Checkout online (`POST /pesanan/`) dan POS memakai `Pesanan.idempotency_key` yang sama dengan hash payload + channel berbeda: key sama + payload sama mengembalikan pesanan yang sama, payload berbeda = 409 `IDEMPOTENCY_KEY_KONFLIK`.
- Pengiriman Biteship idempoten lewat penanda `biteship_order_id = "menunggu_biteship"` yang di-commit sebelum panggilan jaringan; hasil ambigu (timeout/5xx) mempertahankan penanda agar retry tidak membuat shipment kedua.
- Webhook payment: verifikasi signature, idempoten, cek ulang status ke gateway.
- Transaksi tidak di-hard-delete; pakai status `VOID`/`CANCELLED`.
- Zona waktu `Asia/Jakarta`, simpan UTC di DB (`USE_TZ = True`).
- Total, diskon, dan pajak **dihitung di backend**; angka di frontend hanya tampilan.
- Laporan penjualan gabungan memakai satu sumber `orders.Pesanan` (POS + online). Omzet = `SUM(total)` transaksi lunas (`dibayar`/`diproses`/`dikirim`/`selesai`); belum dibayar/dibatalkan bukan omzet. Omzet produk = `Σ harga × jumlah` snapshot; HPP = `Σ unit_cost × jumlah` snapshot; laba kotor = omzet produk − HPP; ongkir tidak masuk pendapatan produk. Pembayaran online (Midtrans) selalu dipisah dari metode POS.
- Rekonsiliasi shift POS: kas seharusnya = modal awal + tunai − `CashExpense`; selisih = `counted_cash` − kas seharusnya. QRIS/transfer bukan uang tunai; transaksi online tidak masuk shift. Shift tertutup tidak boleh diubah/ditambah transaksi. Rekap shift wajib satu sumber (`apps/pos/selectors.py:rekap_shift_batch`) untuk kasir, laporan admin, dan respons tutup; frontend tidak menghitung ulang total. Kasir hanya boleh mengelola shift miliknya (`opened_by`/`employee.user`), admin terverifikasi boleh semua; tutup shift hanya menerima `uang_aktual` non-negatif.

## Aturan Wajib: Gating Katalog

- Backend memakai serializer bertingkat: `PublicProductCard` (tamu) dan `FullProductDetail` (login).
- Tamu: foto, nama, kisaran harga, kategori, motif. User login: + semua varian, bahan, panduan ukuran, ulasan, **status stok** (Tersedia / Tinggal sedikit / Habis). Angka stok persis hanya admin/kasir. Harga beli tidak pernah keluar ke user/tamu.
- Data terlarang **tidak dikirim** ke tamu (bukan hanya disembunyikan CSS/JS).
- Tombol "Lihat detail lengkap" → `/masuk?next=...`.

## Kontrak API (backend ↔ frontend)

- Basis: `/api/v1/`. Skema OpenAPI dibuat `drf-spectacular`; setiap serializer/view diberi tipe yang jelas.
- Nama route berbahasa Indonesia: sumber daya huruf kecil, tanda hubung bila perlu, tanpa jamak, garis miring di akhir. Contoh: `auth/masuk/`, `katalog/produk/`, `kasir/transaksi/`. Prefiks `auth/` dan `audit/` dipertahankan; prefix modul: `stok/`, `kasir/`, `pengadaan/`, `keuangan/`, `laporan/`, `pelanggan/`, `pembayaran/`.
- Setiap perubahan API → jalankan `npm run gen:api` di `frontend/` dan commit `types/api.d.ts`. CI gagal jika tidak sinkron.
- Jangan menulis tipe respons API manual di frontend; pakai tipe hasil generate.
- Format error: `{"code": "...", "message": "...", "details": {...}}`; frontend menampilkan `message`, logika memakai `code`.
- Perubahan yang merusak kontrak (hapus/ganti field) → naikkan versi atau beri masa transisi.

## Auth & Keamanan

- Auth = **sesi Django**, bukan JWT. Cookie `sessionid` `HttpOnly; Secure; SameSite=Lax` (domain `.mankota.id` lewat `COOKIE_DOMAIN`). Tidak ada access/refresh token; token **tidak** boleh di `localStorage`/`sessionStorage`.
- **CSRF wajib** untuk metode non-GET: `GET /api/v1/auth/csrf/` memasang cookie `csrftoken`, frontend mengirim header `X-CSRFToken`. Fetch dari browser memakai `credentials: "include"`. `CSRF_TRUSTED_ORIGINS` dibaca dari env; produksi wajib mengisi origin https.
- 2FA admin memakai TOTP sendiri (`backend/apps/accounts/totp.py`): 6 digit, langkah 30 detik. Verifikasi terikat sesi dan **diulang setiap login**; batas 12 jam. Jangan memakai `django-otp`/`django-axes`.
- Throttle DRF (cache) 10/menit untuk login, daftar, reset password; 5/menit untuk 2FA; lockout 5 kode salah → kunci 15 menit; endpoint provider eksternal (ongkir/keranjang/checkout/snap/sinkron/pembatalan/lacak/pengiriman) dibatasi per pengguna/IP, webhook tidak di-throttle. Redis **wajib** di produksi (`config.settings.prod` menolak `REDIS_URL` kosong). Jika Redis mati: cache publik fail-open, tetapi login/daftar/reset password/2FA/lockout/throttle provider eksternal fail-closed `503 CACHE_KEAMANAN_TIDAK_TERSEDIA`; saat Redis pulih otomatis aktif kembali. `config.settings.prod` juga menolak `DATABASE_URL` non-PostgreSQL, `ALLOWED_HOSTS` kosong/`*`, `CSRF_TRUSTED_ORIGINS`/`CORS_ALLOWED_ORIGINS` tidak https/`*`, dan `SITE_URL` bukan https publik. Log memakai `LOG_LEVEL` + header `X-Request-ID`; jangan catat secret, token, kartu, atau email/PII berlebihan. Reset password admin mencabut semua sesi akun target.
- `TRUST_PROXY_HEADERS=False` default; set `True` hanya di belakang reverse proxy tepercaya agar `X-Forwarded-For` dipakai untuk throttle dan IP audit.
- CORS: hanya origin frontend dengan credentials; jangan `*`.
- Server Components meneruskan cookie ke API lewat `cookies()`; halaman terautentikasi `cache: "no-store"`.
- `NEXT_PUBLIC_*` terlihat publik: **jangan isi rahasia**. Rahasia hanya di backend/`.env`.
- Hindari `dangerouslySetInnerHTML`; bila perlu, sanitasi.
- Validasi input di backend (serializer) walau frontend sudah memakai Zod.
- Upload foto: whitelist tipe & ukuran, proses ulang dengan Pillow.
- Jangan log password, token, atau data kartu. Jangan commit `.env`, kunci API, data pelanggan asli.
- Tindakan sensitif (ubah harga, penyesuaian stok, void/retur, ubah role) → `audit_log`.

## Aturan Wajib: Notifikasi & Ekspor
- Notifikasi dibuat hanya dari service backend, idempoten per `(user, key)`, lewat `apps/notifications/services.py`; kegagalannya tidak boleh membatalkan transaksi (savepoint + try/except). Email hanya bila `EMAIL_HOST` terisi dan dikirim `on_commit`; jangan klaim WhatsApp/SMS/push aktif.
- Ekspor laporan memakai `/laporan/{nama}/ekspor/?format=csv|xlsx|pdf` dengan selector laporan yang sama dengan dashboard; jangan menghitung ulang rumus di frontend. `?format=` aman karena `URL_FORMAT_OVERRIDE` DRF dinonaktifkan.
- Katalog kasir memakai `GET /kasir/produk/` (produk & varian aktif, stok tersedia); frontend POS tidak boleh memakai data produk/total statis atau localStorage sebagai sumber transaksi.

## Barcode Code 128 & QR Lama

- `Variant.barcode` = 10 digit angka, unik (constraint DB), dibuat sekali oleh `generate_barcode()` saat varian dibuat, `editable=False`. Jangan pernah membuat ulang atau mengubah barcode varian yang sudah ada.
- Barcode Code 128 dibuat `apps/catalog/barcode.py` (ReportLab): SVG `GET /katalog/varian/{id}/barcode/`, label PDF `POST /katalog/label/`. Zona sunyi 10 modul; jangan menaruh teks di atas batang.
- Label cetak: nama, SKU + ukuran, harga, barcode + nilai 10 digit. Maksimal 500 halaman per cetak, salinan 1–100 per varian.
- Scan kasir: scanner USB/Bluetooth mode keyboard (akhiran Enter) atau input manual. Ekstrak token dari URL `/q/<token>` atau terima nilai mentah; backend `GET /kasir/varian/{token}/` mencari barcode → `qr_token` → SKU. Varian/produk nonaktif = 409 `VARIAN_NONAKTIF`; tidak ditemukan = 404.
- QR lama: `qr_token` dan endpoint `GET /katalog/varian/{id}/qr/` tetap ada selama transisi. Isi QR `https://<SITE_URL>/q/<qr_token>`. Jangan hapus `qr_token`, endpoint QR, atau kolomnya sebelum label fisik lama habis dan semua klien lama dimatikan.
- Scan/barcode hanya mencari varian; tidak mengubah stok dan tidak membuat transaksi.

## Konvensi Backend

- Logika bisnis di `services.py`; view DRF tipis; query baca di `selectors.py`; hindari N+1.
- Type hints di service; linter/formatter **ruff**; keamanan `bandit`.
- Nama model/field Inggris; label UI Indonesia lewat `verbose_name`/`gettext`.
- `inventory` tidak boleh mengimpor `pos`/`orders`. `reports`/`finance` membaca model transaksi lewat selector (query-based); `finance_transaction` event-driven belum diterapkan.
- Migrasi: satu perubahan logis per migrasi; jangan edit migrasi yang sudah di-merge.

## Konvensi Frontend

- TypeScript `strict`. Tanpa `any` kecuali dengan alasan di komentar.
- Halaman publik/SEO: Server Components (`cache: "no-store"` meneruskan cookie); cache 60 detik untuk tamu ada di backend (versi katalog, invalidasi lewat signal). Interaksi dinamis (kasir, keranjang, dashboard): Client Components dengan state lokal/fetch; `QueryClientProvider` tersedia di dashboard (hook query belum dipakai). Validasi utama di backend (Zod belum dipakai di komponen).
- Komponen UI dari shadcn/ui di `components/ui`; komponen fitur di `components/fitur`. Style dengan Tailwind, tanpa CSS inline acak.
- Format Rupiah lewat satu helper (`lib/format.ts`), tanpa float.
- Layar kasir: besar, ramah sentuh, pintasan keyboard, fokus input otomatis untuk scanner.
- Aksesibilitas dasar dan mobile-first untuk landing/katalog; teks UI Bahasa Indonesia.
- `middleware.ts` hanya mengarahkan UX; jangan menganggapnya sebagai penjaga keamanan.

## Pengujian

- Backend: `pytest` + `factory_boy`. Unit test tiap `services.py`; integrasi untuk kasir, checkout, webhook, kadaluarsa reservasi, penerimaan barang; test izin per endpoint × role.
- Frontend: Vitest + Testing Library untuk komponen; Playwright untuk alur: login → lihat katalog (tamu vs user) → checkout; kasir scan → bayar → stok frontend berkurang.
- Jangan menyatakan tugas selesai bila test gagal, migrasi belum konsisten, atau tipe API belum di-generate.

## Commit dan Pull Request

- Jangan menambahkan baris `Co-Authored-By` (Claude/Anthropic), `Claude-Session:`, atau tulisan "Generated with Claude Code" di pesan commit maupun deskripsi PR.
- Pesan commit hanya berisi pesan Conventional Commits.
- Jangan mengubah author atau committer commit; gunakan identitas git milik pengguna.
- Jangan menjalankan `git commit` atau `git push` kecuali diminta pengguna.

## Cara Kerja Claude di Repo Ini

1. Kerjakan per **fase** di `docs/PRD.md` bagian 9; jangan lompat sebelum fase sekarang teruji.
2. Sebelum mengubah skema/aturan stok, uang, auth, atau role: jelaskan rencana singkat dan minta konfirmasi.
3. Perubahan kecil dan terarah; jangan refactor besar tanpa diminta.
4. Fitur lintas lapisan: kerjakan backend (model → service → serializer → view → test) lebih dulu, `gen:api`, lalu frontend.
5. Jalankan `ruff`/`pytest` (backend) dan `lint`/`typecheck`/`test` (frontend) pada bagian yang diubah sebelum menyatakan selesai.
6. Jika persyaratan tidak jelas atau bertentangan dengan PRD, tanyakan; jangan menebak aturan bisnis.
7. Perbarui `docs/PRD.md`/`docs/ARSITEKTUR.md` bila keputusan berubah. Panduan deployment/environment/rollback ada di `docs/DEPLOYMENT.md`; SOP backup/restore di `docs/BACKUP_RESTORE.md`.
8. Pengguna adalah developer pemula: beri penjelasan singkat mengapa, bukan hanya apa; pilih solusi sederhana dan mudah dirawat.

## Jangan Dilakukan

- Mengubah stok di luar `inventory.services`.
- Menambah role selain `admin`/`kasir`/`user`.
- Menyimpan token di `localStorage` atau menaruh rahasia di `NEXT_PUBLIC_*`.
- Mengandalkan pemeriksaan role di frontend saja.
- Menampilkan harga beli atau stok persis ke tamu/user.
- Memakai `float` untuk uang; menghitung total di frontend untuk disimpan.
- Hard delete transaksi, ledger stok, atau audit log.
- Mengedit `frontend/src/types/api.d.ts` manual.
- Menambah stok dari Purchase Order tanpa penerimaan yang valid.
- Mengarang HPP/laba kotor: laba kotor hanya dari snapshot `ItemPesanan.unit_cost`; snapshot 0 ditandai belum lengkap dan tidak diganti `Varian.harga_beli` saat ini. Arus kas tetap belum tersedia.
- Membuat ulang atau mengubah `Variant.barcode` yang sudah ada.
- Menambah dependensi besar tanpa alasan jelas.

## Pertanyaan Terbuka (konfirmasi pemilik sebelum fase terkait)

- Prioritas kasir vs reservasi online yang belum dibayar.
- Batas diskon kasir, nilai poin, tier member, lama reservasi (default 60 menit).
- PPN dan format struk. Payment gateway final (Midtrans/Xendit), penyedia ongkir.
- Kebutuhan kasir offline-first (default v1: tidak).
- Backend final: Django + DRF (dipakai di dokumen ini) atau NestJS.
