from django.conf import settings
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.crm.services import validasi_telepon

from . import services
from .models import HARI_OPERASIONAL, StoreSettings

HARI = [kode for kode, _ in HARI_OPERASIONAL]


def _logo_url(obj, request):
    if not obj.logo:
        return None
    return request.build_absolute_uri(obj.logo.url) if request else obj.logo.url


class PengirimanSerializer(serializers.Serializer):
    penyedia = serializers.CharField(read_only=True)
    kurir = serializers.ListField(child=serializers.CharField(), read_only=True)
    gratis_ongkir_min = serializers.IntegerField(read_only=True)


class MetodePembayaranSerializer(serializers.Serializer):
    kode = serializers.CharField(read_only=True)
    label = serializers.CharField(read_only=True)


class PengaturanPublikSerializer(serializers.Serializer):
    """Hanya data profil toko yang aman tampil publik (tanpa nilai admin)."""

    nama_toko = serializers.CharField()
    logo_url = serializers.CharField(allow_null=True)
    deskripsi = serializers.CharField(allow_blank=True)
    alamat = serializers.CharField(allow_blank=True)
    kota = serializers.CharField(allow_blank=True)
    provinsi = serializers.CharField(allow_blank=True)
    kode_pos = serializers.CharField(allow_blank=True)
    telepon = serializers.CharField(allow_blank=True)
    email = serializers.EmailField(allow_blank=True)
    jam_buka = serializers.TimeField(allow_null=True)
    jam_tutup = serializers.TimeField(allow_null=True)
    hari_operasional = serializers.ListField(
        child=serializers.ChoiceField(choices=HARI)
    )
    pengumuman = serializers.CharField(allow_blank=True)


class PengaturanSerializer(serializers.ModelSerializer):
    logo = serializers.ImageField(required=False, allow_null=True, write_only=True)
    logo_url = serializers.SerializerMethodField()
    hari_operasional = serializers.ListField(
        child=serializers.ChoiceField(choices=HARI), required=False, allow_empty=True
    )
    zona_waktu = serializers.SerializerMethodField()
    pengiriman = serializers.SerializerMethodField()
    pembayaran = serializers.SerializerMethodField()

    class Meta:
        model = StoreSettings
        fields = [
            "nama_toko",
            "logo",
            "logo_url",
            "deskripsi",
            "alamat",
            "kota",
            "provinsi",
            "kode_pos",
            "telepon",
            "email",
            "jam_buka",
            "jam_tutup",
            "hari_operasional",
            "pengumuman",
            "zona_waktu",
            "pengiriman",
            "pembayaran",
            "diperbarui",
        ]
        read_only_fields = ["diperbarui"]

    @extend_schema_field(serializers.CharField(allow_null=True))
    def get_logo_url(self, obj) -> str | None:
        return _logo_url(obj, self.context.get("request"))

    @extend_schema_field(serializers.CharField())
    def get_zona_waktu(self, obj) -> str:
        return settings.TIME_ZONE

    @extend_schema_field(PengirimanSerializer)
    def get_pengiriman(self, obj) -> dict:
        return services.info_pengiriman()

    @extend_schema_field(MetodePembayaranSerializer(many=True))
    def get_pembayaran(self, obj) -> list[dict]:
        return services.info_pembayaran()

    def validate_nama_toko(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Nama toko wajib diisi.")
        return value

    def validate_telepon(self, value):
        try:
            return validasi_telepon(value)
        except ValueError as exc:
            raise serializers.ValidationError(str(exc)) from exc

    def validate_hari_operasional(self, value):
        if len(set(value)) != len(value):
            raise serializers.ValidationError("Hari operasional tidak boleh duplikat.")
        return [kode for kode in HARI if kode in value]

    def validate(self, attrs):
        jam_buka = attrs.get(
            "jam_buka", self.instance.jam_buka if self.instance else None
        )
        jam_tutup = attrs.get(
            "jam_tutup", self.instance.jam_tutup if self.instance else None
        )
        if (jam_buka is None) != (jam_tutup is None):
            raise serializers.ValidationError(
                {"jam_buka": ["Isi jam buka dan jam tutup bersama."]}
            )
        if jam_buka and jam_tutup and jam_tutup <= jam_buka:
            raise serializers.ValidationError(
                {"jam_tutup": ["Jam tutup harus setelah jam buka."]}
            )
        return attrs
