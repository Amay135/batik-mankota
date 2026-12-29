from rest_framework import serializers

from apps.audit.models import AuditLog
from apps.finance.models import Expense
from apps.orders.models import Pesanan
from apps.procurement.models import PurchaseOrder
from apps.procurement.selectors import nilai_pesanan

from .selectors import PECAHAN, PERIODE


class AktivitasDasborSerializer(serializers.ModelSerializer):
    aksi_label = serializers.CharField(source="get_action_display", read_only=True)
    pelaku = serializers.EmailField(source="actor.email", read_only=True)

    class Meta:
        model = AuditLog
        # before/after sengaja tidak dikirim; ringkasan cukup aksi dan waktunya.
        fields = [
            "id",
            "action",
            "aksi_label",
            "pelaku",
            "entity",
            "entity_id",
            "created_at",
        ]
        read_only_fields = fields


class RingkasanDasborSerializer(serializers.Serializer):
    tanggal = serializers.DateField()
    penjualan_hari_ini = serializers.IntegerField()
    pesanan_hari_ini = serializers.IntegerField()
    pesanan_menunggu_pembayaran = serializers.IntegerField()
    produk_terjual_hari_ini = serializers.IntegerField()
    varian_stok_menipis = serializers.IntegerField()
    varian_stok_habis = serializers.IntegerField()
    aktivitas = AktivitasDasborSerializer(many=True)


# --- Filter ----------------------------------------------------------------


class FilterPeriodeSerializer(serializers.Serializer):
    periode = serializers.ChoiceField(
        choices=PERIODE, required=False, default="30-hari"
    )
    dari = serializers.DateField(required=False)
    sampai = serializers.DateField(required=False)

    def validate(self, data):
        if data.get("periode") == "custom":
            if not data.get("dari") or not data.get("sampai"):
                raise serializers.ValidationError(
                    "Periode rentang tanggal membutuhkan isian dari dan sampai."
                )
            if data["dari"] > data["sampai"]:
                raise serializers.ValidationError(
                    "Tanggal awal tidak boleh melewati tanggal akhir."
                )
        return data


class FilterProdukTerlarisSerializer(FilterPeriodeSerializer):
    kategori = serializers.SlugField(required=False)
    urut = serializers.ChoiceField(
        choices=("jumlah", "omzet"), required=False, default="jumlah"
    )


class FilterNilaiStokSerializer(serializers.Serializer):
    q = serializers.CharField(required=False, allow_blank=True)
    kategori = serializers.SlugField(required=False)
    urut = serializers.ChoiceField(
        choices=("nilai", "stok"), required=False, default="nilai"
    )


class FilterStokMenipisSerializer(serializers.Serializer):
    q = serializers.CharField(required=False, allow_blank=True)
    status = serializers.ChoiceField(
        choices=("menipis", "kritis", "habis"), required=False
    )


# --- Laporan penjualan ------------------------------------------------------


class GrafikPenjualanSerializer(serializers.Serializer):
    tanggal = serializers.DateField()
    omzet = serializers.IntegerField()
    jumlah_transaksi = serializers.IntegerField()


class LaporanPenjualanSerializer(serializers.Serializer):
    periode = serializers.CharField()
    dari = serializers.DateField()
    sampai = serializers.DateField()
    omzet = serializers.IntegerField()
    jumlah_transaksi = serializers.IntegerField()
    rata_rata_transaksi = serializers.IntegerField()
    total_item = serializers.IntegerField()
    granularitas = serializers.CharField()
    grafik = GrafikPenjualanSerializer(many=True)


# --- Produk terlaris --------------------------------------------------------


class ProdukTerlarisSerializer(serializers.Serializer):
    varian = serializers.IntegerField(source="varian.pk")
    produk = serializers.CharField(source="varian.produk.nama")
    sku = serializers.CharField(source="varian.sku")
    ukuran = serializers.CharField(source="varian.ukuran")
    warna = serializers.CharField(source="varian.warna")
    gambar = serializers.SerializerMethodField()
    jumlah_terjual = serializers.IntegerField()
    omzet = serializers.IntegerField()
    kontribusi_persen = serializers.IntegerField()

    def get_gambar(self, obj) -> str | None:
        fotos = list(obj["varian"].produk.foto.all())
        if not fotos or not fotos[0].gambar:
            return None
        request = self.context.get("request")
        url = fotos[0].gambar.url
        return request.build_absolute_uri(url) if request else url


# --- Nilai stok -------------------------------------------------------------


class NilaiStokSerializer(serializers.Serializer):
    varian = serializers.IntegerField(source="variant_id")
    produk = serializers.CharField(source="variant.produk.nama")
    sku = serializers.CharField(source="variant.sku")
    ukuran = serializers.CharField(source="variant.ukuran")
    warna = serializers.CharField(source="variant.warna")
    stok_fisik = serializers.IntegerField()
    stok_terpesan = serializers.IntegerField()
    stok_tersedia = serializers.IntegerField()
    harga_beli = serializers.IntegerField(source="variant.harga_beli")
    nilai_stok = serializers.IntegerField()


