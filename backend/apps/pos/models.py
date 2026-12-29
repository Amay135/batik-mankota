from django.conf import settings
from django.db import models
from django.utils import timezone


class Employee(models.Model):
    """Karyawan toko. Tidak harus punya akun login."""

    name = models.CharField("nama", max_length=120)
    phone = models.CharField("nomor HP", max_length=20, blank=True)
    # Satu akun staf hanya untuk satu karyawan; karyawan tanpa akun tetap boleh.
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="employee",
    )
    position = models.CharField("jabatan", max_length=60, blank=True)
    address = models.CharField("alamat", max_length=255, blank=True)
    start_date = models.DateField("tanggal mulai bekerja", null=True, blank=True)
    is_active = models.BooleanField("aktif", default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name", "id"]
        verbose_name = "karyawan"
        verbose_name_plural = "karyawan"

    def __str__(self):
        return self.name


class Attendance(models.Model):
    class Status(models.TextChoices):
        HADIR = "hadir", "Hadir"
        TERLAMBAT = "terlambat", "Terlambat"
        IZIN = "izin", "Izin"
        SAKIT = "sakit", "Sakit"

    employee = models.ForeignKey(
        Employee, on_delete=models.PROTECT, related_name="attendances"
    )
    date = models.DateField("tanggal")
    # Null untuk Izin/Sakit yang dicatat admin tanpa jam masuk.
    check_in = models.DateTimeField("jam masuk", null=True, blank=True)
    check_out = models.DateTimeField("jam pulang", null=True, blank=True)
    status = models.CharField(
        "status", max_length=10, choices=Status.choices, default=Status.HADIR
    )
    note = models.CharField("keterangan", max_length=255, blank=True)
    # Akun yang dipakai di tablet saat absen dicatat, untuk penelusuran.
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+"
    )

    class Meta:
        ordering = ["date", "check_in"]
        verbose_name = "absensi"
        verbose_name_plural = "absensi"
        constraints = [
            models.UniqueConstraint(
                fields=["employee", "date"], name="pos_attendance_once_per_day"
            )
        ]


class CashShift(models.Model):
    """Shift kasir. Hanya satu yang boleh terbuka (toko tunggal)."""

    employee = models.ForeignKey(
        Employee, on_delete=models.PROTECT, related_name="shifts"
    )
    # Salinan nama saat shift dibuka agar riwayat tidak berubah bila nama diedit.
    holder_name = models.CharField("pemegang shift", max_length=120)
    opening_cash = models.PositiveBigIntegerField("saldo awal")
    counted_cash = models.PositiveBigIntegerField("uang aktual", null=True, blank=True)
    is_open = models.BooleanField("masih terbuka", default=True)
    opened_at = models.DateTimeField("dibuka", default=timezone.now)
    closed_at = models.DateTimeField("ditutup", null=True, blank=True)
    opened_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+"
    )
    closed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="+",
        null=True,
        blank=True,
    )

    class Meta:
        ordering = ["-opened_at", "-id"]
        verbose_name = "shift kasir"
        verbose_name_plural = "shift kasir"
        constraints = [
            models.UniqueConstraint(
                fields=["is_open"],
                condition=models.Q(is_open=True),
                name="pos_cashshift_single_open",
            )
        ]


class CashExpense(models.Model):
    """Uang yang diambil dari laci kas. Tidak diubah atau dihapus."""

    shift = models.ForeignKey(
        CashShift, on_delete=models.PROTECT, related_name="expenses"
    )
    amount = models.PositiveBigIntegerField("jumlah")
    description = models.CharField("keterangan", max_length=100)
    created_at = models.DateTimeField("waktu", auto_now_add=True)
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+"
    )

    class Meta:
        ordering = ["created_at", "id"]
        verbose_name = "pengeluaran kas"
        verbose_name_plural = "pengeluaran kas"
