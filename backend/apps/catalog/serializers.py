from django.db import IntegrityError, transaction
from django.db.models import F
from django.utils.html import strip_tags
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.accounts.permissions import admin_verified
from apps.inventory.selectors import available_for_variant

from . import services
from .barcode import BATAS_HALAMAN, UKURAN_LABEL
from .models import (
    AtributProduk,
    FotoProduk,
    Kategori,
    Motif,
    PanduanUkuran,
    Produk,
    Ulasan,
    Varian,
)

AMBANG_STOK_SEDIKIT = 5


def status_stok(stok):
    if stok < 1:
        return "Habis"
    return "Tinggal sedikit" if stok <= AMBANG_STOK_SEDIKIT else "Tersedia"


def boleh_stok_angka(request):
    """PRD 5.10: angka stok persis hanya untuk admin dengan 2FA dan kasir."""
    user = getattr(request, "user", None)
    if not user or not user.is_authenticated:
        return False
    if user.role == "kasir":
        return True
    return user.role == "admin" and admin_verified(request)


def url_foto(foto, request=None):
    """URL relatif: browser memintanya ke origin frontend, lalu Next mem-proxy /media."""
    if foto and foto.gambar:
        return foto.gambar.url
    return None


# Nama constraint/index eksplisit; jangan mencocokkan kata umum seperti "nama".
_NAMA_CONSTRAINT = (
    "produk_nama_ci_unik",
    "produk_slug_ci_unik",
    "catalog_produk_slug_key",
    "varian_sku_ci_unik",
    "catalog_varian_sku_key",
    "varian_unik",
)
_GALAT_CONSTRAINT_PRODUK = {
    "produk_nama_ci_unik": {"nama": ["Produk dengan nama ini sudah ada."]},
    "produk_slug_ci_unik": {"slug": ["Slug ini sudah digunakan produk lain."]},
    "catalog_produk_slug_key": {"slug": ["Slug ini sudah digunakan produk lain."]},
}
_GALAT_CONSTRAINT_VARIAN = {
    "varian_sku_ci_unik": {"sku": ["SKU sudah digunakan varian lain."]},
    "catalog_varian_sku_key": {"sku": ["SKU sudah digunakan varian lain."]},
    "varian_unik": {"ukuran": ["Kombinasi warna dan ukuran ini sudah ada."]},
}
# Retry generator hanya untuk bentrok SKU, bukan constraint lain.
_CONSTRAINT_SKU = {"varian_sku_ci_unik", "catalog_varian_sku_key"}


def _nama_constraint(err) -> str:
    """Nama constraint dari psycopg bila ada, atau nama eksplisit di pesan error."""
    nama = getattr(getattr(err, "diag", None), "constraint_name", None)
    if nama:
        return nama
    teks = str(err)
    return next((nama for nama in _NAMA_CONSTRAINT if nama in teks), "")


def _pesan_constraint(err, peta):
    return peta.get(_nama_constraint(err))


class KategoriSerializer(serializers.ModelSerializer):
    jumlah = serializers.IntegerField(read_only=True)

    class Meta:
        model = Kategori
        fields = ["slug", "nama", "label_pendek", "jumlah"]


class DaftarKategoriSerializer(serializers.Serializer):
    total = serializers.IntegerField()
    kategori = KategoriSerializer(many=True)


class MotifSerializer(serializers.ModelSerializer):
    jumlah = serializers.IntegerField(read_only=True)

    class Meta:
        model = Motif
        fields = ["slug", "nama", "jumlah"]


class DaftarMotifSerializer(serializers.Serializer):
    total = serializers.IntegerField()
    motif = MotifSerializer(many=True)


