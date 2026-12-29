from rest_framework import serializers

from apps.catalog.serializers import boleh_stok_angka, status_stok, url_foto
from apps.inventory.selectors import available_for_variant

from . import services
from .models import ItemKeranjang, ItemPesanan, Pesanan, RiwayatStatusPesanan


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


# ---------------------------------------------------------------- dashboard admin

LABEL_STATUS_KIRIM = {
    "confirmed": "Dikonfirmasi",
    "scheduled": "Dijadwalkan",
    "allocated": "Kurir ditugaskan",
    "picking_up": "Kurir menuju lokasi penjemputan",
    "picked": "Paket dijemput kurir",
    "dropping_off": "Dalam perjalanan",
    "on_hold": "Ditahan sementara",
    "courier_not_found": "Kurir belum ditemukan",
    "delivered": "Paket sudah diterima",
    "rejected": "Ditolak penerima",
    "return_in_transit": "Dikembalikan ke pengirim",
    "returned": "Dikembalikan ke pengirim",
    "disposed": "Dimusnahkan",
    "cancelled": "Pengiriman dibatalkan",
    "dikirim": "Dikirim",
}


def label_status_kirim(kode: str) -> str:
    if not kode:
        return ""
    if kode in LABEL_STATUS_KIRIM:
        return LABEL_STATUS_KIRIM[kode]
    teks = kode.replace("_", " ")
    return teks[:1].upper() + teks[1:]


class FilterPesananAdminSerializer(serializers.Serializer):
    q = serializers.CharField(required=False, allow_blank=True, default="")
    status = serializers.ChoiceField(
        choices=Pesanan.Status.choices,
        required=False,
        allow_blank=True,
        default="",
    )
    status_bayar = serializers.ChoiceField(
        choices=["menunggu", "lunas", "batal"],
        required=False,
        allow_blank=True,
        default="",
    )
    status_kirim = serializers.CharField(required=False, allow_blank=True, default="")
    status_refund = serializers.ChoiceField(
        choices=["perlu", "selesai"],
        required=False,
        allow_blank=True,
        default="",
    )
    dari = serializers.DateField(required=False)
    sampai = serializers.DateField(required=False)

    def validate(self, data):
        if data.get("dari") and data.get("sampai") and data["dari"] > data["sampai"]:
            raise serializers.ValidationError(
                {"sampai": "Tanggal akhir tidak boleh sebelum tanggal awal."}
            )
        return data


class RingkasanPesananAdminSerializer(serializers.Serializer):
    total = serializers.IntegerField()
    menunggu_pembayaran = serializers.IntegerField()
    perlu_diproses = serializers.IntegerField()
    dalam_pengiriman = serializers.IntegerField()
    selesai = serializers.IntegerField()


class AdminPesananListSerializer(serializers.ModelSerializer):
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    metode_label = serializers.CharField(
        source="get_metode_bayar_display", read_only=True
    )
    status_bayar = serializers.SerializerMethodField()
    status_bayar_label = serializers.SerializerMethodField()
    status_pengiriman = serializers.SerializerMethodField()
    status_pengiriman_label = serializers.SerializerMethodField()

    def get_status_bayar(self, o) -> str:
        return services.status_bayar(o)

    def get_status_bayar_label(self, o) -> str:
        return services.LABEL_STATUS_BAYAR[services.status_bayar(o)]

    def get_status_pengiriman(self, o) -> str:
        return services.status_pengiriman(o)

    def get_status_pengiriman_label(self, o) -> str:
        return label_status_kirim(services.status_pengiriman(o))

    class Meta:
        model = Pesanan
        fields = [
            "nomor",
            "dibuat",
            "nama_lengkap",
            "kurir",
            "total",
            "status",
            "status_label",
            "status_bayar",
            "status_bayar_label",
            "metode_bayar",
            "metode_label",
            "status_pengiriman",
            "status_pengiriman_label",
            "status_kirim",
            "resi",
            "perlu_refund",
            "refund_selesai_pada",
        ]


class AdminItemPesananSerializer(serializers.ModelSerializer):
    subtotal = serializers.IntegerField(read_only=True)

    class Meta:
        model = ItemPesanan
        fields = [
            "nama",
            "sku",
            "motif",
            "bentuk",
            "warna",
            "ukuran",
            "harga",
            "jumlah",
            "subtotal",
        ]


class AdminRiwayatPesananSerializer(serializers.ModelSerializer):
    status_sebelum_label = serializers.SerializerMethodField()
    status_sesudah_label = serializers.CharField(
        source="get_status_sesudah_display", read_only=True
    )
    sumber_label = serializers.CharField(source="get_sumber_display", read_only=True)
    status_kirim_label = serializers.SerializerMethodField()
    aktor_email = serializers.SerializerMethodField()

    def get_status_sebelum_label(self, o) -> str:
        return dict(Pesanan.Status.choices).get(o.status_sebelum, o.status_sebelum)

    def get_status_kirim_label(self, o) -> str:
        return label_status_kirim(o.status_kirim)

    def get_aktor_email(self, o) -> str:
        return o.aktor.email if o.aktor else ""

    class Meta:
        model = RiwayatStatusPesanan
        fields = [
            "id",
            "status_sebelum",
            "status_sebelum_label",
            "status_sesudah",
            "status_sesudah_label",
            "status_kirim",
            "status_kirim_label",
            "catatan",
            "sumber",
            "sumber_label",
            "aktor_email",
            "dibuat",
        ]


class TandaiRefundSerializer(serializers.Serializer):
    catatan = serializers.CharField(
        max_length=300, required=False, allow_blank=True, default=""
    )


class AdminPesananDetailSerializer(AdminPesananListSerializer):
    item = AdminItemPesananSerializer(many=True, read_only=True)
    riwayat = AdminRiwayatPesananSerializer(many=True, read_only=True)
    bisa_diproses = serializers.SerializerMethodField()
    bisa_dikirim = serializers.SerializerMethodField()
    refund_diproses_oleh_email = serializers.SerializerMethodField()

    def get_bisa_diproses(self, o) -> bool:
        return services.bisa_diproses(o)

    def get_bisa_dikirim(self, o) -> bool:
        return services.bisa_dikirim(o)

    def get_refund_diproses_oleh_email(self, o) -> str:
        return o.refund_diproses_oleh.email if o.refund_diproses_oleh_id else ""

    class Meta(AdminPesananListSerializer.Meta):
        fields = [
            *AdminPesananListSerializer.Meta.fields,
            "email",
            "whatsapp",
            "alamat",
            "provinsi",
            "kota",
            "kecamatan",
            "kode_pos",
            "kurir_kode",
            "layanan_kode",
            "estimasi_kirim",
            "subtotal",
            "ongkir",
            "promo_ongkir",
            "diskon",
            "voucher_kode",
            "bank",
            "nomor_va",
            "batas_bayar",
            "dibayar_pada",
            "status_gateway",
            "id_transaksi",
            "biteship_order_id",
            "biteship_tracking_id",
            "link_lacak",
            "item",
            "riwayat",
            "bisa_diproses",
            "bisa_dikirim",
            "refund_diproses_oleh_email",
            "refund_catatan",
        ]
