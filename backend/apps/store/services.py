from django.conf import settings as django_settings
from django.core.cache import cache
from django.db import transaction

from apps.catalog.services import proses_gambar
from apps.orders.models import Pesanan

from .models import StoreSettings

SISI_MAKS_LOGO = 800
KUNCI_PUBLIK = "pengaturan_publik:v1"
BATAS_CACHE_PUBLIK = 60  # detik; invalidasi eksplisit saat admin menyimpan
BIDANG_PUBLIK = (
    "nama_toko",
    "deskripsi",
    "alamat",
    "kota",
    "provinsi",
    "kode_pos",
    "telepon",
    "email",
    "jam_buka",
    "jam_tutup",
    "hari_operasional",
    "pengumuman",
)


def pengaturan_toko() -> StoreSettings:
    """Baris tunggal; dibuat otomatis agar GET selalu mengembalikan default."""
    return StoreSettings.objects.get_or_create(pk=1)[0]


def data_publik() -> dict:
    """Data profil toko untuk storefront; di-cache singkat dan diinvalidasi saat admin mengubah."""
    data = cache.get(KUNCI_PUBLIK)
    if data is None:
        toko = pengaturan_toko()
        data = {bidang: getattr(toko, bidang) for bidang in BIDANG_PUBLIK}
        data["logo_path"] = toko.logo.url if toko.logo else None
        cache.set(KUNCI_PUBLIK, data, BATAS_CACHE_PUBLIK)
    return dict(data)


def segarkan_publik() -> None:
    cache.delete(KUNCI_PUBLIK)


def _hapus_berkas(berkas):
    # Dipanggil setelah DB commit: kegagalan hapus file tidak boleh menggagalkan respons.
    try:
        berkas.delete(save=False)
    except Exception:
        pass


def simpan_logo(instance, berkas):
    gambar = proses_gambar(
        berkas, sisi_maks=SISI_MAKS_LOGO, folder="toko", kunci="logo"
    )
    lama = instance.logo
    instance.logo = gambar
    try:
        instance.save(update_fields=["logo", "diperbarui"])
    except Exception:
        _hapus_berkas(instance.logo)  # jangan tinggalkan file baru yatim
        raise
    # Berkas lama baru dihapus setelah transaksi commit agar logo tidak hilang bila rollback.
    if lama:
        transaction.on_commit(lambda: _hapus_berkas(lama))


def hapus_logo(instance):
    if not instance.logo:
        return
    # DB lebih dulu: bila save gagal, file lama tetap ada.
    lama = instance.logo
    instance.logo = None
    instance.save(update_fields=["logo", "diperbarui"])
    transaction.on_commit(lambda: _hapus_berkas(lama))


def info_pengiriman() -> dict:
    # Nilai nyata yang dipakai checkout; tidak diduplikasi di tabel pengaturan.
    return {
        "penyedia": "Biteship",
        "kurir": [
            k.strip().upper()
            for k in django_settings.BITESHIP_COURIERS.split(",")
            if k.strip()
        ],
        "gratis_ongkir_min": django_settings.GRATIS_ONGKIR_MIN,
    }


def info_pembayaran() -> list[dict]:
    # Metode yang diterima checkout online; tunai hanya untuk POS.
    return [
        {"kode": kode, "label": label}
        for kode, label in Pesanan.Metode.choices
        if kode != Pesanan.Metode.TUNAI
    ]
