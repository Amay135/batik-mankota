# Pesanan pembeli: ulasan, pembatalan, tracking, job kedaluwarsa

Pelengkap `docs/MARKETPLACE.md` untuk alur pesanan pembeli.

## Endpoint baru / berubah

| Endpoint | Keterangan |
|---|---|
| `POST /api/v1/pesanan/{nomor}/batalkan/` | Pembeli membatalkan pesanannya sendiri. Hanya status `menunggu_pembayaran`. Sukses = 200 + pesanan; tidak boleh dibatalkan = 409 `PESANAN_TIDAK_BISA_DIBATALKAN`; untuk pesanan yang sudah punya Snap token/transaksi Midtrans dan Midtrans tak terjangkau = 502 (pesanan tidak berubah). Pesanan tanpa Snap token/transaksi Midtrans dibatalkan lokal tanpa memanggil Midtrans. |
| `GET /api/v1/pesanan/` dan `/pesanan/{nomor}/` | Tiap item kini membawa `produk_slug` (untuk menulis ulasan) dan `sudah_diulas`. |

Ulasan memakai endpoint yang sudah ada: `POST /api/v1/katalog/produk/{slug}/ulasan/` (hanya pembeli dengan pesanan `selesai`, satu ulasan per produk).

## Aturan pembatalan

1. Pesanan tanpa Snap token/transaksi Midtrans (`snap_token`, `id_transaksi`, `status_gateway` kosong) langsung dibatalkan lokal tanpa request Midtrans.
2. Untuk pesanan yang punya jejak Midtrans: status resmi Midtrans dicek dulu. Sudah settlement/capture = ditolak (pembayaran diterapkan ke pesanan); Midtrans tak terjangkau = 502 tanpa mengubah pesanan/reservasi.
3. Transaksi masih pending = ditutup lewat `POST /v2/{order_id}/cancel`, lalu status dibaca ulang dan diterapkan.
4. Belum ada transaksi di Midtrans (termasuk status 404 resmi saat Snap token sudah ada) = dibatalkan lokal. Reservasi dilepas lewat `inventory.release` (status `RELEASED`/`EXPIRED`), sekali saja (baris pesanan dikunci dan dicek ulang; aman bersamaan dengan webhook dan job kedaluwarsa; Snap token yang terbit bersamaan diperiksa dulu ke Midtrans). Pesanan lama yang belum memakai reservasi dikembalikan lewat `add_stock` (`RETURN_IN`).
5. Batas yang diketahui: Snap yang terbuka di tab lain tanpa memilih metode bayar belum punya transaksi di Midtrans. Bila dibayar setelah pembatalan/kedaluwarsa, status tetap `dibatalkan`, stok tidak dikonsumsi ulang, pesanan ditandai `perlu_refund=true` + riwayat + notifikasi admin (idempoten) untuk refund manual, dan tampil di dashboard pesanan.
6. Penyelesaian refund manual: admin memfilter `GET /api/v1/admin/pesanan/?status_refund=perlu`, melihat detail pesanan/transaksi, mengembalikan dana manual di luar sistem, lalu `POST /api/v1/admin/pesanan/{nomor}/refund/` dengan `{catatan}` opsional. Endpoint hanya untuk admin + 2FA, idempoten (permintaan ulang tidak menambah audit/riwayat/notifikasi), menyimpan `refund_selesai_pada`, `refund_diproses_oleh`, `refund_catatan`, mencatat riwayat + audit log `manual_refund`, dan tidak mengubah status pesanan maupun stok. Penandaan bukan bukti dana sudah dikembalikan Midtrans; refund otomatis belum ada.

## Job kedaluwarsa

Perintah: `python manage.py batalkan_pesanan_kedaluwarsa`. Jadwalkan salah satu:

