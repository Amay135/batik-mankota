# Notifikasi Internal (Tahap 6)

## Saluran
- **Internal dashboard/storefront**: tabel `notifications_notification`, endpoint `GET /notifikasi/` (20 terbaru per halaman + `jumlah_belum_dibaca`), `POST /notifikasi/{id}/baca/`, `POST /notifikasi/baca-semua/`. semua role login hanya membaca/menandai barisnya sendiri.
- **Email (opsional)**: hanya bila `EMAIL_HOST` diisi di `.env`; `key` dipakai `send_mail` setelah commit. Tanpa SMTP, tidak ada email. Belum ada WhatsApp Business API, SMS, atau push.

## Peristiwa & penerima
| Peristiwa | Key idempotensi | Penerima |
|---|---|---|
| Pesanan online baru (`buat_pesanan`) | `order-new-{nomor}` | semua admin aktif |
| Pembayaran berhasil (status gateway resmi) | `order-paid-{nomor}` | admin + pembeli |
| Pesanan dibatalkan (pembeli/gateway/kedaluwarsa) | `order-cancel-{nomor}` | admin + pembeli |
| Pesanan diproses | `order-processed-{nomor}` | pembeli |
| Pesanan dikirim | `order-shipped-{nomor}` | pembeli + admin |
| Pengiriman diperbarui (webhook Biteship) | `order-ship-{nomor}-{status}` | admin |
| Pesanan selesai | `order-completed-{nomor}` | pembeli |
| Pembayaran Midtrans masuk setelah pesanan batal/kedaluwarsa | `order-refund-{nomor}` | semua admin aktif |
| Transaksi POS berhasil | `pos-{nomor}` | kasir pembuat transaksi |

## Keamanan & ketahanan
- Notifikasi hanya dibuat dari service backend setelah validasi (webhook tetap memverifikasi signature dan cek ulang status).
- Constraint unik `(user, key)` mencegah duplikasi saat webhook/retry berulang.
- Penulisan notifikasi dibungkus savepoint (`transaction.atomic`) + `try/except`; kegagalan hanya di-log dan tidak membatalkan transaksi. Kegagalan email (`on_commit`) juga hanya di-log sebagai jenis galat (tanpa alamat email/kredensial); tidak ada retry otomatis sehingga email tidak terkirim ganda saat operasi diulang.
- Koneksi SMTP dibatasi `EMAIL_TIMEOUT` (default 10 detik, bisa diatur lewat env) agar SMTP menggantung tidak menahan request setelah commit.
- Tanpa `EMAIL_HOST`, `EMAIL_BACKEND` memakai dummy backend (bukan console backend) sehingga isi email/alamat penerima tidak pernah tercetak ke log/stdout. Di produksi, `EMAIL_HOST` terisi selalu memakai SMTP backend.
- **Keterbatasan (belum ada antrean)**: email dikirim sinkron di `on_commit` oleh proses web (tanpa Celery/RQ di repo). Transaksi bisnis tetap tersimpan walau SMTP gagal/timeout, tetapi request dapat menunggu hingga `EMAIL_TIMEOUT` per email setelah commit. Tidak ada antrean/retry terjadwal; bila volume email meningkat atau diperlukan retry otomatis, tambahkan worker antrean (Celery/RQ) dan pindahkan `_email_aman` ke task idempoten berbasis `Notification` (key unik). Gunakan `shortcut: ...` di `config/settings/base.py`.
- Penandaan refund manual selesai tidak membuat notifikasi baru (hanya riwayat + audit log); notifikasi `manual_refund` hanya dibuat sekali per pesanan (key `order-refund-{nomor}`).
- Isi notifikasi tidak memuat token/secret; tautan berupa path internal frontend. Data pelanggan hanya dikirim ke pemilik pesanan.

## Konfigurasi environment (backend/.env)
```
EMAIL_HOST=            # kosong = email nonaktif
EMAIL_PORT=587
EMAIL_HOST_USER=
EMAIL_HOST_PASSWORD=
EMAIL_USE_TLS=True
EMAIL_TIMEOUT=10        # detik, batas waktu koneksi/operasi SMTP
DEFAULT_FROM_EMAIL=no-reply@mankota.id
```

## Pengujian
- `backend/apps/notifications/tests/test_notifikasi.py`: izin, tandai baca, idempotensi, kegagalan notifikasi/email tidak menggagalkan transaksi, notifikasi POS, email hanya bila SMTP aktif.
- `backend/apps/orders/tests/test_ongkir_midtrans.py`: webhook berulang tidak menggandakan notifikasi.
- E2E: lonceng notifikasi dirender di header; `GET /notifikasi/` di-mock per pengguna.
