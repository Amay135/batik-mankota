import logging

from django.db import transaction
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

from apps.inventory.models import Stock

from . import services
from .models import (
    AtributProduk,
    FotoProduk,
    Kategori,
    Motif,
    PanduanUkuran,
    Produk,
    Ulasan,
    Varian,
)

_MODEL_KATALOG = (
    Produk,
    Varian,
    FotoProduk,
    Kategori,
    Motif,
    AtributProduk,
    Stock,
    Ulasan,
    PanduanUkuran,
)


def _segarkan(sender, **kwargs):
    services.segarkan_katalog()


for _model in _MODEL_KATALOG:
    for _nama, _signal in (("save", post_save), ("delete", post_delete)):
        _signal.connect(
            _segarkan,
            sender=_model,
            dispatch_uid=f"katalog-cache-{_model._meta.label}-{_nama}",
        )


logger = logging.getLogger(__name__)


@receiver(post_delete, sender=FotoProduk, dispatch_uid="katalog-hapus-berkas-foto")
def _hapus_berkas_foto(sender, instance, **kwargs):
    """FileField tidak menghapus file saat baris dihapus; cegah file yatim.

    Ditunda sampai commit: kalau transaksi rollback, baris DB kembali dan file
    harus tetap ada.
    """
    if not instance.gambar:
        return
    nama, storage = instance.gambar.name, instance.gambar.storage

    def _hapus():
        try:
            storage.delete(nama)
        except Exception:
            # File yatim lebih baik daripada request gagal setelah DB commit.
            logger.exception("Gagal menghapus file foto %s", nama)

    transaction.on_commit(_hapus)
