from django.conf import settings
from django.db import models
from django.db.models import F, Q
from django.utils import timezone


class Voucher(models.Model):
    class Tipe(models.TextChoices):
        PERSEN = "persen", "Persen"
        NOMINAL = "nominal", "Nominal"

    kode = models.CharField(max_length=30, unique=True)
    tipe = models.CharField(max_length=8, choices=Tipe.choices)
    nilai = models.PositiveIntegerField()
    maks_diskon = models.PositiveIntegerField(
        default=0, help_text="0 = tanpa batas (untuk tipe persen)"
    )
    min_belanja = models.PositiveIntegerField(default=0)
    aktif = models.BooleanField(default=True)
    berlaku_hingga = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return self.kode

    def cek(self, subtotal):
        """Mengembalikan pesan galat bila voucher tidak bisa dipakai, selain itu None."""
        if not self.aktif or (
            self.berlaku_hingga and self.berlaku_hingga < timezone.now()
        ):
            return "Voucher sudah tidak berlaku."
        if subtotal < self.min_belanja:
            return (
                f"Minimal belanja Rp{self.min_belanja:,}".replace(",", ".")
                + " untuk voucher ini."
            )
        return None

    def hitung(self, subtotal):
        if self.tipe == self.Tipe.PERSEN:
            diskon = subtotal * self.nilai // 100
            if self.maks_diskon:
                diskon = min(diskon, self.maks_diskon)
        else:
            diskon = self.nilai
        return min(diskon, subtotal)


class Keranjang(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="keranjang"
    )
    voucher = models.ForeignKey(
        Voucher, null=True, blank=True, on_delete=models.SET_NULL
    )
    # Pilihan pengiriman untuk pratinjau ongkir; ongkir pesanan dihitung ulang ke Biteship saat checkout.
    tujuan_kode_pos = models.CharField(max_length=5, blank=True)
    kurir_kode = models.CharField(max_length=20, blank=True)
    layanan_kode = models.CharField(max_length=30, blank=True)
    diperbarui = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = "keranjang"


class ItemKeranjang(models.Model):
    keranjang = models.ForeignKey(
        Keranjang, on_delete=models.CASCADE, related_name="item"
    )
    varian = models.ForeignKey("catalog.Varian", on_delete=models.CASCADE)
    jumlah = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(
                fields=["keranjang", "varian"], name="item_keranjang_unik"
            )
        ]


