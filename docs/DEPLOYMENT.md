# Deployment Produksi — Batik Mankota

Panduan ini menggambarkan konfigurasi **aktual** di repo per Tahap 8 (26 Des 2026). Repo belum menyertakan Dockerfile produksi, konfigurasi Nginx/Caddy, atau pipeline deploy; langkah di bawah adalah deployment manual satu VPS/beberapa layanan terkelola. Jangan memakai kredensial produksi untuk pengujian.

Untuk lingkungan staging yang terpisah dari development/produksi beserta hasil audit Tahap 10, lihat [STAGING.md](STAGING.md).

## 1. Topologi yang direkomendasikan

```
Cloudflare (WAF/TLS, opsional)
        │
Nginx/Caddy (HTTPS 443)
  ├── /api/   → Gunicorn Django 127.0.0.1:8000 (langsung, tanpa lewat Next)
  ├── /media/ → volume media (alias folder backend/media) atau object storage/CDN
  └── /       → Next.js `next start` 127.0.0.1:3000
PostgreSQL 16 (jaringan privat) · Redis 7 (jaringan privat)
Job cron/systemd: batalkan_pesanan_kedaluwarsa tiap 5 menit
```

Variasi yang juga didukung: browser memanggil Next `/api` dan `/media` (rewrite Next ke `API_INTERNAL_URL`). Bila memakai pola itu, pastikan reverse proxy meneruskan `Host`, `X-Forwarded-Proto: https`, dan `X-Forwarded-For` yang benar, dan **`/media/` tetap dilayani proxy/storage** (lihat §4).

## 2. Backend (Django + Gunicorn)

1. Python 3.12, `pip install -r requirements/base.txt` (produksi tidak perlu `dev.txt`).
2. Isi `backend/.env` (jangan commit). `DJANGO_SETTINGS_MODULE=config.settings.prod` wajib dipakai saat `manage.py`, systemd, dan Gunicorn; `config/wsgi.py` sudah default `config.settings.prod`.
3. `config.settings.prod` menolak saat start bila: `SECRET_KEY` kosong/placeholder, `REDIS_URL` kosong, `DATABASE_URL` bukan PostgreSQL, `ALLOWED_HOSTS` kosong/`*`, `CSRF_TRUSTED_ORIGINS` kosong/bukan https, `CORS_ALLOWED_ORIGINS` bukan https/`*`, atau `SITE_URL` bukan https publik.
4. Jalankan migrasi **hanya setelah backup** (§9 dan `docs/BACKUP_RESTORE.md`):
   `python manage.py migrate --noinput`
   Saat ini ada migrasi untracked yang wajib di-commit lebih dulu: `audit 0006–0009`, `notifications 0001–0002`, `orders 0005–0008`, `pos 0003` (lihat PRD Tahap 8, 11.5 & 11.6).
5. `python manage.py collectstatic --noinput` (static Django; UI memakai aset Next).
6. `python manage.py buat_admin` sekali untuk admin pertama (admin wajib 2FA, tanpa Django admin).
7. Jalankan `gunicorn config.wsgi:application --bind 127.0.0.1:8000 --workers 3 --timeout 30`. Contoh unit systemd:

   ```ini
   [Service]
   WorkingDirectory=/srv/mankota/backend
   EnvironmentFile=/srv/mankota/backend/.env
   ExecStart=/srv/mankota/venv/bin/gunicorn config.wsgi:application --bind 127.0.0.1:8000 --workers 3 --timeout 30
   Restart=always
   ```

