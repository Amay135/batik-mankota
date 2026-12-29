# Staging Environment — Setup & Verification (Tahap 10, 26 Des 2026; diperbarui Tahap 13A, 27 Des 2026)

**Status ringkas (Tahap 13A):** staging **lokal** terisolasi sudah disiapkan dan diuji nyata di mesin pengembangan (Docker Desktop + host Windows) pada Tahap 10. **Staging publik belum tersedia**: tidak ada VPS/server, domain/subdomain, DNS, atau sertifikat SSL publik yang dapat diverifikasi di repo/mesin ini. Karena itu Tahap 10 **belum selesai untuk staging publik/UAT**, dan daftar kebutuhan ada di §11.

Catatan audit Tahap 13A: dokumen ini **tidak membuka atau mengubah** file `.env` development/staging/production. Karena itu status nilai kredensial/secret yang aktual ditulis **belum diverifikasi** (bukan diklaim kosong atau terisi). Tidak ada migrasi yang dijalankan ke database development, staging, atau produksi pada Tahap 13A (migrasi hanya diterapkan pada database uji terisolasi saat `pytest`).

## 1. Infrastruktur yang tersedia vs belum

Status di bawah membedakan hasil verifikasi Tahap 10/11.6 (26–27 Des 2026) dari kondisi yang belum diverifikasi ulang pada Tahap 13A.

| Komponen | Status | Keterangan |
|---|---|---|
| Docker Desktop + Compose v5.6.1 | Tersedia (terverifikasi Tahap 10) | Dipakai untuk PostgreSQL 16, Redis 7, backend Gunicorn, Caddy |
| Python 3.12 (conda `mankota`), Node 24 | Tersedia (tooling lokal) | Build/uji staging |
| PostgreSQL 16 (`postgres:16-alpine`) | Tersedia (lokal, container terpisah) | Database `mankota_staging` |
| Redis 7 (`redis:7-alpine`) | Tersedia (lokal, container terpisah) | Password acak, AOF, jaringan privat staging |
| Reverse proxy + HTTPS | Tersedia (lokal, `caddy:2-alpine`) | TLS internal (`staging.mankota.test`) |
| Gunicorn | Tersedia (container `python:3.12-slim`) | 2 worker, bind internal 8000 |
| Next.js production server | Tersedia (host, port 3001) | Build dengan env staging |
| Media persisten | Tersedia | `C:\Users\ThinkPad\mankota-staging\media` (terpisah dari `backend/media` dev) |
| Endpoint health aplikasi | Ada di kode (Tahap 11.6, dilengkapi Tahap 6.G); **belum diverifikasi di staging** | `GET /api/v1/health/live/`, `GET /api/v1/health/ready/` (+ alias `/api/v1/health/`; status + timestamp + checks DB/Redis), `GET /health` Next. Salinan staging perlu disinkronkan dan frontend di-build ulang (§13). |
| VPS/server staging publik | Tidak tersedia | Belum disediakan |
| Domain/subdomain staging + DNS | Tidak tersedia | Tidak ada DNS diubah; dipakai nama `.test` lokal |
| Sertifikat SSL publik | Tidak tersedia | Hanya CA internal Caddy untuk lokal |
| Provider hosting/kredensial cloud | Tidak tersedia | Tidak ada akses/kredensial di repo |
| Kredensial sandbox Midtrans/Biteship | **Belum diverifikasi** | File `.env` staging tidak dibuka pada Tahap 13A; jangan menganggap kosong/terisi. Checkout/pembayaran/ongkir nyata belum teruji. |
| Kredensial SMTP | **Belum diverifikasi** | File `.env` tidak dibuka; pengiriman email nyata belum diuji. |
| Monitoring eksternal & scheduler aktif | Tidak tersedia (audit terakhir) | Lihat §9 |

### Kategori konfigurasi (Tahap 13A)

- **Tersedia di repo/kode:** validasi konfigurasi production (`config.settings.prod`), validasi mode Midtrans/Biteship, endpoint health, job `batalkan_pesanan_kedaluwarsa`, workflow CI, dokumentasi ini.
- **Tidak tersedia/terverifikasi sebelumnya:** server staging publik, domain/DNS publik, SSL publik, monitoring eksternal, scheduler aktif, backup terjadwal/offsite.
- **Belum diverifikasi (jangan diasumsikan):** isi aktual `.env` staging/dev/produksi (termasuk Midtrans/Biteship/SMTP), apakah kunci provider berpasangan dan sesuai mode, versi kode yang sedang berjalan di salinan staging, dan status migrasi database staging saat ini (daftar pending di §4/§13 berasal dari audit terakhir, tidak di-query ulang).

