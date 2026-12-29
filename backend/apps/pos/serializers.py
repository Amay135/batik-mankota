import re
from calendar import monthrange
from datetime import date

from django.conf import settings
from django.utils import timezone
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.accounts.models import User
from apps.catalog.models import Produk, Varian
from apps.inventory.selectors import available_for_variant
from apps.orders.models import ItemPesanan, Pesanan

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


class VarianKasirSerializer(serializers.ModelSerializer):
    warna_label = serializers.CharField(source="get_warna_display")
    ukuran_label = serializers.CharField(source="get_ukuran_display")
    stok = serializers.SerializerMethodField()

    class Meta:
        model = Varian
        fields = [
            "id",
            "warna",
            "warna_label",
            "ukuran",
            "ukuran_label",
            "sku",
            "barcode",
            "stok",
        ]

    @extend_schema_field({"type": "integer"})
    def get_stok(self, obj) -> int:
        return available_for_variant(obj)


class ProdukKasirSerializer(serializers.ModelSerializer):
    """Katalog kasir: hanya produk & varian aktif, harga jual dan stok tersedia."""

    kategori = serializers.SerializerMethodField()
    foto_utama = serializers.SerializerMethodField()
    varian = VarianKasirSerializer(many=True, read_only=True)
    stok_total = serializers.SerializerMethodField()

    class Meta:
        model = Produk
        fields = [
            "id",
            "slug",
            "nama",
            "kategori",
            "harga",
            "foto_utama",
            "varian",
            "stok_total",
        ]

    def get_kategori(self, obj) -> dict:
        return {"slug": obj.kategori.slug, "nama": obj.kategori.nama}

    def get_foto_utama(self, obj) -> str | None:
        fotos = list(obj.foto.all())
        if not fotos or not fotos[0].gambar:
            return None
        return fotos[0].gambar.url

    @extend_schema_field({"type": "integer"})
    def get_stok_total(self, obj) -> int:
        return sum(available_for_variant(v) for v in obj.varian.all())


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