Kesehatan proses (publik, hanya GET, tanpa detail konfigurasi/secret):
- **Liveness backend**: `GET /api/v1/health/live/` → `200 {"status":"ok"}` selama proses Django hidup (tidak memeriksa DB/Redis).
- **Readiness backend**: `GET /api/v1/health/ready/` (dan alias lama `GET /api/v1/health/`) memeriksa `SELECT 1` ke PostgreSQL (timeout koneksi 2 dtk) + operasi baca nyata ke cache/Redis (timeout 1 dtk) → `200 {"status":"ok","timestamp":"ISO-8601","checks":{"database":"ok","redis":"ok"}}` atau `503 {"status":"unavailable","timestamp":"...","checks":{"database":"gagal","redis":"ok"}}` (nilai `gagal`/`ok` per dependensi, tanpa galat/connection string); kegagalan juga dicatat di log sebagai `Health readiness gagal (db=... cache=...)`.
- **Liveness frontend**: `GET /health` (Next.js, proses Next saja).
Gunakan liveness untuk restart otomatis proses dan readiness untuk alert/load balancer. Alarm juga bisa memakai respons 503 `CACHE_KEAMANAN_TIDAK_TERSEDIA` pada endpoint auth sebagai indikator Redis mati.

## 3. Frontend (Next.js)

1. Node.js 20 (`.nvmrc` = 20), `npm ci` (pakai lockfile), `npm run build`, lalu `npm run start` di 127.0.0.1:3000.
2. **`API_INTERNAL_URL` dibaca saat build** oleh `next.config.ts` (rewrite `/api` dan `/media`), dan juga oleh Server Components. Isi URL backend internal sebelum `npm run build`. **Jangan arahkan langsung ke Gunicorn HTTP (mis. `http://127.0.0.1:8000`) saat `SECURE_SSL_REDIRECT=True`**: SSR Next akan menerima `301` ke `https://127.0.0.1:8000` (port HTTP) lalu gagal — terverifikasi di audit staging Tahap 10. Gunakan URL HTTPS publik/internal yang memang dilayani TLS (dan CA-nya tepercaya oleh Node, mis. `NODE_EXTRA_CA_CERTS` untuk CA internal), atau listener reverse proxy loopback yang menyetel `X-Forwarded-Proto: https` saat meneruskan ke Gunicorn (contoh: `http://127.0.0.1:8080` → `backend:8000`).
3. `NEXT_PUBLIC_SITE_URL=https://mankota.id` untuk metadata/OG. `NEXT_PUBLIC_API_URL` biarkan kosong bila browser memakai proxy same-origin `/api`; bila diisi absolut, CSP middleware otomatis menambahkan origin itu ke `connect-src`/`img-src`, tetapi pastikan CORS backend mengizinkan origin frontend.
4. `NEXT_PUBLIC_*` terlihat publik: jangan isi rahasia. Rahasia (Midtrans server key, Biteship key, email, DB, Redis) hanya di backend.
5. CSP nonce aktif di produksi (tanpa `unsafe-inline`/`unsafe-eval` pada `script-src`); semua halaman dinamis. `style-src` masih `'unsafe-inline'` (atribut style React/overlay Snap) — lihat PRD Tahap 7.8.

## 4. Reverse proxy, cookie, CSRF, media

Contoh inti Nginx (sesuaikan domain/path):

```nginx
server {
    listen 443 ssl http2;
    server_name mankota.id;

    location /api/ {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }
    location /media/ {
        alias /srv/mankota/backend/media/;
        expires 30d;
        add_header X-Content-Type-Options nosniff;
    }
    location / {
        proxy_pass http://127.0.0.1:3000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }
}
```

