import json

from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.db.models import Count, Exists, Max, Min, OuterRef, Prefetch, Q
from django.db.models.deletion import ProtectedError
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.generics import (
    ListAPIView,
    ListCreateAPIView,
    RetrieveAPIView,
    RetrieveUpdateAPIView,
    RetrieveUpdateDestroyAPIView,
)

from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import AllowAny
from rest_framework.renderers import JSONRenderer
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsAdmin, IsUser
from apps.accounts.serializers import GalatSerializer
from apps.accounts.services import client_ip
from apps.inventory.selectors import available_stocks

from . import services
from .barcode import barcode_svg, render_label_pdf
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
from .qr import qr_png, qr_svg
from .serializers import (
    AtributAdminSerializer,
    DaftarKategoriSerializer,
    DaftarMotifSerializer,
    FilterUlasanSerializer,
    FotoAdminSerializer,
    KategoriAdminSerializer,
    KategoriSerializer,
    LabelCetakSerializer,
    MotifAdminSerializer,
    MotifSerializer,
    PanduanUkuranAdminSerializer,
    ProdukAdminSerializer,
    ProdukDetailSerializer,
    ProdukDetailTamuSerializer,
    ProdukListSerializer,
    QrProdukSerializer,
    UlasanAdminSerializer,
    UlasanSerializer,
    UlasanTulisSerializer,
    UnggahFotoSerializer,
    VarianAdminSerializer,
)

CACHE_TAMU_DETIK = 60

URUTAN = {
    "populer": ("-terjual", "id"),
    "terbaru": ("-dibuat", "-id"),
    "harga-terendah": ("harga", "id"),
    "harga-tertinggi": ("-harga", "id"),
}


class KatalogPagination(PageNumberPagination):
    page_size = 6
    page_size_query_param = "per_halaman"
    max_page_size = 48

    def get_paginated_response(self, data):
        return Response(
            {
                "jumlah": self.page.paginator.count,
                "halaman": self.page.number,
                "per_halaman": self.page.paginator.per_page,
                "total_halaman": self.page.paginator.num_pages,
                "dari": self.page.start_index() if data else 0,
                "sampai": self.page.end_index() if data else 0,
                "hasil": data,
            }
        )

    def get_paginated_response_schema(self, schema):
        return {
            "type": "object",
            "required": [
                "jumlah",
                "halaman",
                "per_halaman",
                "total_halaman",
                "dari",
                "sampai",
                "hasil",
            ],
            "properties": {
                "jumlah": {"type": "integer"},
                "halaman": {"type": "integer"},
                "per_halaman": {"type": "integer"},
                "total_halaman": {"type": "integer"},
                "dari": {"type": "integer"},
                "sampai": {"type": "integer"},
                "hasil": schema,
            },
        }


def _kunci_cache_tamu(request):
    return f"katalog:{services.versi_katalog()}:{request.get_full_path()}"


def produk_aktif():
    return Produk.objects.filter(aktif=True)