class ProdukListSerializer(serializers.ModelSerializer):
    kategori = serializers.SerializerMethodField()
    motif = serializers.SlugRelatedField(slug_field="slug", read_only=True)
    teknik_label = serializers.CharField(read_only=True)
    label = serializers.CharField(read_only=True)
    deskripsi_singkat = serializers.SerializerMethodField()
    foto_utama = serializers.SerializerMethodField()

    class Meta:
        model = Produk
        fields = [
            "id",
            "slug",
            "nama",
            "kategori",
            "teknik",
            "teknik_label",
            "label",
            "deskripsi_singkat",
            "harga",
            "unggulan",
            "motif",
            "bentuk",
            "warna_utama",
            "foto_utama",
        ]

    def get_kategori(self, obj):
        return {
            "slug": obj.kategori.slug,
            "nama": obj.kategori.nama,
            "label_pendek": obj.kategori.label_pendek,
        }

    def get_deskripsi_singkat(self, obj) -> str:
        teks = obj.deskripsi.strip()
        return f"{teks[:120].rstrip()}…" if len(teks) > 120 else teks

    def get_foto_utama(self, obj):
        fotos = list(obj.foto.all())
        return url_foto(fotos[0], self.context.get("request")) if fotos else None


class VarianSerializer(serializers.ModelSerializer):
    stok = serializers.SerializerMethodField()
    status_stok = serializers.SerializerMethodField()

    class Meta:
        model = Varian
        fields = ["id", "warna", "ukuran", "sku", "stok", "status_stok"]

    @extend_schema_field({"type": "integer"})
    def get_stok(self, obj):
        return available_for_variant(obj)

    def get_status_stok(self, obj):
        return status_stok(available_for_variant(obj))

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data.pop(
            "status_stok" if boleh_stok_angka(self.context.get("request")) else "stok"
        )
        return data


class FotoSerializer(serializers.ModelSerializer):
    url = serializers.SerializerMethodField()

    class Meta:
        model = FotoProduk
        fields = ["jenis", "url"]

    def get_url(self, obj):
        return url_foto(obj, self.context.get("request"))


class UlasanTulisSerializer(serializers.ModelSerializer):
    rating = serializers.IntegerField(min_value=1, max_value=5)

    class Meta:
        model = Ulasan
        fields = ["rating", "teks"]

    def validate_teks(self, value) -> str:
        return strip_tags(value).strip()


class UlasanSerializer(serializers.ModelSerializer):
    nama = serializers.SerializerMethodField()

    class Meta:
        model = Ulasan
        fields = ["id", "nama", "rating", "teks", "dibuat"]

    def get_nama(self, obj) -> str:
        return obj.user.nama_lengkap or "Pelanggan"


class FilterUlasanSerializer(serializers.Serializer):
    q = serializers.CharField(required=False, allow_blank=True)
    produk = serializers.SlugField(required=False)
    rating = serializers.ChoiceField(choices=(1, 2, 3, 4, 5), required=False)
    tampil = serializers.ChoiceField(choices=("true", "false"), required=False)


class UlasanAdminSerializer(serializers.ModelSerializer):
    produk = serializers.SlugRelatedField(slug_field="slug", read_only=True)
    nama_produk = serializers.CharField(source="produk.nama", read_only=True)
    pengguna = serializers.EmailField(source="user.email", read_only=True)
    nama_pengguna = serializers.SerializerMethodField()

    class Meta:
        model = Ulasan
        fields = [
            "id",
            "produk",
            "nama_produk",
            "pengguna",
            "nama_pengguna",
            "rating",
            "teks",
            "tampil",
            "dibuat",
            "diperbarui",
        ]
        read_only_fields = [
            "produk",
            "nama_produk",
            "pengguna",
            "nama_pengguna",
            "rating",
            "teks",
            "dibuat",
            "diperbarui",
        ]

    def get_nama_pengguna(self, obj) -> str:
        return obj.user.nama_lengkap or "Pelanggan"


