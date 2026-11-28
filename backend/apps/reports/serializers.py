from rest_framework import serializers

from apps.audit.models import AuditLog

from .selectors import PERIODE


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