- **Media kritis:** Django hanya menyajikan `/media/` saat `DEBUG=True`. Di produksi (`DEBUG=False`) `/media/` harus dilayani reverse proxy dari volume `MEDIA_ROOT` (atau object storage/CDN). Karena frontend mengganti `/media/` ke backend, tanpa aturan proxy ini foto produk/logo akan 404. Folder `backend/media/` harus volume persisten dan ikut dibackup.
- **Cookie & CSRF:** backend memakai sesi Django + CSRF. Cookie `sessionid` `HttpOnly; Secure; SameSite=Lax`; `csrftoken` `Secure; SameSite=Lax` dan sengaja tidak HttpOnly karena dibaca JS untuk header `X-CSRFToken`. `CSRF_TRUSTED_ORIGINS` wajib berisi origin https yang dilihat browser (mis. `https://mankota.id`; bukan domain API, kecuali browser memanggil API langsung). Bila frontend dan API beda subdomain, set `COOKIE_DOMAIN=.mankota.id`.
- `ALLOWED_HOSTS` harus memuat nama host yang diterima Django (mis. `mankota.id`, `api.mankota.id`), bukan wildcard.
- `TRUST_PROXY_HEADERS=True` hanya bila backend tidak bisa diakses langsung dari internet; dipakai untuk IP throttle/audit dari `X-Forwarded-For`.
- `SECURE_SSL_REDIRECT` + `SECURE_PROXY_SSL_HEADER` mewajibkan proxy mengirim `X-Forwarded-Proto: https`; bila tidak, Django akan redirect loop.
- CORS: `CORS_ALLOWED_ORIGINS` hanya origin frontend https (atau kosong bila same-origin); jangan `*`. `CORS_ALLOW_CREDENTIALS=True`.

### Webhook publik (HTTPS)

- Midtrans: `https://<domain-api>/api/v1/pembayaran/webhook/` (langsung ke Django, tanpa sesi/CSRF; signature SHA512 + cek ulang status). Signature diverifikasi dengan `MIDTRANS_SIGNATURE_KEY`; bila kosong memakai `MIDTRANS_SERVER_KEY` (integrasi lama). `MIDTRANS_SIGNATURE_KEY_PREVIOUS` (opsional) ikut diterima hanya selama rotasi. Tanpa `MIDTRANS_SERVER_KEY` yang valid sesuai mode sandbox/produksi (`SB-` = sandbox, guard sementara Server Key), webhook ditolak `403` (bukan 502); Snap juga `502` bila kunci server/client tidak sesuai mode (Client Key non-SB diterima di sandbox; Client Key `SB-` ditolak saat produksi).
- Biteship: `https://<domain-api>/api/v1/pengiriman/webhook/` dengan header kustom `X-Mankota-Webhook: <BITESHIP_WEBHOOK_SECRET>` (nama header mengikuti `BITESHIP_WEBHOOK_HEADER`). Body kosong (ping uji registrasi) dijawab `200` tanpa secret karena tidak mengubah data; payload berisi data wajib secret. Payload divalidasi (`order_id` cocok, `courier_tracking_id` yang sudah tersimpan tidak boleh berbeda, status dikenal, status maju monoton tanpa regresi, duplikat tidak menambah riwayat/notifikasi). Status `delivered` dari payload baru diterapkan setelah endpoint tracking resmi Biteship mengonfirmasi (respons tracking harus valid & identitas cocok). Respons `POST /orders` 200 tanpa `id` dianggap ambigu (penanda `menunggu_biteship` dipertahankan); 200 dengan `id` tetapi `courier.tracking_id` belum ada dianggap sukses tanpa tracking (disimpan, resi menyusul); 4xx/`success:false` tanpa `id` = ditolak (aman dicoba lagi). **Keterbatasan replay**: Biteship tidak menandatangani body/timestamp; header `X-Biteship-Delivery-Id` sama antar-retry (bukan bukti keaslian). Mitigasi = TLS, secret header konstan-waktu, validasi `event`/identitas, state machine monoton, verifikasi `delivered` ke API resmi, idempotensi riwayat/notifikasi. Rotasi secret dilakukan serentak di dashboard Biteship dan env backend.
- Webhook tidak di-throttle; jangan pasang rate limit proxy yang memblokir retry provider.

## 5. Environment variables

Jangan menaruh nilai rahasia di laporan/commit. `backend/.env.example` dan `frontend/.env.example` adalah daftar nama variabel.

### Backend