class RingkasanNilaiStokSerializer(serializers.Serializer):
    jumlah_sku = serializers.IntegerField()
    total_unit = serializers.IntegerField()
    total_nilai = serializers.IntegerField()
    varian_tanpa_harga_modal = serializers.IntegerField()


# --- Stok menipis -----------------------------------------------------------


class StokMenipisSerializer(serializers.Serializer):
    varian = serializers.IntegerField(source="variant_id")
    produk = serializers.CharField(source="variant.produk.nama")
    sku = serializers.CharField(source="variant.sku")
    ukuran = serializers.CharField(source="variant.ukuran")
    warna = serializers.CharField(source="variant.warna")
    stok_fisik = serializers.IntegerField()
    stok_terpesan = serializers.IntegerField()
    stok_tersedia = serializers.IntegerField()
    stok_minimum = serializers.IntegerField(source="min_stock")
    status = serializers.CharField(source="status_laporan")


# --- Envelope paginasi (APIView tidak ditangani otomatis oleh spectacular) ---


class _HalamanSerializer(serializers.Serializer):
    count = serializers.IntegerField()
    next = serializers.CharField(allow_null=True)
    previous = serializers.CharField(allow_null=True)


class HalamanProdukTerlarisSerializer(_HalamanSerializer):
    results = ProdukTerlarisSerializer(many=True)


class HalamanNilaiStokSerializer(_HalamanSerializer):
    results = NilaiStokSerializer(many=True)
    ringkasan = RingkasanNilaiStokSerializer()


class HalamanStokMenipisSerializer(_HalamanSerializer):
    results = StokMenipisSerializer(many=True)


# --- Laporan pengadaan & keuangan (tahap 7) ---------------------------------

PECAHAN_CHOICES = [*PECAHAN, ("auto", "Otomatis")]


class FilterLaporanPengadaanSerializer(FilterPeriodeSerializer):
    status = serializers.ChoiceField(
        choices=PurchaseOrder.Status.choices, required=False
    )
    supplier = serializers.IntegerField(required=False, min_value=1)
    q = serializers.CharField(required=False, allow_blank=True)


class FilterLaporanSupplierSerializer(FilterPeriodeSerializer):
    q = serializers.CharField(required=False, allow_blank=True)


class FilterLaporanPengeluaranSerializer(FilterPeriodeSerializer):
    kategori = serializers.ChoiceField(choices=Expense.Kategori.choices, required=False)
    q = serializers.CharField(required=False, allow_blank=True)


class FilterKeuanganSerializer(FilterPeriodeSerializer):
    pecahan = serializers.ChoiceField(
        choices=PECAHAN_CHOICES, required=False, default="auto"
    )


