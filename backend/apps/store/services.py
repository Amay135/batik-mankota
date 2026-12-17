from django.conf import settings as django_settings
from django.db import transaction

from apps.catalog.services import proses_gambar
from apps.orders.models import Pesanan

from .models import StoreSettings

SISI_MAKS_LOGO = 800


def pengaturan_toko() -> StoreSettings:
    """Baris tunggal; dibuat otomatis agar GET selalu mengembalikan default."""
    return StoreSettings.objects.get_or_create(pk=1)[0]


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
    # Metode yang diterima checkout; kredensial gateway tetap di environment server.
    return [{"kode": kode, "label": label} for kode, label in Pesanan.Metode.choices]
