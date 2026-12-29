# SOP Backup dan Restore — Batik Mankota

Berlaku untuk PostgreSQL 16 dan folder media (`backend/media/`). Jangan memakai data produksi asli untuk latihan restore; gunakan DB sementara dan data sintetis/demo. Jangan menjalankan restore ke database produksi/dev tanpa persetujuan dan backup terbaru.

## 1. Cakupan dan jadwal

| Aset | Metode | Frekuensi | Retensi minimum |
|---|---|---|---|
| PostgreSQL | `pg_dump -Fc` (custom, terkompresi) | Harian + sebelum migrasi/deploy | 7 harian, 4 mingguan, 3 bulanan |
| Media (`MEDIA_ROOT`) | `tar`/`rsync` folder `backend/media/` | Harian (atau sinkron ke object storage) | Sama dengan database |
| Redis | Tidak perlu dump (cache/throttle bisa dingin; lockout/throttle reset) | — | — |
| Konfigurasi/rahasia | Secret manager atau `.env` terenkripsi di luar repo | Setiap perubahan | Versi terakhir |

RPO (kehilangan data maksimal) = 24 jam dengan backup harian; tambahkan WAL archiving/PITR bila butuh RPO lebih kecil. RTO target ditentukan pemilik (umumnya < 4 jam untuk restore penuh VPS kecil).

## 2. Backup rutin

1. Pastikan kredensial backup hanya bisa membaca database (atau gunakan role backup khusus) dan koneksi lewat jaringan privat/SSL. Jangan menaruh password di command line historis; pakai `~/.pgpass` dengan izin `600` atau variabel `PGPASSWORD` dari secret manager.
2. Buat dump (remote PostgreSQL):

   ```bash
   TS=$(date +%Y%m%d-%H%M)
   pg_dump -Fc -h <db-host> -p 5432 -U mankota -d mankota -f "/var/backups/mankota/db-$TS.dump"
   ```

   Untuk server lokal/Docker dev (jangan ke produksi):

   ```bash
   docker exec batik-mankota-db-1 pg_dump -U mankota -Fc -f /tmp/db-$TS.dump mankota
   docker cp batik-mankota-db-1:/tmp/db-$TS.dump "/var/backups/mankota/db-$TS.dump"
   docker exec batik-mankota-db-1 rm -f /tmp/db-$TS.dump
   ```

3. Backup media:

   ```bash
   tar -C /srv/mankota/backend -czf "/var/backups/mankota/media-$TS.tar.gz" media
   ```

4. Verifikasi file:

   ```bash
   sha256sum "/var/backups/mankota/db-$TS.dump" > "/var/backups/mankota/db-$TS.sha256"
   pg_restore --list "/var/backups/mankota/db-$TS.dump" > /dev/null   # archive valid
   tar -tzf "/var/backups/mankota/media-$TS.tar.gz" > /dev/null
   ```

5. Enkripsi (wajib bila disimpan di luar server), mis. `age`/`gpg`/`restic`, lalu salin ke penyimpanan object storage/offsite yang aksesnya terbatas. File backup berisi data pelanggan: izin `600`, folder `700`, jangan masuk repo (`.gitignore` sudah mengabaikan `*.dump`/`*.sql`), jangan unggah ke layanan publik.
6. Rotasi: hapus yang lebih lama dari retensi setelah backup baru terverifikasi.
7. Jalankan otomatis (cron/systemd timer) dan pasang alert bila job gagal atau ukuran file tidak wajar. Catat log ke `/var/log/mankota/backup.log`.

## 3. Uji restore berkala (wajib, di database terpisah)

Jangan menimpa database produksi. Buat database baru:

```bash
createdb -h <db-host> -p 5432 -U mankota mankota_restore_$(date +%Y%m%d)
pg_restore -h <db-host> -p 5432 -U mankota -d mankota_restore_YYYYMMDD --no-owner --no-privileges --exit-on-error db-YYYYMMDD-HHMM.dump
```

Arahkan aplikasi sementara ke database restore (mis. salin `.env` uji dengan `DATABASE_URL` ke DB restore, `DJANGO_SETTINGS_MODULE=config.settings.dev` atau prod uji) lalu periksa:

