from django.conf import settings
from django.db import models


class AuditLog(models.Model):
    class Action(models.TextChoices):
        PRICE_CHANGE = "price_change", "Ubah harga"
        STOCK_ADJUST = "stock_adjust", "Penyesuaian stok"
        MIN_STOCK_CHANGE = "min_stock_change", "Ubah stok minimum"
        VOID_RETURN = "void_return", "Void/retur"
        ROLE_CHANGE = "role_change", "Ubah role"
        PASSWORD_RESET = "password_reset", "Reset password"
        ADMIN_LOGIN = "admin_login", "Login admin"
        OTP_RESET = "otp_reset", "Reset 2FA"
        REVIEW_MODERATE = "review_moderate", "Moderasi ulasan"
        SIZE_GUIDE_CHANGE = "size_guide_change", "Ubah panduan ukuran"
        PURCHASE_ORDER_CHANGE = "purchase_order_change", "Ubah pengadaan"
        GOODS_RECEIVED = "goods_received", "Penerimaan barang"
        EXPENSE_CHANGE = "expense_change", "Ubah pengeluaran"
        ATTENDANCE_CHANGE = "attendance_change", "Koreksi absensi"
        POS_TRANSACTION = "pos_transaction", "Transaksi kasir"
        ORDER_PROCESS = "order_process", "Proses pesanan"
        MANUAL_REFUND = "manual_refund", "Refund manual"

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="audit_log"
    )
    action = models.CharField(max_length=32, choices=Action.choices)
    entity = models.CharField(max_length=50, blank=True)
    entity_id = models.CharField(max_length=50, blank=True)
    before = models.JSONField(default=dict, blank=True)
    after = models.JSONField(default=dict, blank=True)
    ip = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return f"{self.action} {self.entity}:{self.entity_id}"
