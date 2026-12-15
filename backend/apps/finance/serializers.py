from rest_framework import serializers

from .models import Expense

MAKS_RUPIAH = 1_000_000_000_000


class PengeluaranKeuanganSerializer(serializers.ModelSerializer):
    kategori_label = serializers.CharField(
        source="get_kategori_display", read_only=True
    )
    metode_label = serializers.CharField(source="get_metode_display", read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    dibuat_oleh = serializers.EmailField(source="dibuat_oleh.email", read_only=True)
    dikonfirmasi_oleh = serializers.EmailField(
        source="dikonfirmasi_oleh.email", read_only=True, allow_null=True
    )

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
            "catatan",
            "status",
            "status_label",
            "dibuat_oleh",
            "dikonfirmasi_oleh",
            "dikonfirmasi_pada",
            "dibuat",
            "diperbarui",
        ]
        read_only_fields = fields


class BuatPengeluaranSerializer(serializers.Serializer):
    tanggal = serializers.DateField(required=False)
    kategori = serializers.ChoiceField(choices=Expense.Kategori.choices)
    deskripsi = serializers.CharField(max_length=255)
    nominal = serializers.IntegerField(min_value=1, max_value=MAKS_RUPIAH)
    metode = serializers.ChoiceField(choices=Expense.Metode.choices)
    catatan = serializers.CharField(required=False, allow_blank=True, max_length=2000)

    def validate_deskripsi(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Deskripsi wajib diisi.")
        return value


class UbahPengeluaranSerializer(serializers.Serializer):
    tanggal = serializers.DateField(required=False)
    kategori = serializers.ChoiceField(choices=Expense.Kategori.choices, required=False)
    deskripsi = serializers.CharField(max_length=255, required=False)
    nominal = serializers.IntegerField(
        min_value=1, max_value=MAKS_RUPIAH, required=False
    )
    metode = serializers.ChoiceField(choices=Expense.Metode.choices, required=False)
    catatan = serializers.CharField(required=False, allow_blank=True, max_length=2000)

    def validate_deskripsi(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Deskripsi wajib diisi.")
        return value


class FilterPengeluaranSerializer(serializers.Serializer):
    q = serializers.CharField(required=False, allow_blank=True)
    kategori = serializers.ChoiceField(choices=Expense.Kategori.choices, required=False)
    status = serializers.ChoiceField(choices=Expense.Status.choices, required=False)
    dari = serializers.DateField(required=False)
    sampai = serializers.DateField(required=False)

    def validate(self, data):
        if data.get("dari") and data.get("sampai") and data["dari"] > data["sampai"]:
            raise serializers.ValidationError(
                "Tanggal awal tidak boleh melewati tanggal akhir."
            )
        return data


class RingkasanPengeluaranSerializer(serializers.Serializer):
    total_nominal = serializers.IntegerField()


class _HalamanSerializer(serializers.Serializer):
    count = serializers.IntegerField()
    next = serializers.CharField(allow_null=True)
    previous = serializers.CharField(allow_null=True)


class HalamanPengeluaranSerializer(_HalamanSerializer):
    results = PengeluaranKeuanganSerializer(many=True)
    ringkasan = RingkasanPengeluaranSerializer()