```bash
python manage.py check
python manage.py shell -c "
from apps.catalog.models import Produk, Varian
from apps.inventory.models import Stock, StockMovement
from apps.orders.models import Pesanan
from apps.accounts.models import User
print('user', User.objects.count(), 'produk', Produk.objects.count(), 'varian', Varian.objects.count(), 'stok', Stock.objects.count(), 'mutasi', StockMovement.objects.count(), 'pesanan', Pesanan.objects.count())
v = Varian.objects.select_related('produk', 'stock').first(); print(v.sku, v.produk.nama, v.stock.qty_on_hand if hasattr(v, 'stock') else '-')
"
python manage.py rekonsiliasi_stok
```

Cek juga jumlah baris tabel kunci dan relasi yatim di SQL (harus 0):

```sql
SELECT 'varian_tanpa_produk', count(*) FROM catalog_varian v LEFT JOIN catalog_produk p ON p.id=v.produk_id WHERE p.id IS NULL
UNION ALL SELECT 'stok_tanpa_varian', count(*) FROM inventory_stock s LEFT JOIN catalog_varian v ON v.id=s.variant_id WHERE v.id IS NULL
UNION ALL SELECT 'mutasi_tanpa_varian', count(*) FROM inventory_stockmovement m LEFT JOIN catalog_varian v ON v.id=m.variant_id WHERE v.id IS NULL
UNION ALL SELECT 'item_tanpa_pesanan', count(*) FROM orders_itempesanan i LEFT JOIN orders_pesanan p ON p.id=i.pesanan_id WHERE p.id IS NULL
UNION ALL SELECT 'item_tanpa_varian', count(*) FROM orders_itempesanan i LEFT JOIN catalog_varian v ON v.id=i.varian_id WHERE v.id IS NULL;
```

Bandingkan juga struktur dan isi data sumber vs hasil restore (harus identik):
- Struktur: definisi kolom (nama, tipe, panjang/presisi, nullability, default), constraint (PK/unique/FK/check), index, trigger, function, sequence (termasuk `last_value`), extension, dan daftar `django_migrations`. `ordinal_position` kolom boleh berbeda bila tabel sumber pernah mengalami `DROP COLUMN` (celah nomor urut tidak dibuat ulang oleh `pg_restore`); bandingkan definisinya tanpa ordinal.
- Isi data: jumlah baris dan digest per tabel, mis. `SELECT count(*), md5(coalesce(string_agg(x::text, E'\n' ORDER BY x::text),'')) FROM public."<tabel>" x;` untuk semua tabel `public`.
- Exit code `pg_restore` harus 0 dan log error kosong (`--exit-on-error`). Bila restore gagal, jangan pakai database hasil restore: buat ulang **hanya** database uji terpisah itu lalu restore ulang; database sumber tidak pernah disentuh.
- Database lokal ini hanya memakai extension bawaan `plpgsql`. Bila kelak memakai extension eksternal (mis. `pg_trgm`/`uuid-ossp`), extension harus tersedia/dibuat di database target sebelum restore dan dicatat di SOP.

Verifikasi login akun uji (jangan pakai kredensial pelanggan asli di laporan), lalu hapus database restore sementara setelah selesai. Catat tanggal, ukuran, hash, jumlah data, dan hasil cek relasi; jangan mencantumkan data pribadi.

**Hasil uji Tahap 7.8 (26 Des 2026, DB sementara, data sintetis/demo):** `pg_dump -Fc` 180.499 byte, 400 entri TOC, SHA256 kontainer↔host cocok; `pg_restore --exit-on-error` ke DB terpisah sukses; jumlah 9 tabel kunci identik; 6 cek relasi yatim = 0; Django ORM membaca relasi dan login akun hasil restore berhasil (hash Argon2); DB sementara dihapus. Database utama tidak disentuh.

**Hasil uji Tahap 6.F (28 Des 2026, DB dev `mankota` di `batik-mankota-db-1`:5433, PostgreSQL 16.15):** `mankota_predeployment_20261228_200149.dump` (195.547 byte, format custom, 423 entri TOC, exit 0), SHA-256 `944d8c84b95c1c7944ed869341bf7a97187f1aefee23dfb08fcf2a7b847669da` cocok antara file checksum, `sha256sum`, dan `Get-FileHash`. Restore ke DB terisolasi `mankota_restore_test_20261228_200211` dengan `pg_restore --no-owner --no-privileges --exit-on-error` exit 0 tanpa error. Struktur identik (46 tabel, 182 index, 190 constraint, 44 sequence termasuk `last_value`, 1 trigger, function, extension `plpgsql`, 63 migrasi) dan data 46 tabel identik (jumlah baris + digest isi); cek relasi yatim = 0; `manage.py check`, `migrate --check`, `rekonsiliasi_stok` (436 varian), dan ORM Django lulus. Manifest DB sumber sebelum dan sesudah pengujian identik. DB uji dipertahankan sebagai bukti sampai laporan selesai.

