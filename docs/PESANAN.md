# Pesanan pembeli: ulasan, pembatalan, tracking, job kedaluwarsa

Catatan bagian Orang B. Gabungkan ke `docs/MARKETPLACE.md` bila perlu.

## Endpoint baru / berubah

| Endpoint | Keterangan |
|---|---|
| `POST /api/v1/pesanan/{nomor}/batalkan/` | Pembeli membatalkan pesanannya sendiri. Hanya status `menunggu_pembayaran`. Sukses = 200 + pesanan; tidak boleh dibatalkan = 409 `PESANAN_TIDAK_BISA_DIBATALKAN`; Midtrans tak terjangkau = 502 (pesanan tidak berubah). |
| `GET /api/v1/pesanan/` dan `/pesanan/{nomor}/` | Tiap item kini membawa `produk_slug` (untuk menulis ulasan) dan `sudah_diulas`. |

Ulasan memakai endpoint yang sudah ada: `POST /api/v1/katalog/produk/{slug}/ulasan/` (hanya pembeli dengan pesanan `selesai`, satu ulasan per produk).

## Aturan pembatalan

1. Status resmi Midtrans dicek dulu. Sudah settlement/capture = ditolak (pembayaran diterapkan ke pesanan).
2. Transaksi masih pending = ditutup lewat `POST /v2/{order_id}/cancel`, lalu status dibaca ulang dan diterapkan.
3. Belum ada transaksi = dibatalkan lokal. Stok kembali lewat `inventory.add_stock` (`RETURN_IN`), sekali saja (baris pesanan dikunci dan dicek ulang; aman bersamaan dengan webhook dan job kedaluwarsa).
4. Batas yang diketahui: Snap yang terbuka di tab lain tanpa memilih metode bayar belum punya transaksi di Midtrans. Bila dibayar setelah pembatalan, hanya tercatat peringatan (perlu refund manual), sama seperti kasus pembayaran terlambat sebelumnya.

## Job kedaluwarsa

Perintah: `python manage.py batalkan_pesanan_kedaluwarsa`. Jadwalkan salah satu:

- Cron (Linux): `*/5 * * * * cd /path/backend && /path/venv/bin/python manage.py batalkan_pesanan_kedaluwarsa`
- Task Scheduler (Windows): ulangi tiap 5 menit, program `python`, argumen `manage.py batalkan_pesanan_kedaluwarsa`, mulai di folder `backend`.
- Proses terus-menerus (dev, systemd, container): `python manage.py batalkan_pesanan_kedaluwarsa --ulangi --interval 300`. Putaran yang gagal dicatat ke stderr dan dicoba lagi; Ctrl+C untuk berhenti.

Celery beat belum dipasang (Celery belum ada di `requirements`). Bila nanti dipasang, panggil `services.kedaluwarsakan_pesanan()` dari task.

## Setelah menggabungkan

Jalankan `npm run gen:api` di `frontend/` dan commit `types/api.d.ts` (tipe respons berubah: item pesanan dan endpoint batalkan).
