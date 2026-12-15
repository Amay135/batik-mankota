import secrets

from django.conf import settings
from django.core.validators import RegexValidator
from django.db import models
from django.db.models import F, Q
from django.utils import timezone

TELEPON_RE = r"^\+?[0-9 ()\-]{6,20}$"


def _nomor_sementara() -> str:
    """Nomor acak sebelum pk tersedia; service menggantinya dengan nomor rapi."""
    return secrets.token_hex(12)


class Supplier(models.Model):
    nama = models.CharField("nama", max_length=120)
    kontak = models.CharField("nama kontak", max_length=120, blank=True)
    telepon = models.CharField(
        "nomor telepon",
        max_length=20,
        blank=True,
        validators=[RegexValidator(TELEPON_RE, "Nomor telepon tidak valid.")],
    )
    email = models.EmailField("email", blank=True)
    alamat = models.TextField("alamat", blank=True)
    catatan = models.TextField("catatan", blank=True)
    aktif = models.BooleanField("aktif", default=True)
    dibuat = models.DateTimeField("dibuat", auto_now_add=True)
    diperbarui = models.DateTimeField("diperbarui", auto_now=True)

    class Meta:
        ordering = ["nama", "id"]
        verbose_name = "pemasok"
        verbose_name_plural = "pemasok"

    def __str__(self):
        return self.nama


class PurchaseOrder(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draf"
        SUBMITTED = "diajukan", "Diajukan"
        PARTIAL = "diterima_sebagian", "Diterima sebagian"
        CLOSED = "ditutup", "Ditutup (sisa dibatalkan)"
        COMPLETED = "selesai", "Selesai"
        CANCELLED = "dibatalkan", "Dibatalkan"

    nomor = models.CharField(max_length=24, unique=True, default=_nomor_sementara)
    supplier = models.ForeignKey(
        Supplier, on_delete=models.PROTECT, related_name="purchase_orders"
    )
    tanggal = models.DateField("tanggal", default=timezone.localdate)
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.DRAFT
    )
    catatan = models.TextField("catatan", blank=True)
    # Dihitung backend dari item; disimpan agar laporan tidak menjumlah ulang.
    total = models.PositiveBigIntegerField("total", default=0)
    dibuat_oleh = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+"
    )
    dibuat = models.DateTimeField("dibuat", auto_now_add=True)
    diperbarui = models.DateTimeField("diperbarui", auto_now=True)

    class Meta:
        ordering = ["-tanggal", "-id"]
        verbose_name = "pesanan pengadaan"
        verbose_name_plural = "pesanan pengadaan"

    def __str__(self):
        return self.nomor


class PurchaseOrderItem(models.Model):
    pesanan = models.ForeignKey(
        PurchaseOrder, on_delete=models.CASCADE, related_name="items"
    )
    varian = models.ForeignKey(
        "catalog.Varian", on_delete=models.PROTECT, related_name="+"
    )
    qty = models.PositiveIntegerField("jumlah dipesan")
    qty_diterima = models.PositiveIntegerField("jumlah diterima", default=0)
    # Snapshot harga beli saat pengadaan dibuat; perubahan harga varian tidak
    # boleh mengubah histori ini.
    unit_cost = models.PositiveBigIntegerField("harga beli per unit")

    class Meta:
        ordering = ["varian_id", "id"]
        verbose_name = "item pengadaan"
        verbose_name_plural = "item pengadaan"
        constraints = [
            models.UniqueConstraint(
                fields=["pesanan", "varian"], name="pengadaan_item_unik"
            ),
            models.CheckConstraint(
                condition=Q(qty__gt=0), name="pengadaan_item_qty_gt_0"
            ),
            models.CheckConstraint(
                condition=Q(qty_diterima__gte=0),
                name="pengadaan_item_diterima_gte_0",
            ),
            models.CheckConstraint(
                condition=Q(qty_diterima__lte=F("qty")),
                name="pengadaan_item_diterima_lte_qty",
            ),
        ]

    def __str__(self):
        return f"{self.pesanan_id} {self.varian_id}"

    @property
    def subtotal(self) -> int:
        return self.qty * self.unit_cost

    @property
    def sisa(self) -> int:
        return self.qty - self.qty_diterima


class GoodsReceipt(models.Model):
    nomor = models.CharField(max_length=24, unique=True, default=_nomor_sementara)
    pesanan = models.ForeignKey(
        PurchaseOrder, on_delete=models.PROTECT, related_name="penerimaan"
    )
    tanggal = models.DateField("tanggal", default=timezone.localdate)
    catatan = models.TextField("catatan", blank=True)
    dibuat_oleh = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+"
    )
    dibuat = models.DateTimeField("dibuat", auto_now_add=True)

    class Meta:
        ordering = ["-tanggal", "-id"]
        verbose_name = "penerimaan barang"
        verbose_name_plural = "penerimaan barang"

    def __str__(self):
        return self.nomor


class GoodsReceiptItem(models.Model):
    penerimaan = models.ForeignKey(
        GoodsReceipt, on_delete=models.CASCADE, related_name="items"
    )
    item = models.ForeignKey(
        PurchaseOrderItem, on_delete=models.PROTECT, related_name="penerimaan_item"
    )
    qty = models.PositiveIntegerField("jumlah diterima")

    class Meta:
        ordering = ["item__varian_id", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["penerimaan", "item"], name="penerimaan_item_unik"
            ),
            models.CheckConstraint(
                condition=Q(qty__gt=0), name="penerimaan_item_qty_gt_0"
            ),
        ]

    def __str__(self):
        return f"{self.penerimaan_id} {self.item_id} x{self.qty}"
