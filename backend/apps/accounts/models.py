from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models


class UserManager(BaseUserManager):
    use_in_migrations = True

    def _buat(self, email, password, **extra):
        if not email:
            raise ValueError("Email wajib diisi")
        user = self.model(email=self.normalize_email(email).lower(), **extra)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra):
        extra.setdefault("is_staff", False)
        extra.setdefault("is_superuser", False)
        extra.setdefault("role", "user")
        return self._buat(email, password, **extra)

    def create_superuser(self, email, password=None, **extra):
        extra.setdefault("is_staff", True)
        extra.setdefault("is_superuser", True)
        extra.setdefault("role", "admin")
        return self._buat(email, password, **extra)


class User(AbstractUser):
    class Role(models.TextChoices):
        ADMIN = "admin", "Admin"
        KASIR = "kasir", "Kasir"
        USER = "user", "Pelanggan"

    username = None
    email = models.EmailField("email", unique=True)
    nama_lengkap = models.CharField(max_length=120, blank=True)
    whatsapp = models.CharField(max_length=20, blank=True)
    role = models.CharField(max_length=10, choices=Role.choices, default=Role.USER)
    otp_secret = models.CharField(max_length=32, blank=True, default="")
    otp_enabled = models.BooleanField(default=False)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []
    objects = UserManager()

    def __str__(self):
        return self.email


class AlamatTersimpan(models.Model):
    """Alamat pengiriman milik pelanggan; dipilih saat checkout."""

    MAKS_PER_USER = 10

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="alamat")
    label = models.CharField(max_length=40, help_text="Mis. Rumah, Kantor")
    nama_penerima = models.CharField(max_length=120)
    whatsapp = models.CharField(max_length=20)
    alamat = models.CharField(max_length=255)
    provinsi = models.CharField(max_length=60)
    kota = models.CharField(max_length=80)
    kecamatan = models.CharField(max_length=80)
    kode_pos = models.CharField(max_length=10)
    utama = models.BooleanField(default=False)
    dibuat = models.DateTimeField(auto_now_add=True)
    diperbarui = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-utama", "-dibuat", "-id"]
        verbose_name_plural = "alamat tersimpan"
        constraints = [
            # Maksimal satu alamat utama per pelanggan, dijaga di level database.
            models.UniqueConstraint(
                fields=["user"],
                condition=models.Q(utama=True),
                name="alamat_utama_unik",
            ),
        ]

    def __str__(self):
        return f"{self.label} ({self.user_id})"
