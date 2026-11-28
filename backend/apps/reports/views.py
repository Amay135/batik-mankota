import csv

from django.http import HttpResponse
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsAdmin

from . import selectors
from .serializers import (
    FilterNilaiStokSerializer,
    FilterPeriodeSerializer,
    FilterProdukTerlarisSerializer,
    FilterStokMenipisSerializer,
    HalamanNilaiStokSerializer,
    HalamanProdukTerlarisSerializer,
    HalamanStokMenipisSerializer,
    LaporanPenjualanSerializer,
    NilaiStokSerializer,
    ProdukTerlarisSerializer,
    RingkasanDasborSerializer,
    StokMenipisSerializer,
)


class RingkasanView(APIView):
    permission_classes = [IsAdmin]

    @extend_schema(responses=RingkasanDasborSerializer)
    def get(self, request):
        return Response(RingkasanDasborSerializer(selectors.ringkasan_admin()).data)


class LaporanPagination(PageNumberPagination):
    page_size = 25
    page_size_query_param = "per_halaman"
    max_page_size = 200


def _validated(serializer_class, request):
    data = serializer_class(data=request.query_params)
    data.is_valid(raise_exception=True)
    return data.validated_data


class PenjualanView(APIView):
    permission_classes = [IsAdmin]

    @extend_schema(
        parameters=[FilterPeriodeSerializer], responses=LaporanPenjualanSerializer
    )
    def get(self, request):
        p = _validated(FilterPeriodeSerializer, request)
        data = selectors.laporan_penjualan(
            periode=p["periode"], dari=p.get("dari"), sampai=p.get("sampai")
        )
        return Response(LaporanPenjualanSerializer(data).data)


class ProdukTerlarisView(APIView):
    permission_classes = [IsAdmin]

    @extend_schema(
        parameters=[FilterProdukTerlarisSerializer],
        responses=HalamanProdukTerlarisSerializer,
    )
    def get(self, request):
        p = _validated(FilterProdukTerlarisSerializer, request)
        baris, total_omzet = selectors.produk_terlaris(
            periode=p["periode"],
            dari=p.get("dari"),
            sampai=p.get("sampai"),
            kategori=p.get("kategori"),
            urut=p["urut"],
        )
        paginator = LaporanPagination()
        halaman = paginator.paginate_queryset(baris, request)
        data = selectors.lengkapi_produk_terlaris(halaman)
        for item in data:
            item["kontribusi_persen"] = (
                round(item["omzet"] * 100 / total_omzet) if total_omzet else 0
            )
        return paginator.get_paginated_response(
            ProdukTerlarisSerializer(data, many=True, context={"request": request}).data
        )


class NilaiStokView(APIView):
    permission_classes = [IsAdmin]

    @extend_schema(
        parameters=[FilterNilaiStokSerializer], responses=HalamanNilaiStokSerializer
    )
    def get(self, request):
        p = _validated(FilterNilaiStokSerializer, request)
        qs = selectors.nilai_stok(q=p.get("q", ""), kategori=p.get("kategori"))
        ringkasan = selectors.ringkasan_nilai_stok(qs)
        urutan = "-nilai_stok" if p["urut"] == "nilai" else "-stok_fisik"
        qs = qs.order_by(urutan, "variant_id")

        paginator = LaporanPagination()
        halaman = paginator.paginate_queryset(qs, request)
        response = paginator.get_paginated_response(
            NilaiStokSerializer(halaman, many=True).data
        )
        response.data["ringkasan"] = ringkasan
        return response


class StokMenipisView(APIView):
    permission_classes = [IsAdmin]

    @extend_schema(
        parameters=[FilterStokMenipisSerializer],
        responses=HalamanStokMenipisSerializer,
    )
    def get(self, request):
        p = _validated(FilterStokMenipisSerializer, request)
        qs = selectors.stok_menipis(status=p.get("status", ""), q=p.get("q", ""))
        paginator = LaporanPagination()
        halaman = paginator.paginate_queryset(qs, request)
        return paginator.get_paginated_response(
            StokMenipisSerializer(halaman, many=True).data
        )


# --- Ekspor CSV (read-only, mengikuti filter yang sama dengan API) ----------