- Cron (Linux): `*/5 * * * * cd /path/backend && DJANGO_SETTINGS_MODULE=config.settings.prod /path/venv/bin/python manage.py batalkan_pesanan_kedaluwarsa >> /var/log/mankota/expiry.log 2>&1`
- Task Scheduler (Windows): jalankan wrapper `backend/scripts/jalankan_job_kedaluwarsa.cmd` (merotasi `backend/logs/expiry.log` di atas 5 MB lalu menjalankan command dan meneruskan exit code). Action: `C:\path\backend\scripts\jalankan_job_kedaluwarsa.cmd "C:\path\python.exe"`; trigger tiap 5 menit; Start in `C:\path\backend`; `MultipleInstancesPolicy=IgnoreNew`, `StartWhenAvailable=true`, `ExecutionTimeLimit=PT5M`. Setel `DJANGO_SETTINGS_MODULE=config.settings.prod` di environment mesin bila bukan dev. Pastikan tidak ada tugas ganda dan tidak menjalankan `--ulangi` bersamaan dengan cron/Task Scheduler.
- Proses terus-menerus (dev, systemd, container): `python manage.py batalkan_pesanan_kedaluwarsa --ulangi --interval 300`. Putaran yang gagal dicatat ke stderr dan dicoba lagi; Ctrl+C untuk berhenti.
- Pesanan tanpa Snap token/transaksi Midtrans ditutup lokal tanpa memanggil Midtrans (tetap jalan walau `MIDTRANS_SERVER_KEY` kosong). Pesanan dengan Snap token/transaksi Midtrans memeriksa status resmi dulu: settlement/capture diterapkan sebagai lunas, pending ditunda, timeout/5xx/gagal jaringan = dilewati dan dicoba lagi (reservasi tidak dilepas karena Midtrans sedang tidak tersedia; timeout bukan bukti pembayaran gagal). Status 404 resmi Midtrans (transaksi belum ada) baru ditutup lokal.
- Setiap putaran selesai dicatat ke log aplikasi (`Job kedaluwarsa pesanan selesai: {...}`) dan ringkasan stdout memuat waktu mulai/selesai, status, jumlah diperiksa, dibatalkan/dibayar/ditunda/dilewati, dan durasi; kegagalan single-run keluar dengan kode non-nol + traceback (`status gagal`), kegagalan `--ulangi` ditulis ke stderr. Pasang alert bila log tidak bertambah atau berisi `Putaran gagal`/traceback. Locking per pesanan (`select_for_update`) + cek ulang status mencegah pembatalan ganda/melepas reservasi dua kali; pesanan yang sudah dibayar tidak dibatalkan.
- Pencegahan eksekusi ganda: command memegang file lock OS (Windows `msvcrt`, POSIX `flock`) tiap putaran; bila proses lain sedang berjalan, putaran dicatat `status dilewati: proses lain masih berjalan` dan tidak menyentuh data. Lock dilepas otomatis oleh OS saat proses selesai/crash. Task Scheduler juga disetel `IgnoreNew` sebagai lapis kedua.
- Produksi: gunakan `DJANGO_SETTINGS_MODULE=config.settings.prod` pada perintah cron/systemd unit; pasang log ke file/journal dan alert bila job gagal. Bila worker berhenti, reservasi pesanan tanpa transaksi Midtrans tetap tertahan sampai job dijalankan manual; jalankan `python manage.py batalkan_pesanan_kedaluwarsa` dan periksa log. Contoh lengkap ada di `docs/DEPLOYMENT.md` §6.

Celery beat belum dipasang (Celery belum ada di `requirements`). Bila nanti dipasang, panggil `services.kedaluwarsakan_pesanan()` dari task.

## Setelah menggabungkan

Jalankan `npm run gen:api` di `frontend/` dan commit `types/api.d.ts` (tipe respons berubah: item pesanan dan endpoint batalkan).


## Notifikasi pesanan (Tahap 6)

- Peristiwa dari backend terverifikasi memanggil `apps.notifications.services` (idempoten per `(user, key)`):
  - pesanan dibuat -> admin (`new_order`, `/dashboard/pesanan`)
  - pembayaran sukses -> admin + pembeli (`payment_success`)
  - dibatalkan (pembeli, gateway, kedaluwarsa) -> admin + pembeli (`order_cancelled`)
  - diproses -> pembeli (`order_processed`); dikirim -> pembeli + admin (`order_shipped`); selesai -> pembeli (`order_completed`)
  - webhook Biteship status pengiriman berubah -> admin (`shipping_update`, key memuat status)
- Webhook duplikat tidak menambah notifikasi karena key peristiwa sama. Email hanya dikirim bila `EMAIL_HOST` diisi (SMTP), setelah commit; tanpa SMTP hanya notifikasi internal yang tersimpan.
- Frontend: lonceng notifikasi di header (`GET /notifikasi/`, tandai baca) untuk admin, kasir, dan pelanggan. Detail teknis ada di `docs/NOTIFIKASI.md`.