class PanduanUkuranAdminSerializer(serializers.ModelSerializer):
    class Meta:
        model = PanduanUkuran
        fields = ["id", "kategori", "tabel", "diperbarui"]
        read_only_fields = ["diperbarui"]

    def validate_tabel(self, value):
        if not isinstance(value, list) or not 2 <= len(value) <= 20:
            raise serializers.ValidationError("Tabel harus berisi 2 sampai 20 baris.")
        if not isinstance(value[0], list) or not 2 <= len(value[0]) <= 10:
            raise serializers.ValidationError("Tabel harus berisi 2 sampai 10 kolom.")
        lebar = len(value[0])
        for baris in value:
            if not isinstance(baris, list) or len(baris) != lebar:
                raise serializers.ValidationError("Semua baris harus sama panjang.")
            if any(not isinstance(sel, str) or len(sel) > 20 for sel in baris):
                raise serializers.ValidationError(
                    "Setiap sel harus teks maksimal 20 karakter."
                )
        return value


class QrProdukSerializer(serializers.Serializer):
    slug = serializers.SlugField()


class ProdukDetailSerializer(ProdukListSerializer):
    varian = VarianSerializer(many=True, read_only=True)
    foto = FotoSerializer(many=True, read_only=True)
    tersedia = serializers.SerializerMethodField()
    terkait = serializers.SerializerMethodField()
    ulasan = serializers.SerializerMethodField()
    panduan_ukuran = serializers.SerializerMethodField()

    class Meta(ProdukListSerializer.Meta):
        fields = [
            *ProdukListSerializer.Meta.fields,
            "deskripsi",
            "bahan_detail",
            "perawatan",
            "koleksi",
            "perajin",
            "cerita_judul",
            "cerita_isi",
            "rating",
            "jumlah_ulasan",
            "terjual",
            "varian",
            "foto",
            "tersedia",
            "terkait",
            "ulasan",
            "panduan_ukuran",
        ]

    @extend_schema_field(UlasanSerializer(many=True))
    def get_ulasan(self, obj):
        return UlasanSerializer(obj.ulasan.all(), many=True).data

    @extend_schema_field(
        {
            "type": "array",
            "nullable": True,
            "items": {"type": "array", "items": {"type": "string"}},
        }
    )
    def get_panduan_ukuran(self, obj):
        panduan = getattr(obj.kategori, "panduan_ukuran", None)
        return panduan.tabel if panduan else None

    def get_tersedia(self, obj):
        return any(available_for_variant(v) > 0 for v in obj.varian.all())

    def get_terkait(self, obj):
        qs = (
            Produk.objects.filter(aktif=True)
            .exclude(pk=obj.pk)
            .select_related("kategori", "motif")
            .prefetch_related("foto")
            .order_by("-terjual", "id")[:4]
        )
        return ProdukListSerializer(qs, many=True, context=self.context).data


class ProdukDetailTamuSerializer(ProdukListSerializer):
    foto = FotoSerializer(many=True, read_only=True)

    class Meta(ProdukListSerializer.Meta):
        fields = [
            *ProdukListSerializer.Meta.fields,
            "deskripsi",
            "foto",
        ]


# --- Serializer admin: hanya dipakai endpoint IsAdmin, boleh memuat harga_beli. ---


class _MasterAdminSerializer(serializers.ModelSerializer):
    """Nama dirapikan dan slug dinormalisasi agar duplikat huruf besar/kecil tertangkap."""

    slug = serializers.SlugField(validators=[])

    def validate_nama(self, value):
        return " ".join(value.split())

    def validate_slug(self, value):
        value = value.strip().lower()
        model = self.Meta.model
        qs = model.objects.filter(slug__iexact=value)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("Slug ini sudah digunakan.")
        return value


class KategoriAdminSerializer(_MasterAdminSerializer):
    class Meta:
        model = Kategori
        fields = ["id", "nama", "slug", "label_pendek", "urutan"]


class MotifAdminSerializer(_MasterAdminSerializer):
    class Meta:
        model = Motif
        fields = ["id", "nama", "slug", "deskripsi"]