class BarisPengadaanSerializer(serializers.ModelSerializer):
    supplier = serializers.IntegerField(source="supplier_id", read_only=True)
    supplier_nama = serializers.CharField(source="supplier.nama", read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    jumlah_item = serializers.SerializerMethodField()
    jumlah_diterima = serializers.SerializerMethodField()
    nilai_diterima = serializers.SerializerMethodField()
    nilai_belum_diterima = serializers.SerializerMethodField()
    nilai_dibatalkan = serializers.SerializerMethodField()

    class Meta:
        model = PurchaseOrder
        fields = [
            "id",
            "nomor",
            "supplier",
            "supplier_nama",
            "tanggal",
            "status",
            "status_label",
            "total",
            "jumlah_item",
            "jumlah_diterima",
            "nilai_diterima",
            "nilai_belum_diterima",
            "nilai_dibatalkan",
        ]
        read_only_fields = fields

    def get_jumlah_item(self, obj) -> int:
        return sum(item.qty for item in obj.items.all())

    def get_jumlah_diterima(self, obj) -> int:
        return sum(item.qty_diterima for item in obj.items.all())

    def get_nilai_diterima(self, obj) -> int:
        return nilai_pesanan(obj)["nilai_diterima"]

    def get_nilai_belum_diterima(self, obj) -> int:
        return nilai_pesanan(obj)["nilai_belum_diterima"]

    def get_nilai_dibatalkan(self, obj) -> int:
        return nilai_pesanan(obj)["nilai_dibatalkan"]


class HalamanPengadaanSerializer(_HalamanSerializer):
    results = BarisPengadaanSerializer(many=True)


class BarisSupplierSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    nama = serializers.CharField()
    kontak = serializers.CharField()
    telepon = serializers.CharField()
    email = serializers.CharField()
    aktif = serializers.BooleanField()
    jumlah_transaksi = serializers.IntegerField()
    total_pembelian = serializers.SerializerMethodField()
    terakhir_pembelian = serializers.DateField(allow_null=True)

    def get_total_pembelian(self, obj) -> int:
        # SUM tanpa baris bernilai None; laporan menampilkan 0.
        return obj.total_pembelian or 0


class HalamanSupplierSerializer(_HalamanSerializer):
    results = BarisSupplierSerializer(many=True)


class BarisPengeluaranSerializer(serializers.ModelSerializer):
    kategori_label = serializers.CharField(
        source="get_kategori_display", read_only=True
    )
    metode_label = serializers.CharField(source="get_metode_display", read_only=True)
    dibuat_oleh = serializers.EmailField(source="dibuat_oleh.email", read_only=True)

    class Meta:
        model = Expense
        fields = [
            "id",
            "nomor",
            "tanggal",
            "kategori",
            "kategori_label",
            "deskripsi",
            "nominal",
            "metode",
            "metode_label",
            "dibuat_oleh",
        ]
        read_only_fields = fields


class RingkasanPengeluaranLaporanSerializer(serializers.Serializer):
    total_nominal = serializers.IntegerField()


class HalamanPengeluaranLaporanSerializer(_HalamanSerializer):
    results = BarisPengeluaranSerializer(many=True)
    ringkasan = RingkasanPengeluaranLaporanSerializer()


class GrafikKeuanganSerializer(serializers.Serializer):
    tanggal = serializers.DateField()
    penjualan = serializers.IntegerField()
    penjualan_pos = serializers.IntegerField()
    penjualan_online = serializers.IntegerField()
    nilai_po = serializers.IntegerField()
    pembelian_diterima = serializers.IntegerField()
    pembelian_belum_diterima = serializers.IntegerField()
    pembelian_dibatalkan = serializers.IntegerField()
    pengeluaran = serializers.IntegerField()


class RingkasanKeuanganSerializer(serializers.Serializer):
    periode = serializers.CharField()
    dari = serializers.DateField()
    sampai = serializers.DateField()
    pecahan = serializers.CharField()
    penjualan = serializers.IntegerField()
    penjualan_pos = serializers.IntegerField()
    penjualan_online = serializers.IntegerField()
    nilai_po = serializers.IntegerField()
    pembelian_diterima = serializers.IntegerField()
    pembelian_belum_diterima = serializers.IntegerField()
    pembelian_dibatalkan = serializers.IntegerField()
    pengeluaran_operasional = serializers.IntegerField()
    pemasukan_tercatat = serializers.IntegerField()
    pengeluaran_tercatat = serializers.IntegerField()
    omzet_produk = serializers.IntegerField()
    total_hpp = serializers.IntegerField()
    laba_kotor = serializers.IntegerField()
    margin_persen = serializers.DecimalField(
        max_digits=20, decimal_places=2, allow_null=True
    )
    hpp_lengkap = serializers.BooleanField()
    item_tanpa_hpp = serializers.IntegerField()
    transaksi_tanpa_hpp = serializers.IntegerField()
    arus_kas = serializers.IntegerField(allow_null=True)
    catatan = serializers.ListField(child=serializers.CharField())
    grafik = GrafikKeuanganSerializer(many=True)


# --- Laporan penjualan gabungan POS + online (tahap 4) --------------------


class FilterPenjualanGabunganSerializer(FilterPeriodeSerializer):
    channel = serializers.ChoiceField(
        choices=Pesanan.Channel.choices, required=False, allow_blank=True
    )
    metode_bayar = serializers.ChoiceField(
        choices=[
            ("tunai", "Tunai POS"),
            ("qris", "QRIS POS"),
            ("transfer_bank", "Transfer Bank POS"),
            ("midtrans", "Online (Midtrans)"),
        ],
        required=False,
        allow_blank=True,
    )
    status_bayar = serializers.ChoiceField(
        choices=[
            ("lunas", "Lunas"),
            ("menunggu", "Belum dibayar"),
            ("batal", "Dibatalkan"),
        ],
        required=False,
        allow_blank=True,
    )
    q = serializers.CharField(required=False, allow_blank=True, max_length=50)


class RingkasanPenjualanGabunganSerializer(serializers.Serializer):
    total_transaksi = serializers.IntegerField()
    jumlah_transaksi_pos = serializers.IntegerField()
    jumlah_transaksi_online = serializers.IntegerField()
    omzet = serializers.IntegerField()
    omzet_pos = serializers.IntegerField()
    omzet_online = serializers.IntegerField()
    jumlah_belum_dibayar = serializers.IntegerField()
    jumlah_dibatalkan = serializers.IntegerField()
    total_item = serializers.IntegerField()
    omzet_produk = serializers.IntegerField()
    total_diskon = serializers.IntegerField()
    total_ongkir = serializers.IntegerField()
    total_promo_ongkir = serializers.IntegerField()
    ongkir_bersih = serializers.IntegerField()
    total_hpp = serializers.IntegerField()
    laba_kotor = serializers.IntegerField()
    margin_persen = serializers.DecimalField(
        max_digits=20, decimal_places=2, allow_null=True
    )
    hpp_lengkap = serializers.BooleanField()
    item_tanpa_hpp = serializers.IntegerField()
    transaksi_tanpa_hpp = serializers.IntegerField()


class GrafikPenjualanChannelSerializer(serializers.Serializer):
    tanggal = serializers.DateField()
    omzet_pos = serializers.IntegerField()
    omzet_online = serializers.IntegerField()
    jumlah_transaksi_pos = serializers.IntegerField()
    jumlah_transaksi_online = serializers.IntegerField()


class RingkasanMetodePembayaranSerializer(serializers.Serializer):
    channel = serializers.ChoiceField(choices=Pesanan.Channel.choices)
    metode_bayar = serializers.CharField()
    label = serializers.CharField()
    jumlah_berhasil = serializers.IntegerField()
    total_nominal = serializers.IntegerField()
    jumlah_belum_dibayar = serializers.IntegerField()
    jumlah_dibatalkan = serializers.IntegerField()


class BarisTransaksiGabunganSerializer(serializers.Serializer):
    nomor = serializers.CharField()
    channel = serializers.ChoiceField(choices=Pesanan.Channel.choices)
    channel_label = serializers.CharField()
    status = serializers.ChoiceField(choices=Pesanan.Status.choices)
    status_label = serializers.CharField()
    status_bayar = serializers.ChoiceField(choices=["lunas", "menunggu", "batal"])
    status_bayar_label = serializers.CharField()
    metode_bayar = serializers.CharField()
    metode_label = serializers.CharField()
    dibuat = serializers.DateTimeField()
    dibayar_pada = serializers.DateTimeField(allow_null=True)
    kasir = serializers.CharField(allow_null=True)
    subtotal = serializers.IntegerField()
    diskon = serializers.IntegerField()
    ongkir = serializers.IntegerField()
    promo_ongkir = serializers.IntegerField()
    total = serializers.IntegerField()
    jumlah_item = serializers.IntegerField()
    hpp_lengkap = serializers.BooleanField()


class HalamanPenjualanGabunganSerializer(_HalamanSerializer):
    periode = serializers.CharField()
    dari = serializers.DateField()
    sampai = serializers.DateField()
    granularitas = serializers.CharField()
    ringkasan = RingkasanPenjualanGabunganSerializer()
    grafik = GrafikPenjualanChannelSerializer(many=True)
    metode_pembayaran = RingkasanMetodePembayaranSerializer(many=True)
    results = BarisTransaksiGabunganSerializer(many=True)


# --- Rekonsiliasi shift kasir (tahap 4) ------------------------------------


class FilterLaporanShiftSerializer(FilterPeriodeSerializer):
    status = serializers.ChoiceField(
        choices=[("terbuka", "Terbuka"), ("tertutup", "Ditutup")],
        required=False,
        allow_blank=True,
    )


class RekonsiliasiShiftSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    kasir = serializers.CharField()
    status = serializers.ChoiceField(choices=["terbuka", "tertutup"])
    status_label = serializers.CharField()
    dibuka = serializers.DateTimeField()
    ditutup = serializers.DateTimeField(allow_null=True)
    saldo_awal = serializers.IntegerField()
    jumlah_transaksi = serializers.IntegerField()
    total_tunai = serializers.IntegerField()
    total_qris = serializers.IntegerField()
    total_transfer = serializers.IntegerField()
    total_penjualan = serializers.IntegerField()
    pengeluaran_kas = serializers.IntegerField()
    kas_seharusnya = serializers.IntegerField()
    kas_aktual = serializers.IntegerField(allow_null=True)
    selisih = serializers.IntegerField(allow_null=True)


class TransaksiShiftSerializer(serializers.Serializer):
    nomor = serializers.CharField()
    dibuat = serializers.DateTimeField()
    metode_bayar = serializers.CharField()
    metode_label = serializers.CharField()
    total = serializers.IntegerField()


class PengeluaranShiftSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    waktu = serializers.DateTimeField()
    jumlah = serializers.IntegerField()
    keterangan = serializers.CharField()


class HalamanRekonsiliasiShiftSerializer(_HalamanSerializer):
    results = RekonsiliasiShiftSerializer(many=True)


class DetailRekonsiliasiShiftSerializer(RekonsiliasiShiftSerializer):
    transaksi = TransaksiShiftSerializer(many=True)
    pengeluaran = PengeluaranShiftSerializer(many=True)