class Pesanan(models.Model):
    class Status(models.TextChoices):
        MENUNGGU = "menunggu_pembayaran", "Menunggu pembayaran"
        DIBAYAR = "dibayar", "Sudah dibayar"
        DIPROSES = "diproses", "Sedang diproses"
        DIKIRIM = "dikirim", "Dalam pengiriman"
        SELESAI = "selesai", "Selesai"
        BATAL = "dibatalkan", "Dibatalkan"

    class Channel(models.TextChoices):
        ONLINE = "ONLINE", "Online"
        POS = "POS", "Kasir"

    class Metode(models.TextChoices):
        TRANSFER = "transfer_bank", "Transfer Bank"
        QRIS = "qris", "QRIS"
        DOMPET = "dompet_digital", "Dompet Digital"
        TUNAI = "tunai", "Tunai"

    nomor = models.CharField(max_length=24, unique=True)
    channel = models.CharField(
        max_length=8, choices=Channel.choices, default=Channel.ONLINE
    )
    # Diisi untuk transaksi POS; user (pembeli online) kosong untuk POS.
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="pesanan",
        null=True,
        blank=True,
    )
    kasir = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="pesanan_kasir",
        null=True,
        blank=True,
    )
    shift = models.ForeignKey(
        "pos.CashShift",
        on_delete=models.PROTECT,
        related_name="pesanan",
        null=True,
        blank=True,
    )
    # Idempotensi checkout online dan transaksi POS: unik bila terisi (satu ruang kunci).
    idempotency_key = models.CharField(
        max_length=64, null=True, blank=True, unique=True
    )
    idempotency_hash = models.CharField(max_length=64, blank=True)
    # Uang diterima untuk pembayaran tunai POS; kembalian dihitung dari total.
    cash_received = models.PositiveBigIntegerField(null=True, blank=True)
    # Nullable: transaksi lama dan pembeli tanpa data pelanggan tetap sah.
    pelanggan = models.ForeignKey(
        "crm.Pelanggan",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="pesanan",
    )
    status = models.CharField(
        max_length=24, choices=Status.choices, default=Status.MENUNGGU
    )

    nama_lengkap = models.CharField(max_length=120, blank=True)
    whatsapp = models.CharField(max_length=20, blank=True)
    email = models.EmailField(blank=True)
    alamat = models.CharField(max_length=255, blank=True)
    provinsi = models.CharField(max_length=60, blank=True)
    kota = models.CharField(max_length=80, blank=True)
    kecamatan = models.CharField(max_length=80, blank=True)
    kode_pos = models.CharField(max_length=10, blank=True)

    # Snapshot pilihan pelanggan: nama tampilan + kode untuk Biteship.
    kurir = models.CharField(max_length=80, blank=True)
    kurir_kode = models.CharField(max_length=20, blank=True)
    layanan_kode = models.CharField(max_length=30, blank=True)
    estimasi_kirim = models.CharField(max_length=40, blank=True)
    # Diisi saat kasir membuat pengiriman (Biteship).
    resi = models.CharField(max_length=60, blank=True)
    biteship_order_id = models.CharField(max_length=40, blank=True)
    biteship_tracking_id = models.CharField(max_length=40, blank=True)
    status_kirim = models.CharField(max_length=24, blank=True)
    link_lacak = models.URLField(max_length=300, blank=True)
    voucher_kode = models.CharField(max_length=30, blank=True)
    subtotal = models.PositiveIntegerField()
    ongkir = models.PositiveIntegerField(default=0)
    promo_ongkir = models.PositiveIntegerField(default=0)
    diskon = models.PositiveIntegerField(default=0)
    total = models.PositiveIntegerField()

    # Diisi dari notifikasi Midtrans (pelanggan memilih metode di jendela Snap).
    metode_bayar = models.CharField(max_length=20, choices=Metode.choices, blank=True)
    bank = models.CharField(max_length=10, blank=True)
    nomor_va = models.CharField(max_length=24, blank=True)
    batas_bayar = models.DateTimeField(null=True, blank=True)
    # Midtrans
    snap_token = models.CharField(max_length=64, blank=True)
    id_transaksi = models.CharField(max_length=64, blank=True)
    status_gateway = models.CharField(max_length=20, blank=True)
    dibayar_pada = models.DateTimeField(null=True, blank=True)
    # Pembayaran Midtrans masuk setelah pesanan batal/kedaluwarsa: tandai untuk refund manual admin.
    perlu_refund = models.BooleanField(default=False)
    # Penandaan internal admin bahwa refund manual sudah diproses (bukan bukti dana kembali dari Midtrans).
    refund_selesai_pada = models.DateTimeField(null=True, blank=True)
    refund_diproses_oleh = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="refund_pesanan_diproses",
    )
    refund_catatan = models.CharField(max_length=300, blank=True)
    dibuat = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-dibuat"]
        verbose_name_plural = "pesanan"
        constraints = [
            # Transaksi POS selalu punya kasir + shift; transaksi online selalu punya pembeli.
            models.CheckConstraint(
                condition=(
                    Q(
                        channel="POS",
                        kasir__isnull=False,
                        shift__isnull=False,
                        user__isnull=True,
                    )
                    | Q(
                        channel="ONLINE",
                        user__isnull=False,
                        kasir__isnull=True,
                        shift__isnull=True,
                    )
                ),
                name="pesanan_channel_konsisten",
            ),
            models.CheckConstraint(
                condition=(
                    Q(channel="ONLINE", cash_received__isnull=True)
                    | Q(
                        channel="POS",
                        metode_bayar="tunai",
                        cash_received__isnull=False,
                        cash_received__gte=F("total"),
                    )
                    | (
                        Q(channel="POS")
                        & ~Q(metode_bayar="tunai")
                        & Q(cash_received__isnull=True)
                    )
                ),
                name="pesanan_pos_cash_konsisten",
            ),
        ]

    def __str__(self):
        return self.nomor


class ItemPesanan(models.Model):
    pesanan = models.ForeignKey(Pesanan, on_delete=models.CASCADE, related_name="item")
    varian = models.ForeignKey(
        "catalog.Varian", on_delete=models.PROTECT, related_name="+"
    )
    # Snapshot, agar riwayat tidak berubah bila produk diedit.
    nama = models.CharField(max_length=140)
    slug = models.SlugField(max_length=160)
    motif = models.SlugField()
    bentuk = models.SlugField()
    warna = models.CharField(max_length=10)
    ukuran = models.CharField(max_length=3)
    sku = models.CharField(max_length=40)
    harga = models.PositiveIntegerField()
    # Snapshot HPP saat transaksi; tidak pernah dikirim ke kasir/user.
    unit_cost = models.PositiveBigIntegerField(default=0)
    jumlah = models.PositiveIntegerField()

    @property
    def subtotal(self):
        return self.harga * self.jumlah


class RiwayatStatusPesanan(models.Model):
    """Jejak perubahan status pesanan/pengiriman; append-only untuk ditampilkan di dashboard admin."""

    class Sumber(models.TextChoices):
        PEMBELI = "pembeli", "Pembeli"
        ADMIN = "admin", "Admin"
        SISTEM = "sistem", "Sistem"
        MIDTRANS = "midtrans", "Midtrans"
        BITESHIP = "biteship", "Biteship"

    pesanan = models.ForeignKey(
        Pesanan, on_delete=models.CASCADE, related_name="riwayat"
    )
    status_sebelum = models.CharField(max_length=24, blank=True)
    status_sesudah = models.CharField(max_length=24, choices=Pesanan.Status.choices)
    status_kirim = models.CharField(max_length=24, blank=True)
    catatan = models.CharField(max_length=200, blank=True)
    sumber = models.CharField(max_length=16, choices=Sumber.choices)
    aktor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="riwayat_pesanan",
    )
    dibuat = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["dibuat", "id"]
        verbose_name_plural = "riwayat status pesanan"

    def __str__(self):
        return f"{self.pesanan_id}: {self.status_sebelum} -> {self.status_sesudah}"