class AtributAdminSerializer(serializers.ModelSerializer):
    # Kosong = slug dibuat dari nama; klien cukup mengirim jenis + nama.
    slug = serializers.SlugField(
        max_length=60, required=False, allow_blank=True, validators=[]
    )

    class Meta:
        model = AtributProduk
        fields = ["id", "jenis", "nama", "slug", "urutan", "aktif"]
        # Unik (jenis, slug) dicek di validate(); validator otomatis menuntut slug.
        validators = []

    def validate_nama(self, value):
        return " ".join(value.split())

    def validate(self, attrs):
        jenis = attrs.get("jenis", getattr(self.instance, "jenis", None))
        nama = attrs.get("nama", getattr(self.instance, "nama", ""))
        slug = (attrs.get("slug") or "").strip().lower()
        qs = AtributProduk.objects.filter(jenis=jenis)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if not slug:
            slug = services.slug_unik(nama, qs, max_length=60)
        elif qs.filter(slug__iexact=slug).exists():
            raise serializers.ValidationError({"slug": "Slug ini sudah digunakan."})
        attrs["slug"] = slug
        return attrs


class FotoAdminSerializer(serializers.ModelSerializer):
    url = serializers.SerializerMethodField()
    # Foto urutan terkecil = foto utama. `utama` memindahkannya ke depan.
    utama = serializers.BooleanField(write_only=True, required=False)

    class Meta:
        model = FotoProduk
        fields = ["id", "jenis", "alt", "urutan", "url", "utama"]
        read_only_fields = ["id", "url"]

    def get_url(self, obj) -> str | None:
        return url_foto(obj, self.context.get("request"))

    def update(self, instance, validated_data):
        if validated_data.pop("utama", False):
            pertama = (
                FotoProduk.objects.filter(produk_id=instance.produk_id)
                .order_by("urutan", "id")
                .first()
            )
            if pertama is None or pertama.pk != instance.pk:
                FotoProduk.objects.filter(produk_id=instance.produk_id).exclude(
                    pk=instance.pk
                ).update(urutan=F("urutan") + 1)
                instance.urutan = 0
        return super().update(instance, validated_data)


