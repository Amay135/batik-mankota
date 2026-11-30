from django.db import models

HARI_OPERASIONAL = [
    ("senin", "Senin"),
    ("selasa", "Selasa"),
    ("rabu", "Rabu"),
    ("kamis", "Kamis"),
    ("jumat", "Jumat"),
    ("sabtu", "Sabtu"),
    ("minggu", "Minggu"),
]


class StoreSettings(models.Model):
    """Singleton konfigurasi toko; selalu pk=1."""

    nama_toko = models.CharField(max_length=120, default="Batik Mankota")
    logo = models.ImageField(upload_to="toko/", blank=True, null=True)
    deskripsi = models.TextField(blank=True)
    alamat = models.CharField(max_length=255, blank=True)
    kota = models.CharField(max_length=80, blank=True)
    provinsi = models.CharField(max_length=60, blank=True)
    kode_pos = models.CharField(max_length=10, blank=True)
    telepon = models.CharField(max_length=20, blank=True)
    email = models.EmailField(blank=True)
    jam_buka = models.TimeField(null=True, blank=True)
    jam_tutup = models.TimeField(null=True, blank=True)
    hari_operasional = models.JSONField(default=list, blank=True)
    pengumuman = models.CharField(max_length=255, blank=True)
    diperbarui = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = "pengaturan toko"

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    def __str__(self):
        return self.nama_toko