class ProdukListView(ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = ProdukListSerializer
    pagination_class = KatalogPagination

    def get_queryset(self):
        p = self.request.query_params
        qs = produk_aktif().select_related("kategori", "motif").prefetch_related("foto")

        if kategori := p.get("kategori"):
            qs = qs.filter(kategori__slug=kategori)
        if motif := p.getlist("motif"):
            qs = qs.filter(motif__slug__in=motif)
        if p.get("unggulan") in ("1", "true"):
            qs = qs.filter(unggulan=True)
        if q := p.get("q", "").strip():
            qs = qs.filter(
                Q(nama__icontains=q)
                | Q(motif__slug__icontains=q.replace(" ", "-"))
                | Q(deskripsi__icontains=q)
            )
        if harga_min := p.get("harga_min"):
            if harga_min.isdigit():
                qs = qs.filter(harga__gte=int(harga_min))
        if harga_maks := p.get("harga_maks"):
            if harga_maks.isdigit():
                qs = qs.filter(harga__lte=int(harga_maks))
        if teknik := p.getlist("teknik"):
            qs = qs.filter(teknik__in=teknik)

        ukuran, warna = p.getlist("ukuran"), p.getlist("warna")
        if ukuran or warna:
            v = available_stocks(ukuran=ukuran, warna=warna).filter(
                variant__produk=OuterRef("pk"), variant__aktif=True
            )
            qs = qs.filter(Exists(v))

        return qs.order_by(*URUTAN.get(p.get("urut", "populer"), URUTAN["populer"]))

    def list(self, request, *args, **kwargs):
        kunci = None
        if not request.user.is_authenticated:
            kunci = _kunci_cache_tamu(request)
            if (tersimpan := cache.get(kunci)) is not None:
                return Response(tersimpan)

        resp = super().list(request, *args, **kwargs)
        semua = produk_aktif()
        harga = semua.aggregate(minimum=Min("harga"), maksimum=Max("harga"))
        resp.data["meta"] = {
            "total_produk": semua.count(),
            "total_perajin": semua.exclude(perajin="")
            .values("perajin")
            .distinct()
            .count(),
            "harga_min": harga["minimum"] or 0,
            "harga_maks": harga["maksimum"] or 0,
        }
        if kunci:
            cache.set(kunci, resp.data, CACHE_TAMU_DETIK)
        return resp


class KategoriListView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(responses=DaftarKategoriSerializer)
    def get(self, request):
        qs = Kategori.objects.annotate(
            jumlah=Count("produk", filter=Q(produk__aktif=True))
        ).order_by("urutan", "id")
        data = KategoriSerializer(qs, many=True).data
        return Response({"total": produk_aktif().count(), "kategori": data})


class MotifListView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(responses=DaftarMotifSerializer)
    def get(self, request):
        qs = Motif.objects.annotate(
            jumlah=Count("produk", filter=Q(produk__aktif=True))
        ).order_by("nama")
        data = MotifSerializer(qs, many=True).data
        return Response({"total": produk_aktif().count(), "motif": data})


class ProdukDetailView(RetrieveAPIView):
    permission_classes = [AllowAny]
    lookup_field = "slug"

    def get_serializer_class(self):
        if self.request.user and self.request.user.is_authenticated:
            return ProdukDetailSerializer
        return ProdukDetailTamuSerializer

    def get_queryset(self):
        return (
            produk_aktif()
            .select_related("kategori__panduan_ukuran", "motif")
            .prefetch_related(
                "foto",
                Prefetch(
                    "varian",
                    queryset=Varian.objects.filter(aktif=True).select_related("stock"),
                ),
                Prefetch(
                    "ulasan",
                    queryset=Ulasan.objects.filter(tampil=True).select_related("user"),
                ),
            )
        )

    def retrieve(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            return super().retrieve(request, *args, **kwargs)

        kunci = _kunci_cache_tamu(request)
        if (tersimpan := cache.get(kunci)) is not None:
            return Response(tersimpan)

        resp = super().retrieve(request, *args, **kwargs)
        cache.set(kunci, resp.data, CACHE_TAMU_DETIK)
        return resp


class QrLookupView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(responses={200: QrProdukSerializer, 404: GalatSerializer})
    def get(self, request, token):
        varian = (
            Varian.objects.filter(qr_token=token, aktif=True, produk__aktif=True)
            .select_related("produk")
            .first()
        )
        if varian is None:
            return Response(
                {
                    "code": "QR_TIDAK_DITEMUKAN",
                    "message": "QR tidak ditemukan atau produk sudah tidak tersedia.",
                },
                status=status.HTTP_404_NOT_FOUND,
            )
        return Response(QrProdukSerializer({"slug": varian.produk.slug}).data)


class UlasanTulisView(APIView):
    permission_classes = [IsUser]

    @extend_schema(request=UlasanTulisSerializer, responses={201: UlasanSerializer})
    def post(self, request, slug):
        produk = get_object_or_404(Produk, slug=slug, aktif=True)
        data = UlasanTulisSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        if not services.sudah_membeli(request.user, produk):
            return Response(
                {
                    "code": "BELUM_MEMBELI",
                    "message": "Ulasan hanya untuk pembeli produk ini.",
                },
                status=status.HTTP_403_FORBIDDEN,
            )
        try:
            with transaction.atomic():
                ulasan = Ulasan.objects.create(
                    produk=produk, user=request.user, **data.validated_data
                )
                services.perbarui_ringkasan_ulasan(produk)
        except IntegrityError:
            return Response(
                {
                    "code": "ULASAN_SUDAH_ADA",
                    "message": "Anda sudah mengulas produk ini.",
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(UlasanSerializer(ulasan).data, status=status.HTTP_201_CREATED)


class UlasanSendiriView(APIView):
    permission_classes = [IsUser]

    def _ambil(self, request, pk):
        return get_object_or_404(Ulasan, pk=pk, user=request.user)

    @extend_schema(request=UlasanTulisSerializer, responses=UlasanSerializer)
    def patch(self, request, pk):
        ulasan = self._ambil(request, pk)
        data = UlasanTulisSerializer(ulasan, data=request.data, partial=True)
        data.is_valid(raise_exception=True)
        with transaction.atomic():
            ulasan = data.save()
            services.perbarui_ringkasan_ulasan(ulasan.produk)
        return Response(UlasanSerializer(ulasan).data)

    @extend_schema(responses={204: None})
    def delete(self, request, pk):
        ulasan = self._ambil(request, pk)
        produk = ulasan.produk
        with transaction.atomic():
            ulasan.delete()
            services.perbarui_ringkasan_ulasan(produk)
        return Response(status=status.HTTP_204_NO_CONTENT)


# --- Pengelolaan (admin): /api/v1/katalog/kelola/ ---


def _masih_dipakai(pesan):
    return Response(
        {"code": "MASIH_DIPAKAI", "message": pesan}, status=status.HTTP_409_CONFLICT
    )


def _nama_bersih(nilai) -> str:
    return " ".join(str(nilai or "").split())


class KategoriAdminListCreateView(ListCreateAPIView):
    permission_classes = [IsAdmin]
    queryset = Kategori.objects.all()
    serializer_class = KategoriAdminSerializer

    def create(self, request, *args, **kwargs):
        """Nama yang sudah ada dikembalikan apa adanya agar tidak ada master ganda."""
        nama = _nama_bersih(request.data.get("nama"))
        if nama and (ada := Kategori.objects.filter(nama__iexact=nama).first()):
            return Response(self.get_serializer(ada).data)
        return super().create(request, *args, **kwargs)


class KategoriAdminDetailView(RetrieveUpdateDestroyAPIView):
    permission_classes = [IsAdmin]
    queryset = Kategori.objects.all()
    serializer_class = KategoriAdminSerializer

    def destroy(self, request, *args, **kwargs):
        try:
            return super().destroy(request, *args, **kwargs)
        except ProtectedError:
            return _masih_dipakai("Kategori masih dipakai produk.")


class MotifAdminListCreateView(ListCreateAPIView):
    permission_classes = [IsAdmin]
    queryset = Motif.objects.all()
    serializer_class = MotifAdminSerializer

    def create(self, request, *args, **kwargs):
        nama = _nama_bersih(request.data.get("nama"))
        if nama and (ada := Motif.objects.filter(nama__iexact=nama).first()):
            return Response(self.get_serializer(ada).data)
        return super().create(request, *args, **kwargs)


@extend_schema(
    parameters=[
        OpenApiParameter(
            name="jenis",
            type=str,
            enum=list(AtributProduk.Jenis.values),
            required=False,
            description="Filter atribut berdasarkan jenis.",
        )
    ]
)
class AtributAdminListCreateView(ListCreateAPIView):
    permission_classes = [IsAdmin]
    serializer_class = AtributAdminSerializer

    def get_queryset(self):
        qs = AtributProduk.objects.all()
        if jenis := self.request.query_params.get("jenis"):
            qs = qs.filter(jenis=jenis)
        return qs

    def create(self, request, *args, **kwargs):
        nama = _nama_bersih(request.data.get("nama"))
        jenis = request.data.get("jenis")
        if nama and jenis in AtributProduk.Jenis.values:
            ada = AtributProduk.objects.filter(jenis=jenis, nama__iexact=nama).first()
            if ada:
                return Response(self.get_serializer(ada).data)
        return super().create(request, *args, **kwargs)


class MotifAdminDetailView(RetrieveUpdateDestroyAPIView):
    permission_classes = [IsAdmin]
    queryset = Motif.objects.all()
    serializer_class = MotifAdminSerializer

    def destroy(self, request, *args, **kwargs):
        try:
            return super().destroy(request, *args, **kwargs)
        except ProtectedError:
            return _masih_dipakai("Motif masih dipakai produk.")


def _produk_admin():
    return Produk.objects.select_related("kategori", "motif").prefetch_related(
        Prefetch("varian", queryset=Varian.objects.select_related("stock")), "foto"
    )


def _baca_varian(nilai):
    """FormData mengirim `varian` sebagai string JSON; JSON body mengirim list."""
    if nilai in (None, ""):
        return []
    if isinstance(nilai, str):
        try:
            nilai = json.loads(nilai)
        except json.JSONDecodeError:
            raise ValidationError({"varian": ["Format varian tidak valid."]})
    if not isinstance(nilai, list):
        raise ValidationError({"varian": ["Varian harus berupa daftar."]})
    return nilai


class ProdukAdminListCreateView(ListCreateAPIView):
    permission_classes = [IsAdmin]
    queryset = _produk_admin()
    serializer_class = ProdukAdminSerializer

    def create(self, request, *args, **kwargs):
        """Create produk + varian + foto dalam satu request multipart.

        Request JSON biasa tetap dilayani seperti sebelumnya.
        """
        foto_files = request.FILES.getlist("foto")
        varian_rows = _baca_varian(request.data.get("varian"))
        if not foto_files and not varian_rows:
            return super().create(request, *args, **kwargs)

        if len(foto_files) > services.BATAS_FOTO_PRODUK:
            raise ValidationError(
                {"foto": [f"Maksimal {services.BATAS_FOTO_PRODUK} foto per produk."]}
            )

        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        tersimpan = []
        try:
            with transaction.atomic():
                produk = serializer.save()
                for i, row in enumerate(varian_rows, start=1):
                    data = VarianAdminSerializer(
                        data=row, context={"request": request, "produk": produk}
                    )
                    try:
                        data.is_valid(raise_exception=True)
                        data.save(produk=produk)
                    except ValidationError as galat:
                        pesan = "; ".join(
                            str(item)
                            for nilai in galat.detail.values()
                            for item in (nilai if isinstance(nilai, list) else [nilai])
                        )
                        raise ValidationError(
                            {"varian": [f"Varian {i}: {pesan}"]}
                        ) from galat
                for i, berkas in enumerate(foto_files):
                    tersimpan.append(
                        services.simpan_foto(
                            produk=produk,
                            berkas=berkas,
                            alt=produk.nama,
                            urutan=i,
                            kunci="foto",
                        )
                    )
        except Exception:
            # Transaksi DB sudah rollback, tetapi berkas yang sudah ditulis tidak.
            for foto in tersimpan:
                foto.gambar.delete(save=False)
            raise

        hasil = _produk_admin().get(pk=produk.pk)
        return Response(self.get_serializer(hasil).data, status=status.HTTP_201_CREATED)


class ProdukAdminDetailView(RetrieveUpdateDestroyAPIView):
    permission_classes = [IsAdmin]
    queryset = _produk_admin()
    serializer_class = ProdukAdminSerializer

    def perform_update(self, serializer):
        harga_lama = serializer.instance.harga
        produk = serializer.save()
        services.catat_perubahan_harga_produk(
            actor=self.request.user,
            produk=produk,
            harga_lama=harga_lama,
            ip=client_ip(self.request),
        )

    def perform_destroy(self, instance):
        # Nonaktifkan, jangan hapus: riwayat pesanan dan audit harus tetap utuh.
        instance.aktif = False
        instance.save(update_fields=["aktif"])


class VarianAdminListCreateView(ListCreateAPIView):
    permission_classes = [IsAdmin]
    serializer_class = VarianAdminSerializer

    def get_queryset(self):
        return (
            Varian.objects.filter(produk_id=self.kwargs["pk"])
            .select_related("stock")
            .order_by("id")
        )

    def get_serializer_context(self):
        return {
            **super().get_serializer_context(),
            "produk": get_object_or_404(Produk, pk=self.kwargs["pk"]),
        }

    def perform_create(self, serializer):
        serializer.save(produk=get_object_or_404(Produk, pk=self.kwargs["pk"]))


class VarianAdminDetailView(RetrieveUpdateDestroyAPIView):
    permission_classes = [IsAdmin]
    queryset = Varian.objects.select_related("produk", "stock")
    serializer_class = VarianAdminSerializer

    def perform_update(self, serializer):
        harga_lama = serializer.instance.harga_beli
        varian = serializer.save()
        services.catat_perubahan_harga_beli(
            actor=self.request.user,
            varian=varian,
            harga_lama=harga_lama,
            ip=client_ip(self.request),
        )

    def perform_destroy(self, instance):
        instance.aktif = False
        instance.save(update_fields=["aktif"])


class FotoAdminCreateView(APIView):
    permission_classes = [IsAdmin]

    @extend_schema(request=UnggahFotoSerializer, responses={201: FotoAdminSerializer})
    def post(self, request, pk):
        produk = get_object_or_404(Produk, pk=pk)
        if produk.foto.count() >= services.BATAS_FOTO_PRODUK:
            raise ValidationError(
                {"foto": [f"Maksimal {services.BATAS_FOTO_PRODUK} foto per produk."]}
            )
        data = UnggahFotoSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        foto = services.simpan_foto(
            produk=produk,
            berkas=data.validated_data["gambar"],
            jenis=data.validated_data["jenis"],
            alt=data.validated_data["alt"],
            urutan=data.validated_data["urutan"],
        )
        return Response(
            FotoAdminSerializer(foto, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )


class FotoAdminDetailView(RetrieveUpdateDestroyAPIView):
    permission_classes = [IsAdmin]
    queryset = FotoProduk.objects.select_related("produk")
    serializer_class = FotoAdminSerializer


class QrGambarView(APIView):
    permission_classes = [IsAdmin]

    def perform_content_negotiation(self, request, force=False):
        # ?format di sini memilih SVG/PNG, bukan format renderer DRF (yang hanya JSON).
        return (JSONRenderer(), "json")

    @extend_schema(
        responses={
            (200, "image/svg+xml"): OpenApiTypes.BINARY,
            (200, "image/png"): OpenApiTypes.BINARY,
            400: GalatSerializer,
            404: GalatSerializer,
        }
    )
    def get(self, request, pk):
        varian = get_object_or_404(Varian, pk=pk)
        gambar_format = request.query_params.get("format", "svg")
        if gambar_format == "svg":
            return HttpResponse(qr_svg(varian), content_type="image/svg+xml")
        if gambar_format == "png":
            return HttpResponse(qr_png(varian), content_type="image/png")
        return Response(
            {
                "code": "FORMAT_TIDAK_DIDUKUNG",
                "message": "Format gambar harus svg atau png.",
            },
            status=status.HTTP_400_BAD_REQUEST,
        )


class BarcodeGambarView(APIView):
    permission_classes = [IsAdmin]

    def perform_content_negotiation(self, request, force=False):
        # Endpoint ini hanya mengembalikan SVG, bukan renderer DRF (JSON).
        return (JSONRenderer(), "json")

    @extend_schema(
        responses={(200, "image/svg+xml"): OpenApiTypes.BINARY, 404: GalatSerializer}
    )
    def get(self, request, pk):
        varian = get_object_or_404(Varian.objects.exclude(barcode=""), pk=pk)
        return HttpResponse(barcode_svg(varian), content_type="image/svg+xml")


class LabelCetakView(APIView):
    permission_classes = [IsAdmin]

    def perform_content_negotiation(self, request, force=False):
        # Respons PDF dibuat HttpResponse langsung; negotiation DRF (JSON saja) akan menolak Accept: application/pdf.
        return (JSONRenderer(), "json")

    @extend_schema(
        request=LabelCetakSerializer,
        responses={
            (200, "application/pdf"): OpenApiTypes.BINARY,
            400: GalatSerializer,
        },
    )
    def post(self, request):
        data = LabelCetakSerializer(data=request.data)
        data.is_valid(raise_exception=True)

        items = [
            (item["id"], item["salinan"])
            for item in data.validated_data.get("varian", [])
        ]
        if produk := data.validated_data.get("produk"):
            items += [
                (varian, data.validated_data["salinan"])
                for varian in produk.varian.filter(aktif=True).order_by("id")
            ]

        pdf = render_label_pdf(ukuran=data.validated_data["ukuran"], items=items)
        response = HttpResponse(pdf, content_type="application/pdf")
        response["Content-Disposition"] = 'attachment; filename="label.pdf"'
        return response


class UlasanPagination(PageNumberPagination):
    page_size = 25
    page_size_query_param = "per_halaman"
    max_page_size = 200


@extend_schema(parameters=[FilterUlasanSerializer])
class UlasanAdminListView(ListAPIView):
    permission_classes = [IsAdmin]
    queryset = Ulasan.objects.select_related("produk", "user")
    serializer_class = UlasanAdminSerializer
    pagination_class = UlasanPagination

    def get_queryset(self):
        f = FilterUlasanSerializer(data=self.request.query_params)
        f.is_valid(raise_exception=True)
        p = f.validated_data
        qs = super().get_queryset()

        if q := p.get("q"):
            qs = qs.filter(
                Q(user__nama_lengkap__icontains=q)
                | Q(user__email__icontains=q)
                | Q(teks__icontains=q)
                | Q(produk__nama__icontains=q)
            )
        if produk := p.get("produk"):
            qs = qs.filter(produk__slug=produk)
        if rating := p.get("rating"):
            qs = qs.filter(rating=rating)
        if tampil := p.get("tampil"):
            qs = qs.filter(tampil=tampil == "true")
        return qs.order_by("-dibuat", "-id")


class UlasanAdminDetailView(RetrieveUpdateAPIView):
    permission_classes = [IsAdmin]
    queryset = Ulasan.objects.select_related("produk", "user")
    serializer_class = UlasanAdminSerializer

    def perform_update(self, serializer):
        tampil_lama = serializer.instance.tampil
        ulasan = serializer.save()
        if ulasan.tampil == tampil_lama:
            return
        services.catat_moderasi_ulasan(
            actor=self.request.user,
            ulasan=ulasan,
            before={"tampil": tampil_lama},
            ip=client_ip(self.request),
        )
        services.perbarui_ringkasan_ulasan(ulasan.produk)


class PanduanUkuranAdminListCreateView(ListCreateAPIView):
    permission_classes = [IsAdmin]
    queryset = PanduanUkuran.objects.select_related("kategori")
    serializer_class = PanduanUkuranAdminSerializer

    def perform_create(self, serializer):
        panduan = serializer.save()
        services.catat_panduan_ukuran(
            actor=self.request.user,
            entity_id=panduan.pk,
            after={"tabel": panduan.tabel},
            ip=client_ip(self.request),
        )


class PanduanUkuranAdminDetailView(RetrieveUpdateDestroyAPIView):
    permission_classes = [IsAdmin]
    queryset = PanduanUkuran.objects.select_related("kategori")
    serializer_class = PanduanUkuranAdminSerializer

    def perform_update(self, serializer):
        tabel_lama = serializer.instance.tabel
        panduan = serializer.save()
        services.catat_panduan_ukuran(
            actor=self.request.user,
            entity_id=panduan.pk,
            before={"tabel": tabel_lama},
            after={"tabel": panduan.tabel},
            ip=client_ip(self.request),
        )

    def perform_destroy(self, instance):
        services.catat_panduan_ukuran(
            actor=self.request.user,
            entity_id=instance.pk,
            before={"tabel": instance.tabel},
            ip=client_ip(self.request),
        )
        instance.delete()
