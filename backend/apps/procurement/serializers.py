from rest_framework import serializers

from apps.catalog.models import Varian

from . import selectors
from .models import (
    GoodsReceipt,
    GoodsReceiptItem,
    PurchaseOrder,
    PurchaseOrderItem,
    Supplier,
)

# Batas atas menjaga hasil kali qty x harga tetap di dalam BigInteger.
MAKS_QTY = 1_000_000
MAKS_RUPIAH = 1_000_000_000_000


class PemasokSerializer(serializers.ModelSerializer):
    class Meta:
        model = Supplier
        fields = [
            "id",
            "nama",
            "kontak",
            "telepon",
            "email",
            "alamat",
            "catatan",
            "aktif",
            "dibuat",
            "diperbarui",
        ]
        read_only_fields = ["dibuat", "diperbarui"]

    def validate_nama(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Nama pemasok wajib diisi.")
        return value

    def validate_email(self, value):
        return value.strip().lower()


class ItemPengadaanSerializer(serializers.ModelSerializer):
    varian = serializers.IntegerField(source="varian_id", read_only=True)
    produk = serializers.CharField(source="varian.produk.nama", read_only=True)
    sku = serializers.CharField(source="varian.sku", read_only=True)
    ukuran = serializers.CharField(source="varian.ukuran", read_only=True)
    warna = serializers.CharField(source="varian.warna", read_only=True)
    subtotal = serializers.IntegerField(read_only=True)
    sisa = serializers.IntegerField(read_only=True)

    class Meta:
        model = PurchaseOrderItem
        fields = [
            "id",
            "varian",
            "produk",
            "sku",
            "ukuran",
            "warna",
            "qty",
            "qty_diterima",
            "sisa",
            "unit_cost",
            "subtotal",
        ]
        read_only_fields = fields


class PesananRingkasSerializer(serializers.ModelSerializer):
    supplier = serializers.IntegerField(source="supplier_id", read_only=True)
    supplier_nama = serializers.CharField(source="supplier.nama", read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    jumlah_item = serializers.SerializerMethodField()
    jumlah_diterima = serializers.SerializerMethodField()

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
            "dibuat",
        ]
        read_only_fields = fields

    def get_jumlah_item(self, obj) -> int:
        return sum(item.qty for item in obj.items.all())

    def get_jumlah_diterima(self, obj) -> int:
        return sum(item.qty_diterima for item in obj.items.all())


class ItemPenerimaanSerializer(serializers.ModelSerializer):
    item = serializers.IntegerField(source="item_id", read_only=True)
    varian = serializers.IntegerField(source="item.varian_id", read_only=True)
    sku = serializers.CharField(source="item.varian.sku", read_only=True)

    class Meta:
        model = GoodsReceiptItem
        fields = ["id", "item", "varian", "sku", "qty"]
        read_only_fields = fields


class PenerimaanSerializer(serializers.ModelSerializer):
    dibuat_oleh = serializers.EmailField(source="dibuat_oleh.email", read_only=True)
    items = ItemPenerimaanSerializer(many=True, read_only=True)

    class Meta:
        model = GoodsReceipt
        fields = ["id", "nomor", "tanggal", "catatan", "dibuat_oleh", "dibuat", "items"]
        read_only_fields = fields


class PesananDetailSerializer(PesananRingkasSerializer):
    dibuat_oleh = serializers.EmailField(source="dibuat_oleh.email", read_only=True)
    nilai_po = serializers.SerializerMethodField()
    nilai_diterima = serializers.SerializerMethodField()
    nilai_belum_diterima = serializers.SerializerMethodField()
    nilai_dibatalkan = serializers.SerializerMethodField()
    items = ItemPengadaanSerializer(many=True, read_only=True)
    penerimaan = PenerimaanSerializer(many=True, read_only=True)

    class Meta(PesananRingkasSerializer.Meta):
        fields = [
            *PesananRingkasSerializer.Meta.fields,
            "nilai_po",
            "nilai_diterima",
            "nilai_belum_diterima",
            "nilai_dibatalkan",
            "catatan",
            "dibuat_oleh",
            "diperbarui",
            "items",
            "penerimaan",
        ]
        read_only_fields = fields

    def _nilai(self, obj) -> dict[str, int]:
        return selectors.nilai_pesanan(obj)

    def get_nilai_po(self, obj) -> int:
        return self._nilai(obj)["nilai_po"]

    def get_nilai_diterima(self, obj) -> int:
        return self._nilai(obj)["nilai_diterima"]

    def get_nilai_belum_diterima(self, obj) -> int:
        return self._nilai(obj)["nilai_belum_diterima"]

    def get_nilai_dibatalkan(self, obj) -> int:
        return self._nilai(obj)["nilai_dibatalkan"]


class ItemMasukSerializer(serializers.Serializer):
    varian = serializers.PrimaryKeyRelatedField(queryset=Varian.objects.all())
    qty = serializers.IntegerField(min_value=1, max_value=MAKS_QTY)
    unit_cost = serializers.IntegerField(min_value=1, max_value=MAKS_RUPIAH)

    def validate_unit_cost(self, value):
        if value <= 0:
            raise serializers.ValidationError("Harga beli harus lebih dari 0.")
        return value


class BuatPengadaanSerializer(serializers.Serializer):
    supplier = serializers.PrimaryKeyRelatedField(queryset=Supplier.objects.all())
    tanggal = serializers.DateField(required=False)
    catatan = serializers.CharField(required=False, allow_blank=True, max_length=2000)
    items = ItemMasukSerializer(many=True, allow_empty=False)

    def validate_supplier(self, value):
        if not value.aktif:
            raise serializers.ValidationError("Pemasok tidak aktif.")
        return value

    def validate_items(self, value):
        ids = [item["varian"].pk for item in value]
        if len(ids) != len(set(ids)):
            raise serializers.ValidationError("Satu varian hanya boleh muncul sekali.")
        return value


class UbahPesananSerializer(serializers.Serializer):
    supplier = serializers.PrimaryKeyRelatedField(
        queryset=Supplier.objects.all(), required=False
    )
    tanggal = serializers.DateField(required=False)
    catatan = serializers.CharField(required=False, allow_blank=True, max_length=2000)
    items = ItemMasukSerializer(many=True, allow_empty=False, required=False)

    def validate_supplier(self, value):
        if not value.aktif:
            raise serializers.ValidationError("Pemasok tidak aktif.")
        return value

    def validate_items(self, value):
        ids = [item["varian"].pk for item in value]
        if len(ids) != len(set(ids)):
            raise serializers.ValidationError("Satu varian hanya boleh muncul sekali.")
        return value


class ItemTerimaSerializer(serializers.Serializer):
    item = serializers.IntegerField(min_value=1)
    qty = serializers.IntegerField(min_value=1, max_value=MAKS_QTY)


class TerimaBarangSerializer(serializers.Serializer):
    tanggal = serializers.DateField(required=False)
    catatan = serializers.CharField(required=False, allow_blank=True, max_length=2000)
    items = ItemTerimaSerializer(many=True, allow_empty=False)

    def validate_items(self, value):
        ids = [item["item"] for item in value]
        if len(ids) != len(set(ids)):
            raise serializers.ValidationError(
                "Satu item hanya boleh diterima sekali per penerimaan."
            )
        return value


class FilterPemasokSerializer(serializers.Serializer):
    q = serializers.CharField(required=False, allow_blank=True)
    # ChoiceField, bukan BooleanField: BooleanField DRF menganggap parameter
    # yang tidak dikirim sebagai false pada QueryDict.
    aktif = serializers.ChoiceField(choices=("true", "false"), required=False)


class FilterPesananSerializer(serializers.Serializer):
    q = serializers.CharField(required=False, allow_blank=True)
    status = serializers.ChoiceField(
        choices=PurchaseOrder.Status.choices, required=False
    )
    supplier = serializers.IntegerField(required=False, min_value=1)


class _HalamanSerializer(serializers.Serializer):
    count = serializers.IntegerField()
    next = serializers.CharField(allow_null=True)
    previous = serializers.CharField(allow_null=True)


class HalamanPemasokSerializer(_HalamanSerializer):
    results = PemasokSerializer(many=True)


class HalamanPesananSerializer(_HalamanSerializer):
    results = PesananRingkasSerializer(many=True)


class HalamanPenerimaanSerializer(_HalamanSerializer):
    results = PenerimaanSerializer(many=True)
