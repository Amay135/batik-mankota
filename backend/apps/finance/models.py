import secrets

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone


def _nomor_sementara() -> str:
    """Nomor acak sebelum pk tersedia; service menggantinya dengan nomor rapi."""
    return secrets.token_hex(12)


class Expense(models.Model):
    """Pengeluaran operasional toko; terpisah dari pembelian lewat pengadaan."""

    class Kategori(models.TextChoices):
        PERLENGKAPAN = "perlengkapan", "Pembelian perlengkapan"
        OPERASIONAL = "operasional", "Operasional toko"
        TRANSPORTASI = "transportasi", "Transportasi"
        PENGEMASAN = "pengemasan", "Pengemasan"
        LISTRIK_AIR = "listrik_air", "Listrik dan air"
        INTERNET = "internet", "Internet"
        PEMELIHARAAN = "pemeliharaan", "Pemeliharaan"
        LAINNYA = "lainnya", "Lainnya"

    class Metode(models.TextChoices):
        TUNAI = "tunai", "Tunai"
        TRANSFER = "transfer", "Transfer bank"
        QRIS = "qris", "QRIS"
        LAINNYA = "lainnya", "Lainnya"

    class Status(models.TextChoices):
        DRAFT = "draft", "Draf"
        CONFIRMED = "dikonfirmasi", "Dikonfirmasi"

    nomor = models.CharField(max_length=24, unique=True, default=_nomor_sementara)
    tanggal = models.DateField("tanggal", default=timezone.localdate)
    kategori = models.CharField("kategori", max_length=20, choices=Kategori.choices)
    deskripsi = models.CharField("deskripsi", max_length=255)
    nominal = models.PositiveBigIntegerField("nominal")
    metode = models.CharField(
        "metode pembayaran", max_length=10, choices=Metode.choices
    )
    catatan = models.TextField("catatan", blank=True)
    status = models.CharField(
        max_length=12, choices=Status.choices, default=Status.DRAFT
    )
    dibuat_oleh = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+"
    )
    dikonfirmasi_oleh = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="+",
    )
    dikonfirmasi_pada = models.DateTimeField(null=True, blank=True)
    dibuat = models.DateTimeField("dibuat", auto_now_add=True)
    diperbarui = models.DateTimeField("diperbarui", auto_now=True)

    class Meta:
        ordering = ["-tanggal", "-id"]
        verbose_name = "pengeluaran"
        verbose_name_plural = "pengeluaran"
        constraints = [
            models.CheckConstraint(
                condition=Q(nominal__gt=0), name="pengeluaran_nominal_gt_0"
            ),
        ]

    def __str__(self):
        return self.nomor
