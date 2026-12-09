from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsAdmin
from apps.accounts.serializers import GalatSerializer
from apps.inventory.models import Stock

from . import selectors, services
from .models import PurchaseOrder
from .serializers import (
    BuatPengadaanSerializer,
    FilterPemasokSerializer,
    FilterPesananSerializer,
    HalamanPemasokSerializer,
    HalamanPenerimaanSerializer,
    HalamanPesananSerializer,
    PemasokSerializer,
    PenerimaanSerializer,
    PesananDetailSerializer,
    PesananRingkasSerializer,
    TerimaBarangSerializer,
    UbahPesananSerializer,
)


class PengadaanPagination(PageNumberPagination):
    page_size = 25
    page_size_query_param = "per_halaman"
    max_page_size = 200


def _galat(code: str, message: str, status_code: int) -> Response:
    return Response({"code": code, "message": message}, status=status_code)


def _validated(serializer_class, data):
    serializer = serializer_class(data=data)
    serializer.is_valid(raise_exception=True)
    return serializer.validated_data


def _items_masuk(validated) -> list[tuple[int, int, int]]:
    return [
        (item["varian"].pk, item["qty"], item["unit_cost"])
        for item in validated["items"]
    ]


class PemasokListView(APIView):
    permission_classes = [IsAdmin]

    @extend_schema(
        parameters=[FilterPemasokSerializer], responses=HalamanPemasokSerializer
    )
    def get(self, request):
        p = _validated(FilterPemasokSerializer, request.query_params)
        aktif = p.get("aktif")
        qs = selectors.daftar_pemasok(
            q=p.get("q", ""),
            aktif=None if aktif is None else aktif == "true",
        )
        paginator = PengadaanPagination()
        halaman = paginator.paginate_queryset(qs, request)
        return paginator.get_paginated_response(
            PemasokSerializer(halaman, many=True).data
        )

    @extend_schema(
        request=PemasokSerializer,
        responses={201: PemasokSerializer, 400: GalatSerializer},
    )
    def post(self, request):
        data = PemasokSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        data.save()
        return Response(data.data, status=status.HTTP_201_CREATED)


class PemasokDetailView(APIView):
    permission_classes = [IsAdmin]

    @extend_schema(responses=PemasokSerializer)
    def get(self, request, pk):
        pemasok = get_object_or_404(selectors.daftar_pemasok(), pk=pk)
        return Response(PemasokSerializer(pemasok).data)

    @extend_schema(request=PemasokSerializer, responses={200: PemasokSerializer})
    def patch(self, request, pk):
        pemasok = get_object_or_404(selectors.daftar_pemasok(), pk=pk)
        data = PemasokSerializer(pemasok, data=request.data, partial=True)
        data.is_valid(raise_exception=True)
        data.save()
        return Response(data.data)


class PesananListView(APIView):
    permission_classes = [IsAdmin]

    @extend_schema(
        parameters=[FilterPesananSerializer], responses=HalamanPesananSerializer
    )
    def get(self, request):
        p = _validated(FilterPesananSerializer, request.query_params)
        qs = selectors.daftar_pesanan(
            q=p.get("q", ""),
            status=p.get("status", ""),
            supplier_id=p.get("supplier"),
        )
        paginator = PengadaanPagination()
        halaman = paginator.paginate_queryset(qs, request)
        return paginator.get_paginated_response(
            PesananRingkasSerializer(halaman, many=True).data
        )

    @extend_schema(
        request=BuatPengadaanSerializer,
        responses={201: PesananDetailSerializer, 409: GalatSerializer},
    )
    def post(self, request):
        p = _validated(BuatPengadaanSerializer, request.data)
        try:
            pesanan = services.buat_pesanan(
                supplier=p["supplier"],
                tanggal=p.get("tanggal"),
                items=_items_masuk(p),
                catatan=p.get("catatan", ""),
                actor=request.user,
            )
        except services.PengadaanError as exc:
            return _galat(exc.code, exc.message, status.HTTP_409_CONFLICT)
        return Response(
            PesananDetailSerializer(selectors.detail_pesanan(pesanan.pk)).data,
            status=status.HTTP_201_CREATED,
        )