| Variabel | Wajib prod | Kegunaan |
|---|---|---|
| `DJANGO_SETTINGS_MODULE` | Ya (`config.settings.prod`) | Memilih settings produksi |
| `SECRET_KEY` | Ya | Kunci kriptografi Django/sesi; acak panjang (>=50 karakter), jangan pakai contoh |
| `DEBUG` | Ya (`False`) | Prod memaksa `False`; jangan aktifkan |
| `ALLOWED_HOSTS` | Ya | Host Django dipisah koma, tanpa `*` |
| `DATABASE_URL` | Ya | URL PostgreSQL (`postgres://...`/`postgresql://...`); SQLite ditolak prod |
| `REDIS_URL` | Ya | Redis cache/throttle/lockout 2FA; wajib prod |
| `SITE_URL` | Ya | Origin publik https frontend (QR lama, callback Snap) |
| `CSRF_TRUSTED_ORIGINS` | Ya | Origin https browser untuk POST/CSRF |
| `CORS_ALLOWED_ORIGINS` | Perlu (https/kosong) | Origin browser yang boleh memanggil API lintas origin |
| `COOKIE_DOMAIN` | Opsional | Domain cookie lintas subdomain (mis. `.mankota.id`) |
| `TRUST_PROXY_HEADERS` | Opsional (default `False`) | Pakai `X-Forwarded-For` di belakang proxy tepercaya |
| `LOG_LEVEL` | Opsional (default `INFO`) | Level log root (`DEBUG`/`INFO`/`WARNING`/`ERROR`) |
| `MIDTRANS_SERVER_KEY`, `MIDTRANS_CLIENT_KEY`, `MIDTRANS_IS_PRODUCTION` | Perlu untuk pembayaran online | **Server Key** (rahasia, backend) untuk autentikasi API Midtrans (Basic Auth); **Client Key** (dikirim ke frontend lewat SnapView) untuk Snap. `MIDTRANS_IS_PRODUCTION=False` untuk sandbox, `True` hanya dengan kunci produksi. Prod menolak start bila server/client key hanya salah satu terisi. Server Key memakai guard sementara prefix `SB-` = sandbox (prefix belum kontrak resmi Midtrans; tetap verifikasi runtime). Client Key tidak wajib berawalan `SB-` di sandbox; Client Key `SB-` ditolak saat produksi. Keduanya kosong = pembayaran online nonaktif (Snap menjawab 502 dengan pesan jelas). Jangan menulis kunci ganda di `.env` (kemunculan terakhir menang, termasuk baris kosong); periksa nama kunci ganda tanpa mencetak nilainya, sisakan satu baris berisi kunci yang benar, lalu restart proses |
| `MIDTRANS_SIGNATURE_KEY`, `MIDTRANS_SIGNATURE_KEY_PREVIOUS` | Opsional (disarankan) | **Signature Secret Key** khusus verifikasi signature webhook: SHA512(`order_id`+`status_code`+`gross_amount`+SignatureSecretKey), wajib berbeda dari Server/Client Key. Kosong = memakai `MIDTRANS_SERVER_KEY` (kompatibilitas lama). Bila terisi, Server Key tidak otomatis menjadi fallback. `MIDTRANS_SIGNATURE_KEY_PREVIOUS` hanya untuk masa transisi rotasi; **hapus setelah semua retry notifikasi dengan kunci lama selesai**. Signature Secret Key tanpa Server Key ditolak saat start prod. Tidak pernah dikirim ke frontend/log |
| `BITESHIP_API_KEY`, `BITESHIP_IS_PRODUCTION`, `BITESHIP_BASE_URL`, `BITESHIP_COURIERS`, `BITESHIP_WEBHOOK_HEADER`, `BITESHIP_WEBHOOK_SECRET` | Perlu untuk ongkir/resi/webhook | Kunci Biteship (`biteship_test.` = pengujian/sandbox, `biteship_live.` = produksi) dan verifikasi webhook. `BITESHIP_IS_PRODUCTION` (default `False`) wajib cocok dengan prefix kunci; prod menolak start bila prefix tidak dikenal atau tidak sesuai mode. Kunci kosong = ongkir/pengiriman nonaktif |
| `TOKO_NAMA`, `TOKO_TELEPON`, `TOKO_ALAMAT`, `TOKO_KODE_POS` | Perlu untuk pengiriman | Data asal penjemputan Biteship |
| `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `EMAIL_USE_TLS`, `EMAIL_TIMEOUT` (default 10 detik), `DEFAULT_FROM_EMAIL` | Opsional | Email notifikasi; tanpa `EMAIL_HOST` email tidak dikirim (backend dummy, **bukan** console backend, sehingga isi/alamat email tidak masuk log). Dengan `EMAIL_HOST` prod memakai SMTP. Email dikirim sinkron di `on_commit`; kegagalan/timeout SMTP hanya di-log (jenis galat, tanpa alamat email/kredensial), tidak membatalkan transaksi; belum ada antrean/retry otomatis |
| `POSTGRES_PASSWORD` | Hanya dev/local compose | Password container PostgreSQL lokal; tidak dibaca Django |
| `XENDIT_API_KEY`, `STORAGE_*`, `SENTRY_DSN`, `WEB_REVALIDATE_URL`, `REVALIDATE_SECRET` | Belum dipakai | Disiapkan untuk pengembangan berikutnya; tidak mengaktifkan fitur |

### Frontend

| Variabel | Wajib | Kegunaan |
|---|---|---|
| `API_INTERNAL_URL` | Ya (server/build) | URL backend internal untuk SSR dan rewrite `/api`, `/media`; dibaca saat build |
| `NEXT_PUBLIC_SITE_URL` | Ya | URL publik situs untuk metadata/OG |
| `NEXT_PUBLIC_API_URL` | Opsional | Kosong = same-origin proxy Next; absolut hanya bila browser memanggil API langsung |
| `REVALIDATE_SECRET`, `SENTRY_DSN` | Belum dipakai | Placeholder pengembangan; jangan andalkan untuk monitoring |

## 6. Redis dan pekerjaan terjadwal

- Redis dipakai untuk throttle DRF, lockout TOTP, cache publik, cache tarif ongkir, dan cache QR. Tidak ada Celery/RQ/beat di repo.
- Redis mati: cache publik (katalog, pengaturan publik, QR) fail-open; login/daftar/reset password/2FA/lockout/throttle provider eksternal fail-closed `503 CACHE_KEAMANAN_TIDAK_TERSEDIA`. Redis pulih → otomatis aktif kembali. Pasang alert untuk redis down dan 503 tersebut.
- Job kedaluwarsa pesanan: `python manage.py batalkan_pesanan_kedaluwarsa` (sekali, aman diulang) atau `--ulangi --interval 300` (proses terus-menerus). Jadwalkan tiap 5 menit:

  ```cron
  */5 * * * * cd /srv/mankota/backend && /srv/mankota/venv/bin/python manage.py batalkan_pesanan_kedaluwarsa >> /var/log/mankota/expiry.log 2>&1
  ```

  Alternatif systemd timer: unit `mankota-expiry.service` (`Type=oneshot`, `ExecStart=... batalkan_pesanan_kedaluwarsa`) + `mankota-expiry.timer` (`OnCalendar=*:0/5`, `Persistent=true`). Windows Task Scheduler: tugas harian dengan "Repeat task every 5 minutes" / `schtasks /SC MINUTE /MO 5` (contoh lengkap di `docs/PESANAN.md`). **Pilih satu mekanisme saja** (cron ATAU systemd timer ATAU Task Scheduler ATAU `--ulangi`), jangan menjalankan ganda. Tanpa job ini pesanan tanpa transaksi Midtrans tidak pernah dilepas stoknya. Bila worker berhenti, jalankan manual dan cek `expiry.log`; job tidak menambah Celery.
- Job kedaluwarsa membatalkan pesanan **tanpa Snap token/transaksi Midtrans** secara lokal (tanpa memanggil Midtrans) dan melepas reservasi. Pesanan yang sudah punya Snap token/transaksi Midtrans memeriksa status resmi Midtrans dulu; Midtrans tidak terjangkau = dilewati dan retry putaran berikutnya; status pending = ditunda sampai status final Midtrans. Perintah `--ulangi` mencatat putaran gagal ke stderr dan lanjut.
- Rekonsiliasi stok manual: `python manage.py rekonsiliasi_stok`.

## 7. Logging dan monitoring

- Log backend keluar ke console (stderr) dengan format `waktu level logger [request_id] pesan`; level diatur `LOG_LEVEL`. Setiap respons API memiliki header `X-Request-ID` (nilai aman dari klien dipakai ulang, selain itu dibuat UUID).
- Yang tercatat: kegagalan Redis (dibatasi 1x/60 detik), penolakan webhook signature/secret, galat HTTP/jaringan Midtrans & Biteship (tanpa kunci/payload), status Midtrans tak dikenal, webhook Biteship status tak dikenal / tracking tidak cocok, webhook `delivered` tanpa `tracking_id`, pembayaran terlambat setelah pesanan batal (ditandai `perlu_refund` + notifikasi admin, bukan hanya log), penandaan refund manual selesai, ringkasan tiap putaran job kedaluwarsa + pesanan yang dilewati karena Midtrans tak terjangkau, kegagalan notifikasi/email (jenis galat tanpa alamat email/kredensial), perubahan status pembayaran, health readiness gagal, dan galat konsumsi stok. Secret tidak pernah ditulis ke log.
- Health check: `GET /api/v1/health/live/` (liveness Django), `GET /api/v1/health/ready/` + alias `GET /api/v1/health/` (readiness DB + Redis; `200/503` berisi `status`, `timestamp`, `checks.database`, `checks.redis`), `GET /health` (liveness Next.js). Pantau juga log job kedaluwarsa (file/log stderr) dan antrean refund manual di dashboard pesanan (`status_refund=perlu`); belum ada exporter/alert otomatis terpasang.
- Troubleshooting layanan:
  - **PostgreSQL**: readiness `checks.database` harus `ok`; cek manual `psql "$DATABASE_URL" -c "SELECT 1"` atau health readiness → 503 bila gagal terhubung (timeout koneksi 2 dtk, tidak menggantung).
  - **Redis**: `redis-cli -u "$REDIS_URL" ping` → `PONG`; readiness `checks.redis` harus `ok`. Bila Redis mati: publik tetap 200 (fail-open), login/2FA/throttle provider 503 `CACHE_KEAMANAN_TIDAK_TERSEDIA` (fail-closed).
  - **Celery/worker**: tidak ada Celery/worker di repo. Background job adalah management command `batalkan_pesanan_kedaluwarsa`. Linux: `systemctl status mankota-expiry.timer` (atau `crontab -l`), `tail -n 20 /var/log/mankota/expiry.log`. Windows: `schtasks /Query /TN "Mankota Expiry" /V /FO LIST` (periksa `Status`, `Last Run Time`, `Last Result`) dan `Get-Content backend\logs\expiry.log -Tail 20`; wrapper `.cmd` merotasi log di atas 5 MB ke `expiry.log.1`. Job tidak dianggap sehat hanya karena Django hidup — pastikan `Last Result` 0 dan ada baris putaran terbaru.
  - **Provider eksternal**: readiness sengaja tidak memanggil Midtrans/Biteship (tidak wajib untuk liveness). Baca status lewat validasi env saat start + log `Midtrans HTTP`/`Midtrans tidak dapat dihubungi`/`Biteship HTTP`/`Biteship tidak dapat dihubungi`; kegagalan menghasilkan 502 ke pengguna. Webhook tanpa signature/secret valid ditolak 403 dan dicatat.
  - **Log**: aplikasi menulis ke console/stderr (di produksi tangkap dengan `journalctl -u ...`; rotasi oleh journald). Untuk cron yang mengarahkan log ke file, pakai logrotate (contoh `/etc/logrotate.d/mankota`: `daily`, `rotate 7`, `compress`, `missingok`, `notifempty`, `copytruncate`). Jangan hapus log lama saat troubleshooting.
- Pola log yang layak dijadikan alert (semua tanpa secret/PII): `Health readiness gagal`, `Midtrans HTTP`/`Midtrans tidak dapat dihubungi`, `Biteship HTTP`/`Biteship tidak dapat dihubungi`, `Gagal mengirim email notifikasi`, `Putaran gagal`, `Pembayaran masuk untuk pesanan batal`, `Webhook Biteship ditolak`/`Webhook Midtrans ditolak`. Kegagalan provider bersifat 502 ke pengguna dan dicatat di log; kegagalan email tidak mengubah transaksi; job kedaluwarsa mencatat ringkasan tiap putaran. Belum ada layanan monitoring eksternal yang dipasang (jangan kirim data keluar tanpa izin).
- Frontend: error boundary mencatat `console.error`; belum ada pengiriman error ke server. Rekomendasi: Sentry (atau GlitchTip/self-hosted), Uptime Kuma/healthcheck eksternal, rotasi log (`journald`/`logrotate`), alert disk/DB/Redis/queue job. Jangan pasang layanan berbayar tanpa persetujuan pemilik.
- `SENTRY_DSN` di `.env.example` belum diimplementasikan.

## 8. Pengujian manual layanan sandbox (belum terverifikasi tanpa kredensial)

**Midtrans sandbox** — isi `MIDTRANS_SERVER_KEY` sandbox (berawalan `SB-`), `MIDTRANS_CLIENT_KEY` sandbox (boleh berawalan `SB-` atau format baru non-SB seperti `Mid-client-`), `MIDTRANS_IS_PRODUCTION=False`, dan bila tersedia `MIDTRANS_SIGNATURE_KEY` sesuai dashboard Midtrans (kosong = pakai Server Key). Jangan memakai kunci produksi. Prosedur rotasi Signature Secret Key: (1) isi kunci baru di `MIDTRANS_SIGNATURE_KEY` dan kunci lama di `MIDTRANS_SIGNATURE_KEY_PREVIOUS`, restart; (2) pastikan webhook dengan kunci baru sukses dan retry notifikasi lama tertampung; (3) kosongkan `MIDTRANS_SIGNATURE_KEY_PREVIOUS`, restart. Jangan pernah menaruh nilai kunci di laporan/log. Bila di `.env` ada nama kunci ganda, sisakan satu baris saja (kemunculan terakhir menang; baris kosong dapat menimpa kunci terisi) dan pastikan server + client key berasal dari mode yang sama. Ekspos webhook lewat tunnel HTTPS, daftarkan URL webhook Midtrans. Uji berurutan: buat pesanan sintetis → buka Snap popup di browser → bayar sukses (VA/kartu uji sandbox) → pastikan status `dibayar`, reservasi dikonsumsi sekali, stok berkurang sekali; ulangi webhook 3x (idempoten); uji `expire`/`cancel`/`failure` → status `dibatalkan`, reservasi dilepas sekali; uji pembayaran setelah batal/kedaluwarsa → status tetap batal, stok tidak dikonsumsi ulang, pesanan ditandai `perlu_refund` dan admin mendapat notifikasi + riwayat "perlu refund manual"; lalu uji penyelesaian refund manual admin (`status_refund=perlu`, `POST admin/pesanan/{nomor}/refund/` → field refund terisi, status tetap batal, audit `manual_refund`, request ulang idempoten); uji status tak dikenal → 400 tanpa perubahan; uji sinkron status; uji pesanan tanpa transaksi lewat job kedaluwarsa (HTTP 404 Midtrans ditangani sebagai `None`); pastikan status lunas tidak mundur; uji webhook tanpa server key → 403. Catat hasil. Tanpa kredensial: status **belum dapat diverifikasi**; test otomatis hanya memakai klien palsu.

**Biteship sandbox** — isi `BITESHIP_API_KEY=biteship_test...`, `BITESHIP_IS_PRODUCTION=False`, `BITESHIP_WEBHOOK_SECRET` acak, `TOKO_*` valid, `BITESHIP_COURIERS`. Jangan mencampur kunci `biteship_live.` dengan mode uji (atau sebaliknya); aplikasi menolak konfigurasi yang tidak sesuai mode sebelum request provider. Uji `GET /api/v1/ongkir/opsi/` (tarif), buat pesanan sintetis, `POST /api/v1/pesanan/{nomor}/pengiriman/` oleh kasir (id order + tracking + resi + link lacak tersimpan; respons 200 tanpa `id` harus gagal aman dengan penanda `menunggu_biteship`; respons 200 ber-`id` tanpa `tracking_id` diterima sebagai sukses tanpa tracking), `GET /lacak/`, daftarkan webhook di dashboard Biteship (catat apakah ping registrasi mengirim body kosong dan/atau header secret), kirim payload status mundur/tak dikenal/tracking_id berbeda → diabaikan tanpa regresi; kirim ulang payload delivered saat tracking resmi belum delivered → status belum selesai/`status_kirim` bukan `delivered`; setelah tracking resmi `delivered` → status selesai; kirim webhook ganda (idempoten, riwayat/notifikasi tidak bertambah); simulasi timeout/5xx/JSON rusak → penanda `menunggu_biteship` dipertahankan, retry ditolak, rekonsiliasi manual di dashboard Biteship; jangan buat order produksi/menimbulkan biaya. Catat bahwa Biteship tidak menandatangani body/timestamp webhook (`X-Biteship-Delivery-Id` hanya dedupe antar-retry) sehingga replay dimitigasi lewat secret statis + state machine + verifikasi API. Tanpa kredensial: status **belum dapat diverifikasi**; test otomatis hanya memakai klien palsu.

## 9. Urutan rilis, migrasi, dan rollback

1. Backup database + media (lihat `docs/BACKUP_RESTORE.md`) dan simpan dump di luar server.
2. Deploy kode versi baru (backend & frontend), set env; `npm ci && npm run build` untuk frontend.
3. Jalankan migrasi di jendela pemeliharaan/maintenance; jangan jalankan migrasi ke database development/utama saat audit.
4. Restart Gunicorn/Next; cek header `X-Request-ID`, login admin + 2FA, katalog, checkout, job kedaluwarsa, log.
5. Rollback aplikasi: deploy ulang artefak/commit versi sebelumnya dan restart proses. **Migrasi tidak di-rollback otomatis**; karena itu backup sebelum migrasi wajib. Bila migrasi merusak data, ikuti SOP restore ke database baru di `docs/BACKUP_RESTORE.md`, bukan menimpa database produksi.
6. Rollback migrasi (hanya darurat, setelah backup langkah 1, di jendela pemeliharaan, dengan aplikasi versi lama yang tidak memakai bidang baru): rollback migrasi dapat **menghapus kolom/data** — `python manage.py migrate orders 0007` menghapus `refund_selesai_pada`/`refund_diproses_oleh`/`refund_catatan`, `orders 0006` menghapus `perlu_refund` (jejak refund manual ikut hilang; riwayat status tetap ada), `notifications 0001` hanya mengembalikan pilihan `kind`, `audit 0008` hanya mengembalikan pilihan `action`. Migrasi destruktif/perubahan skema luas memerlukan backup + persetujuan pemilik dan sebaiknya dipulihkan dari backup ke database baru, bukan di-reverse manual. Selalu jalankan `python manage.py showmigrations` sebelum dan sesudah, dan jangan pakai `--fake` tanpa backup.
7. **Konfigurasi `.env`**: jangan menduplikasi nama variabel (mis. `MIDTRANS_SERVER_KEY`/`MIDTRANS_CLIENT_KEY`/`DATABASE_URL` tertulis dua kali dengan salah satunya kosong); python-dotenv memakai kemunculan terakhir sehingga nilai kosong dapat menimpa kunci terisi. Periksa dengan memeriksa nama kunci ganda tanpa mencetak nilainya.
8. Checklist rilis ada di `docs/PRD.md` Tahap 8.