class KaryawanKelolaSerializer(serializers.ModelSerializer):
    """Data karyawan lengkap untuk admin, termasuk akun yang tertaut."""

    nama = serializers.CharField(source="name", max_length=120)
    hp = serializers.CharField(
        source="phone", max_length=20, required=False, allow_blank=True
    )
    jabatan = serializers.CharField(
        source="position", max_length=60, required=False, allow_blank=True
    )
    alamat = serializers.CharField(
        source="address", max_length=255, required=False, allow_blank=True
    )
    tanggal_mulai_kerja = serializers.DateField(
        source="start_date", required=False, allow_null=True
    )
    aktif = serializers.BooleanField(source="is_active", required=False, default=True)
    akun_id = serializers.PrimaryKeyRelatedField(
        source="user",
        queryset=User.objects.filter(role__in=(User.Role.KASIR, User.Role.ADMIN)),
        required=False,
        allow_null=True,
    )
    akun = serializers.EmailField(source="user.email", read_only=True, allow_null=True)

    class Meta:
        model = Employee
        fields = [
            "id",
            "nama",
            "hp",
            "jabatan",
            "alamat",
            "tanggal_mulai_kerja",
            "aktif",
            "akun_id",
            "akun",
        ]

    def validate_nama(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Nama karyawan wajib diisi.")
        return value

    def validate_akun_id(self, value):
        qs = Employee.objects.filter(user=value)
        if self.instance is not None:
            qs = qs.exclude(pk=self.instance.pk)
        if value is not None and qs.exists():
            raise serializers.ValidationError(
                "Akun ini sudah tertaut ke karyawan lain."
            )
        return value


class FilterKaryawanSerializer(serializers.Serializer):
    q = serializers.CharField(required=False, allow_blank=True)
    status = serializers.ChoiceField(
        choices=["aktif", "nonaktif"], required=False, allow_blank=True
    )
    jabatan = serializers.CharField(required=False, allow_blank=True)


class AbsensiSerializer(serializers.ModelSerializer):
    karyawan_id = serializers.IntegerField(source="employee_id")
    tanggal = serializers.DateField(source="date")
    masuk = serializers.DateTimeField(source="check_in", allow_null=True)
    pulang = serializers.DateTimeField(source="check_out", allow_null=True)

    class Meta:
        model = Attendance
        fields = ["karyawan_id", "tanggal", "masuk", "pulang", "status"]


class AbsensiAdminSerializer(serializers.Serializer):
    id = serializers.IntegerField(allow_null=True)
    karyawan_id = serializers.IntegerField()
    nama = serializers.CharField()
    jabatan = serializers.CharField()
    tanggal = serializers.DateField()
    masuk = serializers.DateTimeField(allow_null=True)
    pulang = serializers.DateTimeField(allow_null=True)
    durasi_menit = serializers.IntegerField(allow_null=True)
    status = serializers.ChoiceField(choices=[*Attendance.Status.values, "belum"])
    status_label = serializers.CharField()
    keterangan = serializers.CharField()


class AbsensiAdminDetailSerializer(AbsensiAdminSerializer):
    hp = serializers.CharField()
    akun = serializers.EmailField(allow_null=True)
    tercatat_oleh = serializers.EmailField(allow_null=True)


class FilterAbsensiAdminSerializer(serializers.Serializer):
    q = serializers.CharField(required=False, allow_blank=True)
    tanggal = serializers.DateField(required=False)
    bulan = serializers.CharField(required=False, allow_blank=True)
    dari = serializers.DateField(required=False)
    sampai = serializers.DateField(required=False)
    jabatan = serializers.CharField(required=False, allow_blank=True)
    status = serializers.ChoiceField(
        choices=[*Attendance.Status.values, "belum"], required=False, allow_blank=True
    )

    def validate_bulan(self, value):
        if value and not re.fullmatch(r"\d{4}-\d{2}", value):
            raise serializers.ValidationError("Format bulan harus YYYY-MM.")
        return value

    def validate(self, attrs):
        if attrs.get("tanggal"):
            return attrs
        if attrs.get("bulan"):
            tahun, bulan = (int(x) for x in attrs["bulan"].split("-"))
            if not (1 <= tahun <= 9999 and 1 <= bulan <= 12):
                raise serializers.ValidationError({"bulan": "Bulan tidak valid."})
            attrs["dari"] = date(tahun, bulan, 1)
            attrs["sampai"] = date(tahun, bulan, monthrange(tahun, bulan)[1])
            return attrs
        dari, sampai = attrs.get("dari"), attrs.get("sampai")
        if dari or sampai:
            if not (dari and sampai):
                raise serializers.ValidationError(
                    "Isi tanggal awal dan akhir keduanya."
                )
            if dari > sampai:
                raise serializers.ValidationError(
                    {"sampai": "Tanggal akhir tidak boleh sebelum tanggal awal."}
                )
            return attrs
        attrs["tanggal"] = timezone.localdate()
        return attrs


def _cek_waktu(tanggal, status, masuk, pulang):
    galat = {}
    if tanggal > timezone.localdate():
        galat["tanggal"] = "Tanggal absensi tidak boleh di masa depan."
    if masuk and timezone.localtime(masuk).date() != tanggal:
        galat["masuk"] = "Jam masuk harus berada pada tanggal absensi."
    if pulang and not masuk:
        galat["pulang"] = "Jam pulang memerlukan jam masuk."
    elif masuk and pulang and pulang < masuk:
        galat["pulang"] = "Jam pulang tidak boleh lebih awal dari jam masuk."
    if status in (Attendance.Status.HADIR, Attendance.Status.TERLAMBAT) and not masuk:
        galat["masuk"] = "Jam masuk wajib untuk status hadir atau terlambat."
    if galat:
        raise serializers.ValidationError(galat)


class BuatAbsensiAdminSerializer(serializers.Serializer):
    karyawan_id = serializers.IntegerField(min_value=1)
    tanggal = serializers.DateField()
    status = serializers.ChoiceField(choices=Attendance.Status.choices)
    masuk = serializers.DateTimeField(required=False, allow_null=True)
    pulang = serializers.DateTimeField(required=False, allow_null=True)
    keterangan = serializers.CharField(required=False, allow_blank=True, max_length=255)

    def validate(self, attrs):
        _cek_waktu(
            attrs["tanggal"],
            attrs["status"],
            attrs.get("masuk"),
            attrs.get("pulang"),
        )
        return attrs


class KoreksiAbsensiSerializer(serializers.Serializer):
    tanggal = serializers.DateField(required=False)
    status = serializers.ChoiceField(choices=Attendance.Status.choices, required=False)
    masuk = serializers.DateTimeField(required=False, allow_null=True)
    pulang = serializers.DateTimeField(required=False, allow_null=True)
    keterangan = serializers.CharField(required=False, allow_blank=True, max_length=255)
    alasan = serializers.CharField(max_length=255)

    def validate_alasan(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Alasan koreksi wajib diisi.")
        return value

    def validate(self, attrs):
        # partial=True melonggarkan field required; alasan tetap wajib untuk koreksi.
        if not attrs.get("alasan"):
            raise serializers.ValidationError({"alasan": "Alasan koreksi wajib diisi."})
        inst = self.instance
        tanggal = attrs.get("tanggal", inst.date)
        status = attrs.get("status", inst.status)
        masuk = attrs["masuk"] if "masuk" in attrs else inst.check_in
        pulang = attrs["pulang"] if "pulang" in attrs else inst.check_out
        _cek_waktu(tanggal, status, masuk, pulang)
        return attrs


class RingkasanAbsensiSerializer(serializers.Serializer):
    tanggal = serializers.DateField()
    total_karyawan = serializers.IntegerField()
    hadir = serializers.IntegerField()
    terlambat = serializers.IntegerField()
    izin = serializers.IntegerField()
    sakit = serializers.IntegerField()
    belum_absen = serializers.IntegerField()


class FilterRekapAbsensiSerializer(serializers.Serializer):
    dari = serializers.DateField()
    sampai = serializers.DateField()
    karyawan_id = serializers.IntegerField(required=False, min_value=1)

    def validate(self, attrs):
        if attrs["dari"] > attrs["sampai"]:
            raise serializers.ValidationError(
                {"sampai": "Tanggal akhir tidak boleh sebelum tanggal awal."}
            )
        return attrs


class RekapAbsensiSerializer(serializers.Serializer):
    karyawan_id = serializers.IntegerField()
    nama = serializers.CharField()
    jabatan = serializers.CharField()
    hadir = serializers.IntegerField()
    terlambat = serializers.IntegerField()
    izin = serializers.IntegerField()
    sakit = serializers.IntegerField()
    total_hari = serializers.IntegerField()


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
    jumlah_transaksi = serializers.SerializerMethodField()
    penjualan_tunai = serializers.SerializerMethodField()
    penjualan_qris = serializers.SerializerMethodField()
    penjualan_transfer = serializers.SerializerMethodField()
    total_penjualan = serializers.SerializerMethodField()
    pengeluaran_kas = serializers.SerializerMethodField()
    kas_seharusnya = serializers.SerializerMethodField()
    selisih = serializers.SerializerMethodField()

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
            "jumlah_transaksi",
            "penjualan_tunai",
            "penjualan_qris",
            "penjualan_transfer",
            "total_penjualan",
            "pengeluaran_kas",
            "kas_seharusnya",
            "selisih",
        ]

    def _rekap(self, o) -> dict:
        data = getattr(o, "_rekap", None)
        if data is None:
            from . import selectors

            data = selectors.rekap_shift(o)
            o._rekap = data  # sembilan field rekap memakai hasil yang sama
        return data

    @extend_schema_field(serializers.IntegerField())
    def get_jumlah_transaksi(self, o) -> int:
        return self._rekap(o)["jumlah_transaksi"]

    @extend_schema_field(serializers.IntegerField())
    def get_penjualan_tunai(self, o) -> int:
        return self._rekap(o)["total_tunai"]

    @extend_schema_field(serializers.IntegerField())
    def get_penjualan_qris(self, o) -> int:
        return self._rekap(o)["total_qris"]

    @extend_schema_field(serializers.IntegerField())
    def get_penjualan_transfer(self, o) -> int:
        return self._rekap(o)["total_transfer"]

    @extend_schema_field(serializers.IntegerField())
    def get_total_penjualan(self, o) -> int:
        return self._rekap(o)["total_penjualan"]

    @extend_schema_field(serializers.IntegerField())
    def get_pengeluaran_kas(self, o) -> int:
        return self._rekap(o)["pengeluaran_kas"]

    @extend_schema_field(serializers.IntegerField())
    def get_kas_seharusnya(self, o) -> int:
        return self._rekap(o)["kas_seharusnya"]

    @extend_schema_field(serializers.IntegerField(allow_null=True))
    def get_selisih(self, o) -> int | None:
        return self._rekap(o)["selisih"]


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


# ---------------------------------------------------------------- transaksi POS

LABEL_METODE_POS = {
    Pesanan.Metode.TUNAI: "Tunai",
    Pesanan.Metode.QRIS: "QRIS",
    Pesanan.Metode.TRANSFER: "Transfer/Debit",
}


def _nama_kasir(pesanan) -> str:
    if not pesanan.kasir_id:
        return ""
    return pesanan.kasir.nama_lengkap or pesanan.kasir.email


class BarisTransaksiPosSerializer(serializers.Serializer):
    varian_id = serializers.IntegerField(min_value=1)
    jumlah = serializers.IntegerField(min_value=1, max_value=10_000)


class FilterProdukKasirSerializer(serializers.Serializer):
    q = serializers.CharField(required=False, allow_blank=True)
    kategori = serializers.SlugField(required=False)


class BuatTransaksiPosSerializer(serializers.Serializer):
    item = BarisTransaksiPosSerializer(many=True, allow_empty=False)
    metode_bayar = serializers.ChoiceField(
        choices=[
            Pesanan.Metode.TUNAI,
            Pesanan.Metode.QRIS,
            Pesanan.Metode.TRANSFER,
        ]
    )
    uang_diterima = serializers.IntegerField(
        min_value=0, max_value=MAKS_RUPIAH, required=False, allow_null=True
    )
    pelanggan_id = serializers.IntegerField(
        min_value=1, required=False, allow_null=True
    )

    def validate(self, attrs):
        if attrs["metode_bayar"] == Pesanan.Metode.TUNAI:
            if attrs.get("uang_diterima") is None:
                raise serializers.ValidationError(
                    {
                        "uang_diterima": "Uang diterima wajib diisi untuk pembayaran tunai."
                    }
                )
        else:
            attrs["uang_diterima"] = None
        return attrs


class FilterTransaksiPosSerializer(serializers.Serializer):
    q = serializers.CharField(required=False, allow_blank=True)
    dari = serializers.DateField(required=False)
    sampai = serializers.DateField(required=False)
    metode_bayar = serializers.ChoiceField(
        choices=[
            Pesanan.Metode.TUNAI,
            Pesanan.Metode.QRIS,
            Pesanan.Metode.TRANSFER,
        ],
        required=False,
        allow_blank=True,
    )

    def validate(self, attrs):
        dari, sampai = attrs.get("dari"), attrs.get("sampai")
        if dari and sampai and dari > sampai:
            raise serializers.ValidationError(
                {"sampai": "Tanggal akhir tidak boleh sebelum tanggal awal."}
            )
        return attrs


class ItemTransaksiPosSerializer(serializers.ModelSerializer):
    subtotal = serializers.IntegerField(read_only=True)

    class Meta:
        model = ItemPesanan
        fields = ["nama", "sku", "warna", "ukuran", "harga", "jumlah", "subtotal"]


class TransaksiPosSerializer(serializers.ModelSerializer):
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    metode_label = serializers.SerializerMethodField()
    kasir = serializers.SerializerMethodField()
    shift = serializers.SerializerMethodField()
    pelanggan = serializers.SerializerMethodField()
    item = ItemTransaksiPosSerializer(many=True, read_only=True)
    uang_diterima = serializers.IntegerField(
        source="cash_received", allow_null=True, read_only=True
    )
    kembalian = serializers.SerializerMethodField()

    class Meta:
        model = Pesanan
        fields = [
            "nomor",
            "channel",
            "status",
            "status_label",
            "dibuat",
            "dibayar_pada",
            "kasir",
            "shift",
            "pelanggan",
            "item",
            "subtotal",
            "diskon",
            "ongkir",
            "total",
            "metode_bayar",
            "metode_label",
            "uang_diterima",
            "kembalian",
        ]

    @extend_schema_field(serializers.CharField())
    def get_metode_label(self, o) -> str:
        return LABEL_METODE_POS.get(o.metode_bayar, o.metode_bayar)

    @extend_schema_field(
        serializers.DictField(child=serializers.CharField(), allow_null=True)
    )
    def get_kasir(self, o) -> dict | None:
        if not o.kasir_id:
            return None
        return {"id": o.kasir_id, "nama": _nama_kasir(o)}

    @extend_schema_field(
        serializers.DictField(child=serializers.CharField(), allow_null=True)
    )
    def get_shift(self, o) -> dict | None:
        if not o.shift_id:
            return None
        return {"id": o.shift_id, "pemegang": o.shift.holder_name}

    @extend_schema_field(
        serializers.DictField(child=serializers.CharField(), allow_null=True)
    )
    def get_pelanggan(self, o) -> dict | None:
        if not o.pelanggan_id:
            return None
        return {
            "id": o.pelanggan_id,
            "nama": o.pelanggan.nama,
            "telepon": o.pelanggan.telepon,
        }

    @extend_schema_field(serializers.IntegerField(allow_null=True))
    def get_kembalian(self, o) -> int | None:
        if o.cash_received is None:
            return None
        return o.cash_received - o.total


class TokoStrukSerializer(serializers.Serializer):
    nama_toko = serializers.CharField()
    alamat = serializers.CharField(allow_blank=True)
    kota = serializers.CharField(allow_blank=True)
    provinsi = serializers.CharField(allow_blank=True)
    telepon = serializers.CharField(allow_blank=True)
    email = serializers.CharField(allow_blank=True)


class StrukSerializer(serializers.Serializer):
    nomor = serializers.CharField()
    waktu = serializers.SerializerMethodField()
    toko = serializers.SerializerMethodField()
    kasir = serializers.SerializerMethodField()
    item = serializers.SerializerMethodField()
    subtotal = serializers.IntegerField()
    diskon = serializers.IntegerField()
    total = serializers.IntegerField()
    metode_bayar = serializers.CharField()
    metode_label = serializers.SerializerMethodField()
    uang_diterima = serializers.SerializerMethodField()
    kembalian = serializers.SerializerMethodField()

    @extend_schema_field(serializers.CharField())
    def get_waktu(self, o) -> str:
        return timezone.localtime(o.dibuat).isoformat()

    @extend_schema_field(TokoStrukSerializer)
    def get_toko(self, o) -> dict:
        from apps.store.models import StoreSettings

        toko = StoreSettings.objects.filter(pk=1).first()
        if toko is None:
            return {
                "nama_toko": settings.TOKO_NAMA,
                "alamat": settings.TOKO_ALAMAT,
                "kota": "",
                "provinsi": "",
                "telepon": settings.TOKO_TELEPON,
                "email": "",
            }
        return {
            "nama_toko": toko.nama_toko,
            "alamat": toko.alamat,
            "kota": toko.kota,
            "provinsi": toko.provinsi,
            "telepon": toko.telepon,
            "email": toko.email,
        }

    @extend_schema_field(serializers.CharField())
    def get_kasir(self, o) -> str:
        return _nama_kasir(o)

    @extend_schema_field(ItemTransaksiPosSerializer(many=True))
    def get_item(self, o) -> list[dict]:
        return ItemTransaksiPosSerializer(o.item.all(), many=True).data

    @extend_schema_field(serializers.CharField())
    def get_metode_label(self, o) -> str:
        return LABEL_METODE_POS.get(o.metode_bayar, o.metode_bayar)

    @extend_schema_field(serializers.IntegerField(allow_null=True))
    def get_uang_diterima(self, o) -> int | None:
        return o.cash_received

    @extend_schema_field(serializers.IntegerField(allow_null=True))
    def get_kembalian(self, o) -> int | None:
        if o.cash_received is None:
            return None
        return o.cash_received - o.total


class HalamanTransaksiPosSerializer(serializers.Serializer):
    count = serializers.IntegerField()
    next = serializers.CharField(allow_null=True)
    previous = serializers.CharField(allow_null=True)
    results = TransaksiPosSerializer(many=True)
