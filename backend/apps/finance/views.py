from django.db.models import Sum
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsAdmin
from apps.accounts.serializers import GalatSerializer

from . import selectors, services
from .models import Expense
from .serializers import (
    BuatPengeluaranSerializer,
    FilterPengeluaranSerializer,
    HalamanPengeluaranSerializer,
    PengeluaranKeuanganSerializer,
    UbahPengeluaranSerializer,
)


class PengeluaranPagination(PageNumberPagination):
    page_size = 25
    page_size_query_param = "per_halaman"
    max_page_size = 200


def _galat(code: str, message: str, status_code: int) -> Response:
    return Response({"code": code, "message": message}, status=status_code)


def _validated(serializer_class, data):
    serializer = serializer_class(data=data)
    serializer.is_valid(raise_exception=True)
    return serializer.validated_data


class PengeluaranListView(APIView):
    permission_classes = [IsAdmin]

    @extend_schema(
        parameters=[FilterPengeluaranSerializer],
        responses=HalamanPengeluaranSerializer,
    )
    def get(self, request):
        p = _validated(FilterPengeluaranSerializer, request.query_params)
        qs = selectors.daftar_pengeluaran(
            q=p.get("q", ""),
            kategori=p.get("kategori", ""),
            status=p.get("status", ""),
            dari=p.get("dari"),
            sampai=p.get("sampai"),
        )
        total = qs.aggregate(total=Sum("nominal"))["total"] or 0
        paginator = PengeluaranPagination()
        halaman = paginator.paginate_queryset(qs, request)
        response = paginator.get_paginated_response(
            PengeluaranKeuanganSerializer(halaman, many=True).data
        )
        response.data["ringkasan"] = {"total_nominal": total}
        return response

    @extend_schema(
        request=BuatPengeluaranSerializer,
        responses={201: PengeluaranKeuanganSerializer, 409: GalatSerializer},
    )
    def post(self, request):
        p = _validated(BuatPengeluaranSerializer, request.data)
        try:
            pengeluaran = services.buat_pengeluaran(
                tanggal=p.get("tanggal"),
                kategori=p["kategori"],
                deskripsi=p["deskripsi"],
                nominal=p["nominal"],
                metode=p["metode"],
                catatan=p.get("catatan", ""),
                actor=request.user,
            )
        except services.KeuanganError as exc:
            return _galat(exc.code, exc.message, status.HTTP_409_CONFLICT)
        return Response(
            PengeluaranKeuanganSerializer(pengeluaran).data,
            status=status.HTTP_201_CREATED,
        )


class PengeluaranDetailView(APIView):
    permission_classes = [IsAdmin]

    @extend_schema(responses=PengeluaranKeuanganSerializer)
    def get(self, request, pk):
        get_object_or_404(Expense, pk=pk)
        return Response(
            PengeluaranKeuanganSerializer(
                Expense.objects.select_related("dibuat_oleh", "dikonfirmasi_oleh").get(
                    pk=pk
                )
            ).data
        )

    @extend_schema(
        request=UbahPengeluaranSerializer,
        responses={200: PengeluaranKeuanganSerializer},
    )
    def patch(self, request, pk):
        get_object_or_404(Expense, pk=pk)
        p = _validated(UbahPengeluaranSerializer, request.data)
        try:
            pengeluaran = services.ubah_pengeluaran(pk, data=p, actor=request.user)
        except services.KeuanganError as exc:
            return _galat(exc.code, exc.message, status.HTTP_409_CONFLICT)
        return Response(PengeluaranKeuanganSerializer(pengeluaran).data)

    @extend_schema(responses={204: None, 409: GalatSerializer})
    def delete(self, request, pk):
        get_object_or_404(Expense, pk=pk)
        try:
            services.hapus_pengeluaran(pk, actor=request.user)
        except services.KeuanganError as exc:
            return _galat(exc.code, exc.message, status.HTTP_409_CONFLICT)
        return Response(status=status.HTTP_204_NO_CONTENT)


class PengeluaranKonfirmasiView(APIView):
    permission_classes = [IsAdmin]

    @extend_schema(
        request=None,
        responses={200: PengeluaranKeuanganSerializer, 409: GalatSerializer},
    )
    def post(self, request, pk):
        get_object_or_404(Expense, pk=pk)
        try:
            pengeluaran = services.konfirmasi_pengeluaran(pk, actor=request.user)
        except services.KeuanganError as exc:
            return _galat(exc.code, exc.message, status.HTTP_409_CONFLICT)
        return Response(PengeluaranKeuanganSerializer(pengeluaran).data)
