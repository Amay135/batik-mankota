import secrets

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator, RegexValidator
from django.db import models
from django.db.models.functions import Lower

BARCODE_PANJANG = 10
BARCODE_RE = rf"^\d{{{BARCODE_PANJANG}}}$"


def generate_qr_token():
    """Token acak aman URL; hanya dipakai saat varian dibuat (permanen)."""
    return secrets.token_urlsafe(12)


def generate_barcode() -> str:
    """Barcode 10 digit, dibuat sekali saat varian dibuat dan tidak pernah diubah.

    Cek keunikan di sini mengurangi tabrakan; yang menjamin tetap unique constraint DB.
    """
    while True:
        nilai = f"{secrets.randbelow(10**BARCODE_PANJANG):0{BARCODE_PANJANG}d}"
        if not Varian.objects.filter(barcode=nilai).exists():
            return nilai


class Kategori(models.Model):
    nama = models.CharField(max_length=60)
    slug = models.SlugField(unique=True)
    label_pendek = models.CharField(
        max_length=30, help_text="Dipakai di kartu produk, mis. Pria"
    )
    urutan = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["urutan", "id"]
        verbose_name_plural = "kategori"

    def __str__(self):
        return self.nama


class Motif(models.Model):
    nama = models.CharField(max_length=60)
    slug = models.SlugField(unique=True)
    deskripsi = models.TextField(blank=True)

    class Meta:
        ordering = ["nama"]
        verbose_name_plural = "motif"

    def __str__(self):
        return self.nama


class AtributProduk(models.Model):
    """Master data untuk atribut yang belum punya tabel sendiri (teknik/bentuk/warna)."""

    class Jenis(models.TextChoices):
        TEKNIK = "teknik", "Teknik"
        BENTUK = "bentuk", "Bentuk"
        WARNA = "warna", "Warna"

    jenis = models.CharField(max_length=10, choices=Jenis.choices)
    nama = models.CharField(max_length=60)
    slug = models.SlugField(max_length=60)
    urutan = models.PositiveSmallIntegerField(default=0)
    aktif = models.BooleanField(default=True)

    class Meta:
        ordering = ["jenis", "urutan", "id"]
        verbose_name_plural = "atribut produk"
        constraints = [
            models.UniqueConstraint(
                fields=["jenis", "slug"], name="atribut_jenis_slug_unik"
            ),
            models.UniqueConstraint(
                Lower("jenis"),
                Lower("nama"),
                name="atribut_jenis_nama_ci_unik",
            ),
        ]

    def __str__(self):
        return f"{self.jenis}: {self.nama}"


class Produk(models.Model):
    class Jenis(models.TextChoices):
        BATIK = "batik", "Batik"
        NON_BATIK = "non-batik", "Non-Batik"

    class Teknik(models.TextChoices):
        TULIS = "tulis", "Batik Tulis"
        CAP = "cap", "Batik Cap"
        KOMBINASI = "kombinasi", "Kombinasi"

    class Warna(models.TextChoices):
        INDIGO = "indigo", "Indigo"
        SOGA = "soga", "Soga"
        KREM = "krem", "Krem"
        HITAM = "hitam", "Hitam"

    nama = models.CharField(max_length=140)
    slug = models.SlugField(unique=True, max_length=160)
    kategori = models.ForeignKey(
        Kategori, on_delete=models.PROTECT, related_name="produk"
    )
    jenis = models.CharField(max_length=10, choices=Jenis.choices, default=Jenis.BATIK)
    # Motif dan teknik hanya untuk batik; produk non-batik boleh kosong.
    # Nilai baru dari master AtributProduk boleh melebihi pilihan bawaan.
    teknik = models.CharField(max_length=40, choices=Teknik.choices, blank=True)
    motif = models.ForeignKey(
        Motif, on_delete=models.PROTECT, related_name="produk", null=True, blank=True
    )
    bentuk = models.SlugField(
        help_text="kemeja, blus, dress, rok, outer, kain, selendang, pouch"
    )
    warna_utama = models.CharField(max_length=40, choices=Warna.choices)
    koleksi = models.CharField(max_length=80, blank=True)
    perajin = models.CharField(max_length=80, blank=True)
    deskripsi = models.TextField(blank=True)
    bahan_detail = models.TextField(blank=True)
    perawatan = models.TextField(blank=True)
    cerita_judul = models.CharField(max_length=120, blank=True)
    cerita_isi = models.TextField(blank=True)
    harga = models.PositiveIntegerField(help_text="Rupiah, tanpa desimal")
    berat_gram = models.PositiveIntegerField(
        default=500,
        validators=[MinValueValidator(1), MaxValueValidator(30000)],
        help_text="Berat satu barang dalam gram (untuk tarif kurir)",
    )
    rating = models.DecimalField(max_digits=2, decimal_places=1, default=0)
    jumlah_ulasan = models.PositiveIntegerField(default=0)
    terjual = models.PositiveIntegerField(default=0)
    unggulan = models.BooleanField(
        default=False, help_text="Tampil dengan lencana Pilihan Mankota"
    )
    aktif = models.BooleanField(default=True)
    dibuat = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-terjual", "id"]
        verbose_name_plural = "produk"
        constraints = [
            # Unique biasa peka kapitalisasi; index fungsional menutup celah itu.
            models.UniqueConstraint(Lower("nama"), name="produk_nama_ci_unik"),
            models.UniqueConstraint(Lower("slug"), name="produk_slug_ci_unik"),
        ]

    def __str__(self):
        return self.nama

    @property
    def teknik_label(self):
        if self.jenis == self.Jenis.NON_BATIK:
            return "Non-batik"
        label = self.get_teknik_display()
        if self.teknik and label == self.teknik:
            # Teknik dari master AtributProduk: tampilkan nama, bukan slug.
            nama = (
                AtributProduk.objects.filter(
                    jenis=AtributProduk.Jenis.TEKNIK, slug=self.teknik
                )
                .values_list("nama", flat=True)
                .first()
            )
            return nama or label
        return label

    @property
    def label(self):
        if self.jenis == self.Jenis.NON_BATIK:
            teknik = "Non-batik"
        elif self.teknik == self.Teknik.KOMBINASI:
            teknik = "Kombinasi"
        elif self.teknik in self.Teknik.values:
            teknik = f"Batik {self.teknik}"
        else:
            nama = self.teknik_label
            teknik = nama if nama.lower().startswith("batik") else f"Batik {nama}"
        return f"{self.kategori.label_pendek} · {teknik}"