class PesananDetailView(APIView):
    permission_classes = [IsAdmin]

    @extend_schema(responses=PesananDetailSerializer)
    def get(self, request, pk):
        pesanan = get_object_or_404(selectors.daftar_pesanan(), pk=pk)
        return Response(
            PesananDetailSerializer(selectors.detail_pesanan(pesanan.pk)).data
        )

    @extend_schema(
        request=UbahPesananSerializer,
        responses={200: PesananDetailSerializer, 409: GalatSerializer},
    )
    def patch(self, request, pk):
        get_object_or_404(PurchaseOrder, pk=pk)
        p = _validated(UbahPesananSerializer, request.data)
        try:
            pesanan = services.ubah_pesanan(
                pk,
                supplier=p.get("supplier"),
                tanggal=p.get("tanggal"),
                catatan=p.get("catatan"),
                items=_items_masuk(p) if "items" in p else None,
                actor=request.user,
            )
        except services.PengadaanError as exc:
            return _galat(exc.code, exc.message, status.HTTP_409_CONFLICT)
        return Response(
            PesananDetailSerializer(selectors.detail_pesanan(pesanan.pk)).data
        )


class PesananAjukanView(APIView):
    permission_classes = [IsAdmin]

    @extend_schema(
        request=None,
        responses={200: PesananDetailSerializer, 409: GalatSerializer},
    )
    def post(self, request, pk):
        get_object_or_404(PurchaseOrder, pk=pk)
        try:
            pesanan = services.ajukan_pesanan(pk, actor=request.user)
        except services.PengadaanError as exc:
            return _galat(exc.code, exc.message, status.HTTP_409_CONFLICT)
        return Response(
            PesananDetailSerializer(selectors.detail_pesanan(pesanan.pk)).data
        )


class PesananBatalView(APIView):
    permission_classes = [IsAdmin]

    @extend_schema(
        request=None,
        responses={200: PesananDetailSerializer, 409: GalatSerializer},
    )
    def post(self, request, pk):
        get_object_or_404(PurchaseOrder, pk=pk)
        try:
            pesanan = services.batalkan_pesanan(pk, actor=request.user)
        except services.PengadaanError as exc:
            return _galat(exc.code, exc.message, status.HTTP_409_CONFLICT)
        return Response(
            PesananDetailSerializer(selectors.detail_pesanan(pesanan.pk)).data
        )


class PesananTutupView(APIView):
    permission_classes = [IsAdmin]

    @extend_schema(
        request=None,
        responses={200: PesananDetailSerializer, 409: GalatSerializer},
    )
    def post(self, request, pk):
        get_object_or_404(PurchaseOrder, pk=pk)
        try:
            pesanan = services.tutup_pesanan(pk, actor=request.user)
        except services.PengadaanError as exc:
            return _galat(exc.code, exc.message, status.HTTP_409_CONFLICT)
        return Response(
            PesananDetailSerializer(selectors.detail_pesanan(pesanan.pk)).data
        )


class PesananTerimaView(APIView):
    permission_classes = [IsAdmin]

    @extend_schema(
        request=TerimaBarangSerializer,
        responses={201: PenerimaanSerializer, 409: GalatSerializer},
    )
    def post(self, request, pk):
        get_object_or_404(PurchaseOrder, pk=pk)
        p = _validated(TerimaBarangSerializer, request.data)
        try:
            penerimaan = services.terima_barang(
                pk,
                [(item["item"], item["qty"]) for item in p["items"]],
                tanggal=p.get("tanggal"),
                catatan=p.get("catatan", ""),
                actor=request.user,
            )
        except services.PengadaanError as exc:
            return _galat(exc.code, exc.message, status.HTTP_409_CONFLICT)
        except Stock.DoesNotExist:
            return _galat(
                "STOCK_NOT_FOUND",
                "Stok varian tidak ditemukan.",
                status.HTTP_409_CONFLICT,
            )
        return Response(
            PenerimaanSerializer(penerimaan).data, status=status.HTTP_201_CREATED
        )


class PesananPenerimaanView(APIView):
    permission_classes = [IsAdmin]

    @extend_schema(responses=HalamanPenerimaanSerializer)
    def get(self, request, pk):
        get_object_or_404(PurchaseOrder, pk=pk)
        qs = selectors.riwayat_penerimaan(pk)
        paginator = PengadaanPagination()
        halaman = paginator.paginate_queryset(qs, request)
        return paginator.get_paginated_response(
            PenerimaanSerializer(halaman, many=True).data
        )
