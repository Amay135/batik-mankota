from rest_framework import serializers

from apps.catalog.serializers import boleh_stok_angka, status_stok, url_foto
from apps.inventory.selectors import available_for_variant

from . import services
from .models import ItemKeranjang, ItemPesanan, Pesanan


class ItemKeranjangSerializer(serializers.ModelSerializer):
    varian = serializers.SerializerMethodField()
    produk = serializers.SerializerMethodField()
    harga = serializers.SerializerMethodField()
    subtotal = serializers.SerializerMethodField()

    class Meta:
        model = ItemKeranjang
        fields = ["id", "jumlah", "varian", "produk", "harga", "subtotal"]

    def get_varian(self, o):
        v = o.varian
        tersedia = available_for_variant(v)
        data = {"id": v.id, "sku": v.sku, "warna": v.warna, "ukuran": v.ukuran}
        if boleh_stok_angka(self.context.get("request")):
            data["stok"] = tersedia
        else:
            data["status_stok"] = status_stok(tersedia)
        return data

    def get_produk(self, o):
        p = o.varian.produk
        fotos = list(p.foto.all())
        return {
            "slug": p.slug,
            "nama": p.nama,
            "motif": p.motif.slug if p.motif else None,
            "bentuk": p.bentuk,
            "warna_utama": p.warna_utama,
            "foto_utama": url_foto(fotos[0], self.context.get("request"))
            if fotos
            else None,
        }

    def get_harga(self, o):
        return o.varian.produk.harga

    def get_subtotal(self, o):
        return o.varian.produk.harga * o.jumlah


class RingkasanSerializer(serializers.Serializer):
    jumlah_produk = serializers.IntegerField()
    jumlah_barang = serializers.IntegerField()
    subtotal = serializers.IntegerField()
    ongkir = serializers.IntegerField()
    promo_ongkir = serializers.IntegerField()
    diskon_voucher = serializers.IntegerField()
    kode_voucher = serializers.CharField()
    voucher_galat = serializers.CharField(allow_null=True)
    total = serializers.IntegerField()
    gratis_ongkir_min = serializers.IntegerField()
    status_ongkir = serializers.ChoiceField(
        choices=[
            services.STATUS_ONGKIR_BELUM,
            services.STATUS_ONGKIR_OK,
            services.STATUS_ONGKIR_TIDAK_TERSEDIA,
        ]
    )
    estimasi_kirim = serializers.CharField(allow_blank=True)
    kurir = serializers.CharField()


class TujuanKeranjangSerializer(serializers.Serializer):
    kode_pos = serializers.RegexField(
        r"^\d{5}$",
        allow_blank=True,
        error_messages={"invalid": "Kode pos harus 5 digit."},
    )
    kurir_kode = serializers.CharField(
        max_length=20, allow_blank=True, required=False, default=""
    )
    layanan_kode = serializers.CharField(
        max_length=30, allow_blank=True, required=False, default=""
    )


class KeranjangSerializer(serializers.Serializer):
    item = ItemKeranjangSerializer(many=True)
    ringkasan = RingkasanSerializer()
    tujuan = TujuanKeranjangSerializer()


class OpsiPengirimanSerializer(serializers.Serializer):
    kurir_kode = serializers.CharField()
    kurir_nama = serializers.CharField()
    layanan_kode = serializers.CharField()
    layanan_nama = serializers.CharField()
    harga = serializers.IntegerField()
    estimasi = serializers.CharField(allow_blank=True)


class RiwayatLacakSerializer(serializers.Serializer):
    waktu = serializers.CharField(allow_blank=True)
    status = serializers.CharField(allow_blank=True)
    keterangan = serializers.CharField(allow_blank=True)


class LacakSerializer(serializers.Serializer):
    resi = serializers.CharField(allow_blank=True)
    status = serializers.CharField(allow_blank=True)
    riwayat = RiwayatLacakSerializer(many=True)


class SnapSerializer(serializers.Serializer):
    snap_token = serializers.CharField()
    client_key = serializers.CharField()
    snap_js_url = serializers.CharField()


class TambahItemSerializer(serializers.Serializer):
    varian_id = serializers.IntegerField()
    jumlah = serializers.IntegerField(default=1)


class UbahJumlahSerializer(serializers.Serializer):
    jumlah = serializers.IntegerField()


class KodeVoucherSerializer(serializers.Serializer):
    kode = serializers.CharField()


class ItemPesananSerializer(serializers.ModelSerializer):
    subtotal = serializers.IntegerField(read_only=True)
    # Slug produk saat ini (bukan snapshot `slug`), dipakai untuk menulis ulasan.
    produk_slug = serializers.CharField(source="varian.produk.slug", read_only=True)
    sudah_diulas = serializers.SerializerMethodField()

    def get_sudah_diulas(self, o) -> bool:
        # Diisi view lewat context["produk_diulas"]; tanpa context selalu False.
        return o.varian.produk_id in self.context.get("produk_diulas", ())

    class Meta:
        model = ItemPesanan
        fields = [
            "nama",
            "slug",
            "produk_slug",
            "sudah_diulas",
            "motif",
            "bentuk",
            "warna",
            "ukuran",
            "sku",
            "harga",
            "jumlah",
            "subtotal",
        ]


class PesananSerializer(serializers.ModelSerializer):
    item = ItemPesananSerializer(many=True, read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    metode_label = serializers.CharField(
        source="get_metode_bayar_display", read_only=True
    )
    bisa_dibayar = serializers.SerializerMethodField()

    def get_bisa_dibayar(self, o) -> bool:
        return services.bisa_dibayar(o)

    class Meta:
        model = Pesanan
        fields = [
            "nomor",
            "status",
            "status_label",
            "nama_lengkap",
            "whatsapp",
            "email",
            "alamat",
            "provinsi",
            "kota",
            "kecamatan",
            "kode_pos",
            "kurir",
            "voucher_kode",
            "subtotal",
            "ongkir",
            "promo_ongkir",
            "diskon",
            "total",
            "metode_bayar",
            "metode_label",
            "bank",
            "nomor_va",
            "batas_bayar",
            "dibuat",
            "item",
            "estimasi_kirim",
            "status_gateway",
            "dibayar_pada",
            "bisa_dibayar",
            "resi",
            "status_kirim",
            "link_lacak",
        ]


class BuatPesananSerializer(serializers.Serializer):
    nama_lengkap = serializers.CharField(max_length=120)
    whatsapp = serializers.RegexField(
        r"^[0-9+\s-]{9,20}$", error_messages={"invalid": "Nomor WhatsApp tidak valid."}
    )
    email = serializers.EmailField()
    alamat = serializers.CharField(max_length=255)
    provinsi = serializers.CharField(max_length=60)
    kota = serializers.CharField(max_length=80)
    kecamatan = serializers.CharField(max_length=80)
    kode_pos = serializers.RegexField(
        r"^\d{5}$", error_messages={"invalid": "Kode pos harus 5 digit."}
    )
    kurir_kode = serializers.CharField(max_length=20)
    layanan_kode = serializers.CharField(max_length=30)