## 4. Pemulihan saat database gagal

1. Hentikan aplikasi yang menulis (`gunicorn`, job kedaluwarsa) agar tidak ada tulisan baru.
2. Verifikasi checksum backup (`sha256sum -c db-*.sha256`, atau bandingkan dengan hash yang tercatat) dan `pg_restore --list` sebelum dipakai. Siapkan PostgreSQL baru/kosong (versi 16), lalu restore backup terbaru yang sudah diverifikasi ke database baru dengan langkah §3.
3. Periksa hasil restore (jumlah data, relasi, `rekonsiliasi_stok`), lalu arahkan `DATABASE_URL` aplikasi ke database baru dan jalankan `python manage.py migrate --noinput` hanya bila ada migrasi yang belum ada di backup.
4. Restore media dari arsip/penyimpanan ke `MEDIA_ROOT` (volume persisten) dan pastikan reverse proxy `/media/` menunjuk ke folder itu.
5. Nyalakan kembali aplikasi, uji login admin + 2FA, katalog, pesanan, kasir, dan job kedaluwarsa. Umumkan ke pengguna bila ada transaksi yang hilang setelah titik backup (mis. pesanan/bayaran setelah waktu backup) — cek log Midtrans/Biteship untuk rekonsiliasi.
6. Simpan database lama (jangan langsung dihapus) sampai pemulihan terverifikasi. Catat insiden dan pelajaran.

## 5. Migrasi, rollback, dan keamanan data

- Backup database **wajib** dibuat dan diverifikasi sebelum setiap migrasi/deploy (lihat §2 langkah 4–5); jangan hanya mengandalkan file dump yang terbentuk — checksum harus cocok, `pg_restore --list` valid, dan salinan offsite terenkripsi tersimpan di lokasi berbeda dari database/server.
- Migrasi destruktif (menghapus/mengganti kolom/tabel atau mengubah data massal) memerlukan backup terverifikasi, rencana rollback, jendela pemeliharaan, dan **persetujuan pemilik**. Audit operasi migrasi (`AddField`/`AlterField`/`RunPython`) sebelum diterapkan.
- Rollback migrasi Django (`migrate <app> <migration_sebelumnya>`) dapat **menghapus kolom dan data** yang tersimpan di kolom tersebut (mis. rollback `orders 0008` menghapus `refund_selesai_pada`/`refund_diproses_oleh`/`refund_catatan`; rollback `orders 0007` menghapus `perlu_refund`; rollback `notifications 0002` hanya mengembalikan pilihan status). Catat kondisi sebelum rollback, backup dulu, jalankan `showmigrations` sebelum/sesudah, dan jangan pakai `--fake` tanpa backup.
- Rollback aplikasi = deploy ulang artefak versi sebelumnya; tidak otomatis me-reverse migrasi. Bila terjadi kerusakan data, pulihkan dari backup ke database baru (§3–§4), bukan menimpa database produksi.
- Backup dianggap berhasil hanya setelah lolos verifikasi checksum + `pg_restore --list` **dan** uji restore berkala ke database sementara berhasil (jumlah data, relasi yatim 0, `rekonsiliasi_stok`, login akun uji). Lakukan uji restore terjadwal minimal bulanan.
- Retensi: 7 harian, 4 mingguan, 3 bulanan (sesuaikan kebijakan); hapus salinan lama hanya setelah backup baru terverifikasi; simpan minimal satu salinan offsite terenkripsi dengan akses terbatas.

## 6. Windows / development

Di Windows, gunakan Task Scheduler untuk menjalankan `pg_dump.exe` harian dengan folder backup di luar repo; atau jalankan lewat Docker seperti contoh §2. Job kedaluwarsa juga dijadwalkan Task Scheduler tiap 5 menit. Selalu uji restore di database terpisah (`mankota_uji_restore`), bukan `mankota`.

Contoh PowerShell untuk lingkungan dev proyek ini (Docker Desktop; container DB `batik-mankota-db-1`, host `127.0.0.1:5433`, **database sumber `mankota`**). Jalankan dari root repo; folder backup `C:\mankota-backups` berada di luar repo. Di PowerShell jangan memakai `>`/`<` untuk data biner dump (redirect PowerShell dapat merusak byte); dump dibuat di `/tmp` container lalu disalin dengan `docker cp`.

