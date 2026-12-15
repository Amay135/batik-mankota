from rest_framework import serializers

from apps.catalog.models import Varian
from apps.inventory.selectors import available_for_variant

from .models import Attendance, CashExpense, CashShift, Employee


class VarianScanSerializer(serializers.ModelSerializer):
    nama = serializers.CharField(source="produk.nama")
    warna = serializers.CharField(source="get_warna_display")
    ukuran = serializers.CharField(source="get_ukuran_display")
    harga = serializers.IntegerField(source="produk.harga")
    stok = serializers.SerializerMethodField()

    class Meta:
        model = Varian
        fields = ["id", "nama", "sku", "barcode", "warna", "ukuran", "harga", "stok"]

    def get_stok(self, obj) -> int:
        return available_for_variant(obj)


class KaryawanSerializer(serializers.ModelSerializer):
    """Daftar untuk layar kasir: tanpa nomor HP."""

    nama = serializers.CharField(source="name", read_only=True)

    class Meta:
        model = Employee
        fields = ["id", "nama"]


class KaryawanAdminSerializer(serializers.ModelSerializer):
    nama = serializers.CharField(source="name", max_length=120)
    hp = serializers.CharField(
        source="phone", max_length=20, required=False, allow_blank=True
    )
    aktif = serializers.BooleanField(source="is_active", required=False, default=True)

    class Meta:
        model = Employee
        fields = ["id", "nama", "hp", "aktif"]


class AbsensiSerializer(serializers.ModelSerializer):
    karyawan_id = serializers.IntegerField(source="employee_id")
    tanggal = serializers.DateField(source="date")
    masuk = serializers.DateTimeField(source="check_in")
    pulang = serializers.DateTimeField(source="check_out", allow_null=True)

    class Meta:
        model = Attendance
        fields = ["karyawan_id", "tanggal", "masuk", "pulang"]


class AbsenSerializer(serializers.Serializer):
    karyawan_id = serializers.IntegerField(min_value=1)


# Rupiah bulat; batas atas mencegah salah ketik yang tidak masuk akal.
MAKS_RUPIAH = 999_999_999_999


class PengeluaranSerializer(serializers.ModelSerializer):
    waktu = serializers.DateTimeField(source="created_at")
    jumlah = serializers.IntegerField(source="amount")
    keterangan = serializers.CharField(source="description")

    class Meta:
        model = CashExpense
        fields = ["id", "waktu", "jumlah", "keterangan"]


class ShiftSerializer(serializers.ModelSerializer):
    pemegang = serializers.CharField(source="holder_name")
    saldo_awal = serializers.IntegerField(source="opening_cash")
    uang_aktual = serializers.IntegerField(source="counted_cash", allow_null=True)
    dibuka = serializers.DateTimeField(source="opened_at")
    ditutup = serializers.DateTimeField(source="closed_at", allow_null=True)
    pengeluaran = PengeluaranSerializer(source="expenses", many=True)

    class Meta:
        model = CashShift
        fields = [
            "id",
            "pemegang",
            "saldo_awal",
            "uang_aktual",
            "dibuka",
            "ditutup",
            "pengeluaran",
        ]


class BukaShiftSerializer(serializers.Serializer):
    karyawan_id = serializers.IntegerField(min_value=1)
    saldo_awal = serializers.IntegerField(min_value=0, max_value=MAKS_RUPIAH)


class UbahShiftSerializer(serializers.Serializer):
    saldo_awal = serializers.IntegerField(min_value=0, max_value=MAKS_RUPIAH)


class TutupShiftSerializer(serializers.Serializer):
    uang_aktual = serializers.IntegerField(min_value=0, max_value=MAKS_RUPIAH)


class PengeluaranBaruSerializer(serializers.Serializer):
    jumlah = serializers.IntegerField(min_value=1, max_value=MAKS_RUPIAH)
    keterangan = serializers.CharField(max_length=100)