class VarianAdminSerializer(serializers.ModelSerializer):
    stok = serializers.SerializerMethodField()
    status_stok = serializers.SerializerMethodField()
    # String kosong saat create = SKU dibuat otomatis oleh service.
    sku = serializers.CharField(max_length=40, allow_blank=True)

    class Meta:
        model = Varian
        # stok hanya dibaca: perubahan stok wajib lewat apps/inventory/services.py.
        fields = [
            "id",
            "produk",
            "warna",
            "ukuran",
            "sku",
            "harga_beli",
            "qr_token",
            "barcode",
            "aktif",
            "stok",
            "status_stok",
        ]
        read_only_fields = ["produk", "qr_token", "barcode"]

    @extend_schema_field({"type": "integer", "readOnly": True})
    def get_stok(self, obj) -> int:
        return available_for_variant(obj)

    def get_status_stok(self, obj) -> str:
        return status_stok(available_for_variant(obj))

    def validate(self, attrs):
        produk = (
            attrs.get("produk")
            or self.context.get("produk")
            or getattr(self.instance, "produk", None)
        )
        warna = attrs.get("warna", getattr(self.instance, "warna", None))
        ukuran = attrs.get("ukuran", getattr(self.instance, "ukuran", None))
        if produk and warna and ukuran:
            qs = Varian.objects.filter(produk=produk, warna=warna, ukuran=ukuran)
            if self.instance:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                raise serializers.ValidationError(
                    {"ukuran": "Kombinasi warna dan ukuran ini sudah ada."}
                )

        if "sku" in attrs:
            sku = services.normalisasi_sku(attrs["sku"])
            if not sku:
                # SKU lama tidak boleh berubah hanya karena form edit dikosongkan.
                attrs.pop("sku")
            else:
                qs = Varian.objects.filter(sku__iexact=sku)
                if self.instance:
                    qs = qs.exclude(pk=self.instance.pk)
                if qs.exists():
                    raise serializers.ValidationError(
                        {"sku": "SKU sudah digunakan varian lain."}
                    )
                attrs["sku"] = sku
        return attrs

    def create(self, validated_data):
        produk = validated_data.pop("produk", None) or self.context.get("produk")
        sku = validated_data.pop("sku", "")
        if not sku:
            for _ in range(5):
                kandidat = services.buat_sku(
                    produk, validated_data["warna"], validated_data["ukuran"]
                )
                try:
                    # Savepoint: race SKU antar request tidak merusak transaksi luar.
                    with transaction.atomic():
                        return Varian.objects.create(
                            produk=produk, sku=kandidat, **validated_data
                        )
                except IntegrityError as err:
                    nama = _nama_constraint(err)
                    # Kombinasi varian bentrok bukan urusan SKU; jangan di-retry.
                    if nama == "varian_unik":
                        raise serializers.ValidationError(
                            _GALAT_CONSTRAINT_VARIAN[nama]
                        ) from err
                    if nama not in _CONSTRAINT_SKU:
                        raise
                    continue
            raise serializers.ValidationError(
                {"sku": ["Gagal membuat SKU unik. Isi SKU manual."]}
            )
        try:
            with transaction.atomic():
                return Varian.objects.create(produk=produk, sku=sku, **validated_data)
        except IntegrityError as err:
            pesan = _pesan_constraint(err, _GALAT_CONSTRAINT_VARIAN)
            if pesan is None:
                raise
            raise serializers.ValidationError(pesan) from err

    def update(self, instance, validated_data):
        try:
            with transaction.atomic():
                return super().update(instance, validated_data)
        except IntegrityError as err:
            pesan = _pesan_constraint(err, _GALAT_CONSTRAINT_VARIAN)
            if pesan is None:
                raise
            raise serializers.ValidationError(pesan) from err