```powershell
# 0. Pastikan identitas database SUMBER dan tidak ada migrasi tertunda
docker exec batik-mankota-db-1 psql -U mankota -d mankota -c "select current_database(), version();"
python backend\manage.py migrate --plan   # harus: No planned migration operations

# 1. Backup database SUMBER (mankota) ke folder di luar repo, tanpa menimpa file lama
$ts = Get-Date -Format "yyyyMMdd_HHmmss"
$name = "mankota_predeployment_$ts.dump"
New-Item -ItemType Directory -Force C:\mankota-backups | Out-Null
$dest = Join-Path "C:\mankota-backups" $name
if (Test-Path $dest) { throw "File backup sudah ada: $dest" }
docker exec batik-mankota-db-1 pg_dump -U mankota -Fc -d mankota -f "/tmp/$name"
if ($LASTEXITCODE -ne 0) { throw "pg_dump gagal (exit $LASTEXITCODE)" }
docker cp "batik-mankota-db-1:/tmp/$name" $dest
if ($LASTEXITCODE -ne 0) { throw "docker cp gagal" }
docker exec batik-mankota-db-1 rm -f "/tmp/$name"

# 2. Checksum SHA-256 + verifikasi baca arsip
$hash = (Get-FileHash -Algorithm SHA256 -LiteralPath $dest).Hash.ToLower()
"$hash  $name" | Set-Content -Encoding ascii "$dest.sha256"
$stored = ((Get-Content "$dest.sha256") -split '\s+')[0]
$recomputed = (Get-FileHash -Algorithm SHA256 -LiteralPath $dest).Hash.ToLower()
if ($stored -ne $recomputed) { throw "Checksum tidak cocok" }
docker cp $dest "batik-mankota-db-1:/tmp/$name"
docker exec batik-mankota-db-1 pg_restore --list "/tmp/$name" | Select-Object -First 12
docker exec batik-mankota-db-1 rm -f "/tmp/$name"

# 3. Buat database TUJUAN restore yang terisolasi (nama unik; BUKAN mankota)
$restoreDb = "mankota_restore_test_$ts"
if ($restoreDb -eq "mankota") { throw "Target restore tidak boleh database aktif" }
$exists = docker exec batik-mankota-db-1 psql -U mankota -d postgres -tAc "select count(*) from pg_database where datname='$restoreDb'"
if ($exists.Trim() -ne "0") { throw "Database $restoreDb sudah ada" }
docker exec batik-mankota-db-1 createdb -U mankota $restoreDb
if ($LASTEXITCODE -ne 0) { throw "createdb gagal" }

# 4. Restore ke database TUJUAN saja; sumber tidak disentuh
docker cp $dest "batik-mankota-db-1:/tmp/$name"
docker exec batik-mankota-db-1 pg_restore -U mankota -d $restoreDb --no-owner --no-privileges --exit-on-error "/tmp/$name"
$rc = $LASTEXITCODE
docker exec batik-mankota-db-1 rm -f "/tmp/$name"
if ($rc -ne 0) { throw "Restore gagal (exit $rc); jangan pakai database $restoreDb" }

# 5. Verifikasi aplikasi memakai database TUJUAN (DATABASE_URL sementara di memori;
#    password dibaca dari backend\.env, tidak ditulis ke command line/laporan)
$sourceUrl = ((Get-Content backend\.env | Where-Object { $_ -match '^DATABASE_URL=' } | Select-Object -First 1) -split '=', 2)[1]
$env:DATABASE_URL = $sourceUrl -replace '/mankota$', "/$restoreDb"
python backend\manage.py shell -c "from django.db import connection; c=connection.cursor(); c.execute('select current_database()'); print(c.fetchone()[0])"
python backend\manage.py check
python backend\manage.py migrate --check
python backend\manage.py rekonsiliasi_stok
Remove-Item Env:DATABASE_URL   # kembalikan shell ke database dev (jangan simpan ke .env)

# 6. Setelah verifikasi & bukti tersimpan, hapus HANYA database uji (opsional):
#    if ($restoreDb -like "mankota_restore_test_*") { docker exec batik-mankota-db-1 dropdb -U mankota $restoreDb }
```

Isi database uji tetap diperiksa dengan SQL relasi yatim dan pembandingan baris/digest di §3 sebelum dihapus. Folder backup berisi data pelanggan: batasi izin folder (ACL Windows) ke akun yang berwenang dan enkripsi bila disalin keluar mesin/offsite; jangan pernah menaruh password di argumen perintah atau mencatatnya di laporan.