class Varian(models.Model):
    class Ukuran(models.TextChoices):
        S = "S", "S"
        M = "M", "M"
        L = "L", "L"
        XL = "XL", "XL"
        XXL = "XXL", "XXL"
        ALL = "ALL", "Satu ukuran"

    produk = models.ForeignKey(Produk, on_delete=models.CASCADE, related_name="varian")
    warna = models.CharField(max_length=10, choices=Produk.Warna.choices)
    ukuran = models.CharField(max_length=3, choices=Ukuran.choices)
    sku = models.CharField(max_length=40, unique=True)
    harga_beli = models.PositiveIntegerField(
        default=0, help_text="Harga beli/HPP, Rupiah tanpa desimal; hanya untuk admin"
    )
    # Dibuat sekali, tidak pernah dihitung ulang: isi QR dan riwayat cetak tetap sah.
    qr_token = models.CharField(
        max_length=32, unique=True, editable=False, default=generate_qr_token
    )
    # Identitas permanen untuk barcode Code 128; SKU bisa diedit, jadi tidak dipakai.
    barcode = models.CharField(
        max_length=BARCODE_PANJANG,
        unique=True,
        editable=False,
        default=generate_barcode,
        validators=[RegexValidator(BARCODE_RE, "Barcode harus berupa 10 digit angka.")],
    )
    aktif = models.BooleanField(default=True)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(
                fields=["produk", "warna", "ukuran"], name="varian_unik"
            ),
            models.UniqueConstraint(Lower("sku"), name="varian_sku_ci_unik"),
        ]
        verbose_name_plural = "varian"

    def __str__(self):
        return self.sku


class FotoProduk(models.Model):
    class Jenis(models.TextChoices):
        DEPAN = "depan", "Tampak depan"
        DETAIL = "detail", "Detail motif"
        BELAKANG = "belakang", "Tampak belakang"
        MODEL = "model", "Dikenakan"

    produk = models.ForeignKey(Produk, on_delete=models.CASCADE, related_name="foto")
    jenis = models.CharField(max_length=10, choices=Jenis.choices, default=Jenis.DEPAN)
    gambar = models.ImageField(
        upload_to="produk/",
        blank=True,
        null=True,
        help_text="Kosongkan untuk memakai ilustrasi motif otomatis",
    )
    urutan = models.PositiveSmallIntegerField(default=0)
    alt = models.CharField(max_length=160, blank=True)

    class Meta:
        ordering = ["urutan", "id"]
        verbose_name_plural = "foto produk"


class Ulasan(models.Model):
    """Ulasan produk oleh pembeli terverifikasi; satu ulasan per user per produk."""

    produk = models.ForeignKey(Produk, on_delete=models.CASCADE, related_name="ulasan")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="ulasan"
    )
    rating = models.PositiveSmallIntegerField()
    teks = models.CharField(max_length=1000, blank=True)
    # Ulasan langsung tampil; admin bisa menyembunyikan lewat moderasi.
    tampil = models.BooleanField(default=True)
    dibuat = models.DateTimeField(auto_now_add=True)
    diperbarui = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-dibuat", "-id"]
        verbose_name_plural = "ulasan"
        constraints = [
            models.UniqueConstraint(
                fields=["produk", "user"], name="ulasan_unik_per_produk"
            ),
            models.CheckConstraint(
                condition=models.Q(rating__gte=1, rating__lte=5),
                name="ulasan_rating_1_5",
            ),
        ]

    def __str__(self):
        return f"{self.produk_id}:{self.user_id}"


class PanduanUkuran(models.Model):
    """Tabel panduan ukuran per kategori; baris pertama adalah header."""

    kategori = models.OneToOneField(
        Kategori, on_delete=models.CASCADE, related_name="panduan_ukuran"
    )
    tabel = models.JSONField(default=list)
    diperbarui = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = "panduan ukuran"

    def __str__(self):
        return self.kategori.nama
