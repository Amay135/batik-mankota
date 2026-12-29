from django.conf import settings
from django.db import models


class Notification(models.Model):
    """Notifikasi internal per pengguna. Satu peristiwa = satu baris per penerima (idempoten)."""

    class Kind(models.TextChoices):
        NEW_ORDER = "new_order", "Pesanan online baru"
        PAYMENT_SUCCESS = "payment_success", "Pembayaran berhasil"
        ORDER_CANCELLED = "order_cancelled", "Pesanan dibatalkan"
        ORDER_PROCESSED = "order_processed", "Pesanan diproses"
        ORDER_SHIPPED = "order_shipped", "Pesanan dikirim"
        ORDER_COMPLETED = "order_completed", "Pesanan selesai"
        SHIPPING_UPDATE = "shipping_update", "Pembaruan pengiriman"
        POS_TRANSACTION = "pos_transaction", "Transaksi POS"
        MANUAL_REFUND = "manual_refund", "Refund manual"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    kind = models.CharField(max_length=24, choices=Kind.choices)
    title = models.CharField(max_length=140)
    message = models.TextField(blank=True)
    # Path relatif frontend, mis. /dashboard/pesanan; bukan URL eksternal.
    link = models.CharField(max_length=200, blank=True)
    # Kunci peristiwa untuk idempotensi (mis. "order-paid-MK-...").
    key = models.CharField(max_length=120)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        verbose_name_plural = "notifikasi"
        constraints = [
            models.UniqueConstraint(fields=["user", "key"], name="notif_user_key_unik")
        ]
        indexes = [models.Index(fields=["user", "is_read"])]

    def __str__(self):
        return f"{self.user_id}:{self.kind}:{self.key}"