def _aman(nilai):
    # Cegah CSV injection bila nama produk diawali karakter formula.
    teks = str(nilai)
    return "'" + teks if teks[:1] in ("=", "+", "-", "@") else teks


def _csv(nama, header, rows):
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="laporan-{nama}.csv"'
    response.write("﻿")  # Excel membaca UTF-8 dengan benar.
    writer = csv.writer(response)
    writer.writerow(header)
    for row in rows:
        writer.writerow([_aman(nilai) for nilai in row])
    return response


def _ekspor_penjualan(p):
    data = selectors.laporan_penjualan(
        periode=p["periode"], dari=p.get("dari"), sampai=p.get("sampai")
    )
    return _csv(
        "penjualan",
        ["Tanggal", "Omzet", "Jumlah Transaksi"],
        [
            (b["tanggal"].isoformat(), b["omzet"], b["jumlah_transaksi"])
            for b in data["grafik"]
        ],
    )


def _ekspor_produk_terlaris(p):
    baris, _ = selectors.produk_terlaris(
        periode=p["periode"],
        dari=p.get("dari"),
        sampai=p.get("sampai"),
        kategori=p.get("kategori"),
        urut=p["urut"],
    )
    rows = selectors.lengkapi_produk_terlaris(list(baris))
    return _csv(
        "produk-terlaris",
        ["Produk", "SKU", "Ukuran", "Warna", "Jumlah Terjual", "Omzet"],
        [
            (
                b["varian"].produk.nama,
                b["varian"].sku,
                b["varian"].ukuran,
                b["varian"].warna,
                b["jumlah_terjual"],
                b["omzet"],
            )
            for b in rows
        ],
    )


def _ekspor_nilai_stok(p):
    qs = selectors.nilai_stok(q=p.get("q", ""), kategori=p.get("kategori"))
    urutan = "-nilai_stok" if p["urut"] == "nilai" else "-stok_fisik"
    data = NilaiStokSerializer(qs.order_by(urutan, "variant_id"), many=True).data
    return _csv(
        "nilai-stok",
        [
            "Produk",
            "SKU",
            "Ukuran",
            "Warna",
            "Stok Fisik",
            "Reserved",
            "Tersedia",
            "Harga Modal",
            "Nilai Stok",
        ],
        [
            (
                b["produk"],
                b["sku"],
                b["ukuran"],
                b["warna"],
                b["stok_fisik"],
                b["stok_terpesan"],
                b["stok_tersedia"],
                b["harga_beli"],
                b["nilai_stok"],
            )
            for b in data
        ],
    )


def _ekspor_stok_menipis(p):
    qs = selectors.stok_menipis(status=p.get("status", ""), q=p.get("q", ""))
    data = StokMenipisSerializer(qs, many=True).data
    return _csv(
        "stok-menipis",
        [
            "Produk",
            "SKU",
            "Ukuran",
            "Warna",
            "Stok Fisik",
            "Reserved",
            "Tersedia",
            "Minimum",
            "Status",
        ],
        [
            (
                b["produk"],
                b["sku"],
                b["ukuran"],
                b["warna"],
                b["stok_fisik"],
                b["stok_terpesan"],
                b["stok_tersedia"],
                b["stok_minimum"],
                b["status"],
            )
            for b in data
        ],
    )


EKSPOR = {
    "penjualan": (FilterPeriodeSerializer, _ekspor_penjualan),
    "produk-terlaris": (FilterProdukTerlarisSerializer, _ekspor_produk_terlaris),
    "nilai-stok": (FilterNilaiStokSerializer, _ekspor_nilai_stok),
    "stok-menipis": (FilterStokMenipisSerializer, _ekspor_stok_menipis),
}


class EksporView(APIView):
    permission_classes = [IsAdmin]

    @extend_schema(responses={(200, "text/csv"): OpenApiTypes.STR})
    def get(self, request, nama):
        if nama not in EKSPOR:
            return Response(
                {"code": "LAPORAN_TIDAK_DIKENAL", "message": "Laporan tidak dikenal."},
                status=404,
            )
        serializer_class, pembuat = EKSPOR[nama]
        return pembuat(_validated(serializer_class, request))