class ProdukAdminSerializer(serializers.ModelSerializer):
    motif = serializers.SlugRelatedField(
        slug_field="slug", queryset=Motif.objects.all(), required=False, allow_null=True
    )
    # Teknik/warna utama menerima nilai dari master AtributProduk, bukan hanya pilihan bawaan.
    teknik = serializers.CharField(max_length=40, required=False, allow_blank=True)
    warna_utama = serializers.CharField(max_length=40)
    # Kosong saat create = slug dibuat dari nama; kosong saat update = slug lama dipertahankan.
    slug = serializers.SlugField(
        max_length=160, required=False, allow_blank=True, validators=[]
    )
    varian = VarianAdminSerializer(many=True, read_only=True)
    foto = FotoAdminSerializer(many=True, read_only=True)

    def validate_nama(self, value):
        value = " ".join(value.split())
        qs = Produk.objects.filter(nama__iexact=value)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError(
                "Produk dengan nama ini sudah ada. Periksa daftar produk sebelum menambah."
            )
        return value

    def validate_slug(self, value):
        value = value.strip().lower()
        if not value:
            return ""
        qs = Produk.objects.filter(slug__iexact=value)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("Slug ini sudah digunakan produk lain.")
        return value

    def validate(self, attrs):
        jenis = attrs.get("jenis", getattr(self.instance, "jenis", Produk.Jenis.BATIK))
        motif = attrs.get("motif", getattr(self.instance, "motif", None))
        teknik = attrs.get("teknik", getattr(self.instance, "teknik", ""))
        if jenis == Produk.Jenis.NON_BATIK:
            # Non-batik tidak menyimpan motif/teknik batik, walau dikirim klien.
            attrs["motif"] = None
            attrs["teknik"] = ""
        elif not motif:
            raise serializers.ValidationError(
                {"motif": ["Motif wajib untuk produk batik."]}
            )
        elif not teknik:
            raise serializers.ValidationError(
                {"teknik": ["Teknik wajib untuk produk batik."]}
            )
        return attrs

    def create(self, validated_data):
        if not validated_data.get("slug"):
            validated_data["slug"] = services.slug_unik(
                validated_data["nama"], Produk.objects, max_length=160
            )
        try:
            with transaction.atomic():
                return super().create(validated_data)
        except IntegrityError as err:
            pesan = _pesan_constraint(err, _GALAT_CONSTRAINT_PRODUK)
            if pesan is None:
                raise
            raise serializers.ValidationError(pesan) from err

    def update(self, instance, validated_data):
        # Form edit boleh mengosongkan slug: pertahankan slug lama, jangan rusak URL publik.
        if "slug" in validated_data and not validated_data["slug"]:
            validated_data.pop("slug")
        try:
            with transaction.atomic():
                return super().update(instance, validated_data)
        except IntegrityError as err:
            pesan = _pesan_constraint(err, _GALAT_CONSTRAINT_PRODUK)
            if pesan is None:
                raise
            raise serializers.ValidationError(pesan) from err

    class Meta:
        model = Produk
        fields = [
            "id",
            "nama",
            "slug",
            "kategori",
            "jenis",
            "teknik",
            "motif",
            "bentuk",
            "warna_utama",
            "koleksi",
            "perajin",
            "deskripsi",
            "bahan_detail",
            "perawatan",
            "cerita_judul",
            "cerita_isi",
            "harga",
            "berat_gram",
            "rating",
            "jumlah_ulasan",
            "terjual",
            "unggulan",
            "aktif",
            "dibuat",
            "varian",
            "foto",
        ]
        read_only_fields = ["rating", "jumlah_ulasan", "terjual", "dibuat"]


class LabelItemSerializer(serializers.Serializer):
    # Varian nonaktif tidak boleh dicetak ulang labelnya.
    id = serializers.PrimaryKeyRelatedField(queryset=Varian.objects.filter(aktif=True))
    salinan = serializers.IntegerField(min_value=1, max_value=100, default=1)


class LabelCetakSerializer(serializers.Serializer):
    ukuran = serializers.ChoiceField(choices=list(UKURAN_LABEL), default="40x30")
    varian = LabelItemSerializer(many=True, required=False)
    produk = serializers.PrimaryKeyRelatedField(
        queryset=Produk.objects.all(), required=False
    )
    salinan = serializers.IntegerField(min_value=1, max_value=100, default=1)

    def validate(self, attrs):
        if not attrs.get("varian") and not attrs.get("produk"):
            raise serializers.ValidationError(
                {"varian": ["Pilih varian atau produk yang akan dicetak."]}
            )
        total = sum(item["salinan"] for item in attrs.get("varian", []))
        if produk := attrs.get("produk"):
            jumlah = produk.varian.filter(aktif=True).count()
            if jumlah == 0:
                raise serializers.ValidationError(
                    {"varian": ["Produk tidak punya varian aktif."]}
                )
            total += jumlah * attrs["salinan"]
        if total < 1:
            raise serializers.ValidationError(
                {"varian": ["Tidak ada varian yang dapat dicetak."]}
            )
        if total > BATAS_HALAMAN:
            raise serializers.ValidationError(
                {"varian": [f"Maksimal {BATAS_HALAMAN} label per cetak."]}
            )
        return attrs


class UnggahFotoSerializer(serializers.Serializer):
    gambar = serializers.ImageField()
    jenis = serializers.ChoiceField(
        choices=FotoProduk.Jenis.choices, default=FotoProduk.Jenis.DEPAN
    )
    alt = serializers.CharField(max_length=160, allow_blank=True, default="")
    urutan = serializers.IntegerField(min_value=0, default=0)