## 2. Arsitektur staging lokal

Direktori staging berada **di luar repo** (tidak masuk Git): `C:\Users\ThinkPad\mankota-staging\`.

```
Browser / curl / skrip uji
        │ HTTPS 443 (CA internal Caddy)
Caddy (mankota-staging-caddy) ── /api/* ──> backend:8000 (Gunicorn, 2 worker)
        │                     └── /media/* ──> volume ./media (read-only)
        └── / ──> host.docker.internal:3001 (Next.js `next start`)
Loopback internal http://127.0.0.1:8080 (Caddy) ── /api/* ──> backend:8000 + X-Forwarded-Proto: https
PostgreSQL 16 (mankota-staging-db, jaringan privat) · Redis 7 (mankota-staging-redis, jaringan privat)
```

- Backend memakai `DJANGO_SETTINGS_MODULE=config.settings.prod` (tanpa modul `config.settings.staging`; pengamanan produksi tetap aktif). `DEBUG=False`, `SECURE_SSL_REDIRECT=True`, HSTS, cookie `Secure`/`HttpOnly`, `TRUST_PROXY_HEADERS=True`.
- Kode backend/frontend adalah **salinan** working tree repo pada Tahap 10 di direktori staging; `node_modules` frontend memakai junction ke repo. Karena itu `backend/media` dan `backend/.env` development tidak pernah dibaca oleh staging. Salinan ini belum memuat perubahan Tahap 11.5/11.6/13A sampai disinkronkan dan di-build ulang (§13.2).
- Secret staging (DB/Redis/SECRET_KEY) dibuat acak, hanya disimpan di `C:\Users\ThinkPad\mankota-staging\.env` dan `...\backend\.env` (di luar repo, `.gitignore` repo juga mengabaikan `.env`).
- Tidak ada perubahan pada database development (`mankota`), Redis development, maupun `backend/media` (5 berkas media dev tetap utuh).

### Pemisahan environment

| Komponen | Development | Staging (lokal) | Produksi |
|---|---|---|---|
| Django | `config.settings.dev` (`runserver`) | `config.settings.prod` (Gunicorn, container) | Terpisah (belum ada) |
| PostgreSQL | `mankota` (container dev) | `mankota_staging` (container & volume sendiri) | Terpisah (belum ada) |
| Redis | Container dev port 6379 | Container sendiri, password acak, jaringan privat | Terpisah (belum ada) |
| Media | `backend/media` | `C:\Users\ThinkPad\mankota-staging\media` | Terpisah (belum ada) |
| Environment | `DEBUG=True` | Production-like (`DEBUG=False`, guard prod) | Production |

### Menjalankan ulang lab lokal

```bash
cd /c/Users/ThinkPad/mankota-staging
docker compose up -d                      # db, redis, backend, caddy (Caddy di 127.0.0.1:80/443/8080)
# terminal lain — Next production di host (port 3001):
cd /c/Users/ThinkPad/mankota-staging/frontend
API_INTERNAL_URL=http://127.0.0.1:8080 NEXT_PUBLIC_SITE_URL=https://staging.mankota.test NEXT_PUBLIC_API_URL= \
  ./node_modules/.bin/next start -H 0.0.0.0 -p 3001
```

Hentikan dengan `docker compose down` (volume tidak dihapus) dan hentikan proses Next port 3001. Jangan menambah flag `-v` pada `docker compose down` agar data staging tidak terhapus.

## 3. Environment variables staging

Nilai rahasia **tidak** dicantumkan di dokumen ini dan tidak di-commit. Daftar nama yang dipakai backend sama dengan `docs/DEPLOYMENT.md` §5, ditambah pembeda staging:

- Wajib: `DJANGO_SETTINGS_MODULE=config.settings.prod`, `SECRET_KEY` acak khusus staging, `DEBUG=False`, `ALLOWED_HOSTS=staging.mankota.test,127.0.0.1,localhost,backend`, `DATABASE_URL` ke `mankota_staging`, `REDIS_URL` ke Redis staging (dengan password), `SITE_URL=https://staging.mankota.test`, `CSRF_TRUSTED_ORIGINS=https://staging.mankota.test`, `CORS_ALLOWED_ORIGINS=https://staging.mankota.test`, `TRUST_PROXY_HEADERS=True`.
- Eksternal (nama variabel): `MIDTRANS_SERVER_KEY`, `MIDTRANS_CLIENT_KEY`, `MIDTRANS_SIGNATURE_KEY`, `MIDTRANS_SIGNATURE_KEY_PREVIOUS`, `MIDTRANS_IS_PRODUCTION`, `BITESHIP_API_KEY`, `BITESHIP_IS_PRODUCTION`, `BITESHIP_WEBHOOK_SECRET`, `EMAIL_HOST`, SMTP lain, storage/Sentry. **Nilai aktualnya belum diverifikasi** pada Tahap 13A karena file `.env` tidak dibuka; jangan mengklaim kosong atau terisi.
- Validasi mode: `MIDTRANS_IS_PRODUCTION=False` — Server Key wajib berawalan `SB-` (guard sementara), Client Key boleh `SB-` atau non-SB seperti `Mid-client-`; `True` menolak Server Key dan Client Key berawalan `SB-`. `MIDTRANS_SIGNATURE_KEY` kosong = memakai `MIDTRANS_SERVER_KEY` (integrasi lama); bila terisi harus berbeda dari Server/Client Key dan membutuhkan Server Key; `MIDTRANS_SIGNATURE_KEY_PREVIOUS` hanya sementara saat rotasi (hapus setelah retry notifikasi lama selesai). Kunci tidak boleh ditulis ganda di `.env` (kemunculan terakhir menang, termasuk baris kosong). `BITESHIP_IS_PRODUCTION=False` membutuhkan `BITESHIP_API_KEY` berawalan `biteship_test.`; `True` membutuhkan `biteship_live.`. `config.settings.prod` menolak start bila pasangan Midtrans tidak lengkap/tercampur, Signature Key tanpa Server Key, atau prefix Biteship tidak sesuai mode.
- Frontend: `API_INTERNAL_URL=http://127.0.0.1:8080` (endpoint loopback reverse proxy, lihat §6), `NEXT_PUBLIC_SITE_URL=https://staging.mankota.test`, `NEXT_PUBLIC_API_URL` kosong.
- `MEDIA_ROOT` staging terpisah otomatis karena backend dijalankan dari salinan staging (`/app/media` → host `...\mankota-staging\media`).

## 4. Database staging & migrasi

- PostgreSQL 16.15, database `mankota_staging` (bukan `mankota`, bukan database produksi), 43 tabel.
- Sebelum migrasi: identitas target diverifikasi; backup database kosong dibuat (`backups/db-staging-pre-migrate-*.dump`, `pg_restore --list` valid, SHA256 tersimpan). `makemigrations --check --dry-run` → `No changes detected`; `migrate --plan` diperiksa; `migrate --noinput` diterapkan **hanya** ke `mankota_staging`.
- Setelah migrasi Tahap 10: **57 migrasi** tercatat `[X]`, 0 belum diterapkan; `manage.py check` → 0 isu; `manage.py check --deploy` hanya 27 peringatan skema `drf_spectacular` (0 peringatan `security.*`).
- Trigger `inventory_stockmovement_append_only` ada pada `inventory_stockmovement` (BEFORE DELETE OR UPDATE).
- Constraint/index penting ada: unique barcode varian (`catalog_varian_barcode_da34d5e9_uniq`), `varian_sku_ci_unik`, `orders_pesanan_idempotency_key_key`, `pesanan_channel_konsisten`, `pesanan_pos_cash_konsisten`, `pos_cashshift_single_open`, `pos_attendance_once_per_day`, `pengadaan_item_unik`, `penerimaan_item_unik`, `pengeluaran_nominal_gt_0`.
- Seed `AtributProduk`: 15 baris tersedia. Data uji memakai `seed_demo` (48 produk) + data dummy yang dibuat skrip uji; tidak ada data pelanggan produksi.
- **Migrasi pending (berdasarkan audit terakhir, tidak di-query ulang Tahap 13A):** dari 62 migrasi proyek saat ini, staging memiliki 57 sehingga **5 migrasi pending** — empat dari audit Tahap 11.6 (`audit 0009_alter_auditlog_action`, `notifications 0002_alter_notification_kind`, `orders 0007_pesanan_perlu_refund`, `orders 0008_pesanan_refund_catatan_pesanan_refund_diproses_oleh_and_more`) ditambah migrasi baru Tahap 13A `audit 0010_alter_auditlog_action` (pilihan `password_reset`). Rincian prosedur ada di §13.
- Catatan: file migrasi `audit 0006–0010`, `notifications 0001–0002`, `orders 0005–0008`, `pos 0003` masih untracked di repo saat audit Tahap 13A; wajib di-commit sebelum rilis dan diterapkan hanya setelah backup + persetujuan.

## 5. Redis staging

Container `mankota-staging-redis` (Redis 7, password acak, jaringan privat staging, AOF). Hasil uji nyata lewat HTTPS Caddy (23 pemeriksaan lulus):

- Koneksi/cache berfungsi; cache katalog publik tersimpan di Redis staging (`DBSIZE > 0`).
- Throttle auth: 10 percobaan login salah pertama → 400; ke-11 → 429 `RATE_LIMITED`.
- Throttle provider (`ongkir`): 20 permintaan pertama → 502 (kunci Biteship kosong); ke-21 → 429.
- Redis dimatikan (container staging saja): katalog & pengaturan publik tetap 200 (fail-open); login, daftar, verifikasi 2FA, throttle `ongkir`, dan throttle `keranjang` → 503 `CACHE_KEAMANAN_TIDAK_TERSEDIA` (fail-closed).
- Redis dinyalakan kembali: healthy; login normal (400 untuk kredensial salah, bukan 503), provider kembali 502, cache publik menulis lagi ke Redis staging.
- Redis development/produksi tidak dipakai/disentuh.

## 6. Domain, HTTPS, reverse proxy, dan media

**Yang terverifikasi lokal (Caddy, CA internal):**
- `https://staging.mankota.test` → 200 dengan rantai sertifikat CA internal tervalidasi (curl `--cacert`, Python `ssl` dengan CA Caddy).
- HTTP → HTTPS: 308 redirect.
- Header: `Strict-Transport-Security`, `X-Content-Type-Options`, `X-Frame-Options`, `X-Request-ID` (nilai aman dipakai ulang, nilai tidak valid diganti UUID).
- CSP Next production: header `Content-Security-Policy` dengan nonce; semua `<script>` memakai nonce; `script-src` tanpa `unsafe-inline`/`unsafe-eval`; `style-src` masih `'unsafe-inline'` (batasan Tahap 7.8).
- Cookie sesi: `Secure`, `HttpOnly`, `SameSite=Lax`; CSRF POST/PATCH tanpa token atau dengan `Origin` asing ditolak 403.
- `/api/*` → Gunicorn; `/media/*` → volume media; `/` → Next.js production server.
- Upload foto produk dummy melalui API admin berhasil (201), file tersimpan di `MEDIA_ROOT` staging, dapat diakses lewat `/media/...` (200 `image/png`), dan **tidak** disajikan oleh Django langsung (404 karena `DEBUG=False`).
- Jalur tidak sah (`/media/../backend/.env`, `/media/prod/../../.env`, `/media/.env`, `/media/`, `/media/tidak-ada.png`) tidak membocorkan isi berkas (404, atau 200 body kosong untuk path `..`; `POST /media/` → 405). Catatan: Caddy mengembalikan 200 kosong untuk beberapa path `..` alih-alih 400/404 — tidak ada berkas yang terbaca, tetapi bisa dirapikan di konfigurasi proxy produksi.

**Temuan penting — `API_INTERNAL_URL` dan `SECURE_SSL_REDIRECT`:**
- Percobaan awal `API_INTERNAL_URL=http://127.0.0.1:8001` (langsung ke Gunicorn) membuat SSR Next gagal (500) karena Django `SECURE_SSL_REDIRECT=True` membalas `301 https://127.0.0.1:8001/...` dan Node mencoba TLS ke port HTTP.
- Solusi yang terbukti di staging: SSR memanggil endpoint reverse proxy loopback yang menyetel `X-Forwarded-Proto: https` (`http://127.0.0.1:8080` di Caddy lokal). Di server publik, gunakan URL HTTPS publik/internal yang benar-benar dilayani TLS (dengan CA tepercaya) atau reverse proxy loopback serupa. `docs/DEPLOYMENT.md` §3 sudah diperbarui dengan catatan ini.

**Yang belum ada:** domain/subdomain publik, DNS record, sertifikat ACME/berbayar, serta verifikasi akses dari internet. `staging.mankota.test` adalah nama reserved `.test` lokal; DNS publik tidak diubah dan tidak ada hosts file sistem yang diubah (resolusi lokal dilakukan lewat `--resolve`/skrip uji). Panduan domain publik ada di §11.

## 7. Backup & restore staging

Script: `C:\Users\ThinkPad\mankota-staging\backup-staging.sh` (di luar repo) — `pg_dump -Fc`, `tar -czf` media, SHA256, verifikasi `pg_restore --list`/`tar -tzf`, log ke `logs/backup.log`, rotasi 7 salinan terbaru.

Hasil uji nyata:
- `pg_dump -Fc` database staging: 190.725 byte; `pg_restore --list` valid (385 entri); SHA256 cocok.
- Backup media `.tar.gz`: 8 berkas (hasil upload dummy), SHA256 cocok, arsip berisi path yang benar.
- Restore ke **database sementara terpisah** `mankota_staging_restore_<timestamp>` di server staging: berhasil dengan `--no-owner --no-privileges --exit-on-error`; 43 tabel dan 11 kelompok jumlah baris kunci identik dengan staging (`users 16, produk 56, varian 439, atribut 15, stok 439, mutasi 387, pesanan 12, item 12, audit 39, notifikasi 12`); 5 cek relasi yatim = 0; `manage.py check` 0 isu; `rekonsiliasi_stok` cocok untuk 439 varian; ORM Django membaca data restore; ekstrak media sementara punya hash identik; database restore sementara dihapus setelah uji. Backup tidak dihapus.
- **Belum ada:** jadwal otomatis (cron/Task Scheduler), enkripsi/offsite (butuh storage/kredensial), monitoring ukuran/umur backup, dan uji restore terjadwal. Retensi 7 salinan diterapkan di script lokal; SOP lengkap tetap di `docs/BACKUP_RESTORE.md`.

## 8. Hasil pengujian aplikasi staging

Skrip uji (di luar repo): `C:\Users\ThinkPad\mankota-staging\e2e_staging.py` (115 pemeriksaan fungsional) dan `e2e_throttle_redis.py` (23 pemeriksaan throttle/Redis). Semua lulus lewat HTTPS Caddy.

### Admin — lulus
Login admin + 2FA TOTP (setup, verifikasi, endpoint admin ditolak 403 sebelum verifikasi), dashboard/ringkasan, notifikasi, daftar produk, buat produk, ubah harga, tambah varian, upload foto, daftar kategori, penyesuaian stok +5 dan penolakan stok kurang 409, pengaturan toko (ubah pengumuman → publik berubah, cache disegarkan), daftar pesanan admin, laporan penjualan & penjualan gabungan, ekspor CSV/XLSX/PDF, tambah & daftar karyawan, daftar akun staf, buat akun kasir, audit log berisi entri.

### Kasir — lulus
Login kasir; akses laporan/keuangan/audit/kelola katalog ditolak 403; katalog kasir tanpa `harga_beli`/`cost_price`/`unit_cost`; scan barcode varian; buka shift; shift kedua 409; transaksi tunai 201 (stok berkurang 1), replay `Idempotency-Key` sama → 200 nomor sama, key sama payload beda → 409 `IDEMPOTENCY_KEY_KONFLIK`; transaksi QRIS dan transfer (simulasi POS, bukan gateway); struk; riwayat & detail transaksi; pengeluaran kas shift; tutup shift dengan rekap benar (`kas_seharusnya 990000`, `selisih 0`, tunai/QRIS/transfer terpisah, pengeluaran 10000); transaksi setelah shift tutup 409 `SHIFT_TIDAK_AKTIF`.

### Pembeli — sebagian lulus, checkout terblokir
Registrasi 201, cookie Secure+HttpOnly; katalog publik & detail tamu 200 tanpa varian/angka stok/harga beli; detail login 200 dengan `status_stok` (tanpa angka stok/harga beli); halaman Next `/koleksi`, `/produk/[slug]`, `/pesanan` 200; tambah item keranjang, simpan tujuan, total dihitung backend (integer); logout 204 lalu sesi ditolak.
**Belum teruji / terblokir:** `POST /api/v1/pesanan/` berhenti aman dengan **502** karena `BITESHIP_API_KEY` kosong (tidak ada kredensial sandbox) — checkout online, pembuatan pesanan, pembayaran Midtrans/Snap, dan riwayat berisi pesanan nyata belum dapat diuji. Riwayat kosong 200 berfungsi.

### Keamanan — lulus
Matriks role (tamu 401/403, kasir 403 ke endpoint admin, admin butuh 2FA untuk endpoint admin), CSRF pada endpoint terautentikasi (tanpa token / Origin asing → 403), atribut cookie, throttle auth & provider, Redis mati fail-closed/fail-open dan pulih, error handling (400/401/403/404/409/429/502/503; tidak ada 500 pada alur yang diuji), CSP nonce, HSTS, X-Request-ID.

**Catatan keamanan (tidak diubah di Tahap 10):** `LoginView`/`RegisterView` memakai `authentication_classes = []` sehingga POST login/daftar tamu tidak melewati pemeriksaan CSRF DRF (login tanpa token menghasilkan 400 validasi, bukan 403). Perilaku ini sudah ada sejak tahap sebelumnya; perubahan autentikasi di luar lingkup Tahap 10 dan perlu ditinjau terpisah.

## 9. Midtrans/Biteship sandbox, health check, monitoring

- **Midtrans sandbox:** belum diuji — tidak ada kredensial sandbox; tidak ada kredensial produksi yang dipakai. Webhook sungguhan belum diuji.
- **Biteship sandbox:** belum diuji — `BITESHIP_API_KEY` kosong; checkout mengembalikan 502 dengan aman; tidak ada order/kecilan biaya nyata.
- **Email:** `EMAIL_HOST` kosong; pengiriman email/SMTP belum diuji; notifikasi internal tersimpan (12 baris dari transaksi/POS uji).
- **Health check:** kode sekarang menyediakan `GET /api/v1/health/live/` (liveness Django), `GET /api/v1/health/ready/` + alias `GET /api/v1/health/` (readiness DB `SELECT 1` + operasi baca Redis, 200/503 dengan `status`, `timestamp`, `checks.database`, `checks.redis` tanpa detail galat), dan `GET /health` (liveness Next) sejak Tahap 11.6. Salinan staging Tahap 10 belum memuat endpoint tersebut sampai kode disinkronkan dan frontend di-build ulang (§13). Container staging memakai Docker healthcheck: PostgreSQL `pg_isready`, Redis `PING`, backend memanggil `GET /api/v1/pengaturan/publik/` (200). Caddy & Next belum punya healthcheck formal. Probe eksternal bisa memakai endpoint health di atas dan alarm 503 pada endpoint auth untuk Redis mati.
- **Monitoring:** belum ada monitoring PostgreSQL, Redis, disk/media, job kedaluwarsa, atau backup. Job `batalkan_pesanan_kedaluwarsa` (mode sekali jalan) berhasil dijalankan manual di staging (0 dibatalkan); belum ada scheduler cron/Task Scheduler yang berjalan. Rekomendasi (belum dipasang, perlu persetujuan bila berbayar): uptime check eksternal, alert Redis/DB/disk/job/backup, rotasi log, Sentry/GlitchTip self-hosted.

## 10. Berkas yang dibuat/diubah dan biaya

**Di luar repo (mesin ini):** `C:\Users\ThinkPad\mankota-staging\` — `docker-compose.yml`, `caddy/Caddyfile`, `backend/` (salinan kode + `Dockerfile` staging + `.env` rahasia), `frontend/` (salinan + build staging), `media/`, `staticfiles/`, `backups/`, `logs/`, `backup-staging.sh`, `e2e_staging.py`, `e2e_throttle_redis.py`, berkas kredensial uji. Tidak ada yang masuk Git.

**Di repo (dokumentasi saja):** `docs/STAGING.md` (baru), `docs/DEPLOYMENT.md` (catatan `API_INTERNAL_URL`/`SECURE_SSL_REDIRECT` + rujukan staging), `docs/PRD.md` (ringkasan Tahap 10), `README.md` (tautan dokumen staging). Tidak ada perubahan kode fitur, migrasi, tipe API, atau `.env.example` yang berisi rahasia.

**Biaya:** nol. Image Docker publik (PostgreSQL/Redis/Caddy/Python) gratis; tidak ada layanan berbayar, VPS, domain, atau sertifikat yang dibeli. Staging publik nanti membutuhkan VPS/server dan domain/sertifikat (biaya ditentukan pemilik).

## 11. Kebutuhan & langkah manual sebelum staging publik / UAT

1. **Server/VPS staging** terpisah (atau layanan terkelola) dengan akses SSH; PostgreSQL 16 dan Redis 7 privat (tanpa IP publik), volume media persisten.
2. **Subdomain staging** (mis. `staging.<domain>` dan bila perlu `api.staging.<domain>`) + record DNS A/AAAA; jangan ubah DNS tanpa persetujuan pemilik. Sertifikat TLS valid via Caddy/Let's Encrypt atau penyedia.
3. **Environment staging** di server dengan secret baru (jangan salin secret dev/produksi): `DJANGO_SETTINGS_MODULE=config.settings.prod`, `DEBUG=False`, `ALLOWED_HOSTS` host staging, `SITE_URL`/`CSRF_TRUSTED_ORIGINS`/`CORS_ALLOWED_ORIGINS` origin https staging, `DATABASE_URL` DB staging, `REDIS_URL` Redis staging, `TRUST_PROXY_HEADERS=True` hanya di belakang proxy. Untuk provider: `MIDTRANS_IS_PRODUCTION=False` + Server Key sandbox `SB-` + Client Key sandbox (boleh `SB-` atau format baru non-SB) + `MIDTRANS_SIGNATURE_KEY` bila dashboard menyediakannya (kosong = Server Key), dan `BITESHIP_IS_PRODUCTION=False` + kunci `biteship_test.` (jangan mencampur mode/kunci).
4. **Build & deploy**: backend `pip install -r requirements/base.txt`, `collectstatic`, `migrate` hanya setelah backup, `buat_admin` + 2FA; frontend `npm ci && npm run build` dengan `API_INTERNAL_URL` yang tidak terkena redirect HTTPS (lihat §6), lalu `next start`; reverse proxy `/api/`, `/media/`, `/` dengan `Host`, `X-Forwarded-Proto`, `X-Forwarded-For`.
5. **Backup staging**: jadwalkan `pg_dump` + arsip media harian, retensi 7 harian/4 mingguan/3 bulanan, enkripsi & salin offsite, uji restore berkala; konfigurasikan log dan alert kegagalan.
6. **Job kedaluwarsa**: jadwalkan `batalkan_pesanan_kedaluwarsa` tiap 5 menit di server staging.
7. **Sandbox Midtrans & Biteship**: isi kredensial sandbox (jangan produksi), daftarkan URL webhook HTTPS staging, jalankan checklist `docs/DEPLOYMENT.md` §8, lalu ulangi uji checkout/riwayat/pembayaran/ongkir/resi.
8. **Monitoring**: uptime check, alert Redis/DB/disk/media/job/backup, evaluasi Sentry/GlitchTip; gunakan endpoint health yang sudah tersedia di kode setelah staging disinkronkan (`/api/v1/health/live/`, `/api/v1/health/ready/`, `/health`).
9. **Uji browser UAT**: jalankan alur admin/kasir/pembeli di browser nyata terhadap staging (Playwright E2E repo memakai mock API; staging ini baru diuji lewat HTTP/SSR), termasuk 2FA, upload foto, shift, dan (setelah kredensial sandbox ada) Snap/ongkir.
10. Untuk lab lokal di mesin ini: tambahkan `staging.mankota.test` → `127.0.0.1` di hosts file atau pakai `--resolve`/skrip uji, dan percayai `caddy/root.crt` bila ingin browser tanpa peringatan sertifikat.

## 12. Kesimpulan kelayakan UAT

- **Staging lokal** layak untuk uji internal terbatas: admin, kasir, keamanan, Redis/throttle, media, migrasi, backup/restore sudah terverifikasi nyata.
- **Belum layak untuk UAT menyeluruh/publik**: belum ada server/domain/HTTPS publik; checkout online, pembayaran (Midtrans sandbox), pengiriman/ongkir (Biteship sandbox), email, uji browser nyata, scheduler, backup offsite, dan monitoring belum tersedia/teruji.
- **Tahap 10 belum selesai penuh** sampai minimal server staging, domain/HTTPS, kredensial sandbox, dan jadwal backup/job disediakan dan diverifikasi.

## 13. Migrasi pending, backup, dan sinkronisasi staging (Tahap 13A)

Status per 27 Des 2026: migrasi baru Tahap 11.5/11.6 dan Tahap 13A **belum diterapkan ke database `mankota_staging`** dan tidak ada migrasi yang dijalankan ke database development (`mankota`) atau produksi. Status migrasi di bawah berasal dari audit terakhir (Tahap 11.6); database staging tidak di-query ulang pada Tahap 13A.

- Total migrasi proyek sekarang 62; staging (`mankota_staging`) memiliki 57 tercatat di `django_migrations` (berdasarkan audit terakhir), sehingga **5 migrasi pending**:
  - Empat dari audit Tahap 11.6: `audit 0009_alter_auditlog_action`, `notifications 0002_alter_notification_kind`, `orders 0007_pesanan_perlu_refund`, `orders 0008_pesanan_refund_catatan_pesanan_refund_diproses_oleh_and_more`.
  - Satu baru Tahap 13A: `audit 0010_alter_auditlog_action` (menambah pilihan action `password_reset`; non-destruktif, tidak mengubah data).
- File migrasi untracked di repo yang wajib di-commit sebelum rilis: `audit 0006–0010`, `notifications 0001–0002`, `orders 0005–0008`, `pos 0003`.
- `python manage.py makemigrations --check --dry-run` → `No changes detected`; `manage.py check` → 0 isu (diverifikasi lokal Tahap 13A).

### 13.1 Prosedur backup sebelum migrasi (wajib)

Jangan menjalankan `migrate` sebelum langkah ini selesai dan diverifikasi. Detail umum ada di `docs/BACKUP_RESTORE.md`.

1. Pastikan target adalah database staging (`mankota_staging`), bukan `mankota`/produksi; hentikan sementara penulis (backend/job) atau jendela pemeliharaan.
2. `pg_dump -Fc` database staging ke folder backup di luar repo; simpan checksum SHA256 dan verifikasi `pg_restore --list` sukses.
3. Backup media staging (`tar`/`rsync`), simpan checksum; salin dump + media terenkripsi ke lokasi offsite sesuai SOP.
4. Verifikasi checksum ulang sebelum restore/migrasi; jangan mengandalkan file dump tanpa verifikasi.
5. Baru setelah backup terverifikasi: `python manage.py migrate --plan`, lalu `python manage.py migrate --noinput` hanya ke `mankota_staging`.
6. Pasca-migrasi: `showmigrations` (0 pending), `manage.py check`, `rekonsiliasi_stok`, lalu uji smoke health/login admin+kasir/pesanan. Rollback darurat hanya setelah backup + persetujuan; rollback `orders 0007`/`0008` dapat menghapus data refund, `audit 0009`/`0010` hanya mengembalikan pilihan action.

### 13.2 Prosedur sinkronisasi kode dan build ulang frontend

Staging lokal yang berjalan saat audit Tahap 13A memakai salinan kode lama (Tahap 10) dan belum memuat hardening Tahap 11.5/11.6/13A. Sebelum UAT ulang:

1. Backup database + media staging (§13.1) sebelum perubahan apa pun.
2. Sinkronkan salinan backend staging dari working tree/commit yang disetujui (kode `backend/`), **tanpa** menyalin `.env`, `media/`, `staticfiles/`, venv, atau cache; jangan menimpa `.env` staging.
3. Periksa hanya **nama** variabel `.env` staging (jangan cetak nilai): pastikan `MIDTRANS_*`, `BITESHIP_*` (termasuk `BITESHIP_IS_PRODUCTION`), `DJANGO_SETTINGS_MODULE=config.settings.prod`, `DATABASE_URL`, `REDIS_URL`, dan origin https terisi sesuai kebutuhan; perbaiki duplikasi nama variabel bila ada tanpa mencetak nilai secret.
4. Terapkan migrasi pending setelah backup (§13.1), lalu build ulang/restart container backend staging (`docker compose up -d --build backend`) dan bersihkan cache Python lama bila perlu.
5. Sinkronkan salinan `frontend/` (tanpa `node_modules`, `.next`, dan file `.env` lokal staging), jalankan `npm ci` + `npm run build` dengan env staging yang sama (`API_INTERNAL_URL` loopback reverse proxy, `NEXT_PUBLIC_SITE_URL`, `NEXT_PUBLIC_API_URL` kosong), lalu restart `next start` port 3001.
6. Verifikasi ulang lewat HTTPS lokal: endpoint health (`/api/v1/health/live/`, `/api/v1/health/ready/`, `/health`), login admin+2FA, katalog, kasir, dan pemeriksaan Redis/throttle; jangan menyimpulkan staging siap UAT publik tanpa server/domain/SSL publik dan kredensial sandbox yang terverifikasi.
