import csv

from django.db.models import Sum
from django.http import HttpResponse
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsAdmin
from apps.procurement.selectors import nilai_pesanan

from . import selectors
from .serializers import (
    BarisPengadaanSerializer,
    BarisPengeluaranSerializer,
    BarisSupplierSerializer,
    FilterKeuanganSerializer,
    FilterLaporanPengadaanSerializer,
    FilterLaporanPengeluaranSerializer,
    FilterLaporanSupplierSerializer,
    FilterNilaiStokSerializer,
    FilterPeriodeSerializer,
    FilterProdukTerlarisSerializer,
    FilterStokMenipisSerializer,
    HalamanNilaiStokSerializer,
    HalamanPengadaanSerializer,
    HalamanPengeluaranLaporanSerializer,
    HalamanProdukTerlarisSerializer,
    HalamanStokMenipisSerializer,
    HalamanSupplierSerializer,
    LaporanPenjualanSerializer,
    NilaiStokSerializer,
    ProdukTerlarisSerializer,
    RingkasanDasborSerializer,
    RingkasanKeuanganSerializer,
    RingkasanPengeluaranLaporanSerializer,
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


# --- Laporan pengadaan & keuangan (tahap 7) --------------------------------


class PengadaanView(APIView):
    permission_classes = [IsAdmin]

    @extend_schema(
        parameters=[FilterLaporanPengadaanSerializer],
        responses=HalamanPengadaanSerializer,
    )
    def get(self, request):
        p = _validated(FilterLaporanPengadaanSerializer, request)
        qs = selectors.laporan_pengadaan(
            periode=p["periode"],
            dari=p.get("dari"),
            sampai=p.get("sampai"),
            status=p.get("status", ""),
            supplier_id=p.get("supplier"),
            q=p.get("q", ""),
        )
        paginator = LaporanPagination()
        halaman = paginator.paginate_queryset(qs, request)
        return paginator.get_paginated_response(
            BarisPengadaanSerializer(halaman, many=True).data
        )


class SupplierView(APIView):
    permission_classes = [IsAdmin]

    @extend_schema(
        parameters=[FilterLaporanSupplierSerializer],
        responses=HalamanSupplierSerializer,
    )
    def get(self, request):
        p = _validated(FilterLaporanSupplierSerializer, request)
        qs = selectors.laporan_supplier(
            periode=p["periode"],
            dari=p.get("dari"),
            sampai=p.get("sampai"),
            q=p.get("q", ""),
        )
        paginator = LaporanPagination()
        halaman = paginator.paginate_queryset(qs, request)
        return paginator.get_paginated_response(
            BarisSupplierSerializer(halaman, many=True).data
        )


class PengeluaranView(APIView):
    permission_classes = [IsAdmin]

    @extend_schema(
        parameters=[FilterLaporanPengeluaranSerializer],
        responses=HalamanPengeluaranLaporanSerializer,
    )
    def get(self, request):
        p = _validated(FilterLaporanPengeluaranSerializer, request)
        qs = selectors.laporan_pengeluaran(
            periode=p["periode"],
            dari=p.get("dari"),
            sampai=p.get("sampai"),
            kategori=p.get("kategori", ""),
            q=p.get("q", ""),
        )
        total = qs.aggregate(total=Sum("nominal"))["total"] or 0
        paginator = LaporanPagination()
        halaman = paginator.paginate_queryset(qs, request)
        response = paginator.get_paginated_response(
            BarisPengeluaranSerializer(halaman, many=True).data
        )
        response.data["ringkasan"] = RingkasanPengeluaranLaporanSerializer(
            {"total_nominal": total}
        ).data
        return response


class KeuanganView(APIView):
    permission_classes = [IsAdmin]

    @extend_schema(
        parameters=[FilterKeuanganSerializer], responses=RingkasanKeuanganSerializer
    )
    def get(self, request):
        p = _validated(FilterKeuanganSerializer, request)
        data = selectors.ringkasan_keuangan(
            periode=p["periode"],
            dari=p.get("dari"),
            sampai=p.get("sampai"),
            pecahan=p["pecahan"],
        )
        return Response(RingkasanKeuanganSerializer(data).data)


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


def _ekspor_pengadaan(p):
    qs = selectors.laporan_pengadaan(
        periode=p["periode"],
        dari=p.get("dari"),
        sampai=p.get("sampai"),
        status=p.get("status", ""),
        supplier_id=p.get("supplier"),
        q=p.get("q", ""),
    )
    rows = []
    for po in qs:
        nilai = nilai_pesanan(po)
        rows.append(
            (
                po.nomor,
                po.supplier.nama,
                po.tanggal.isoformat(),
                nilai["nilai_po"],
                sum(item.qty for item in po.items.all()),
                sum(item.qty_diterima for item in po.items.all()),
                nilai["nilai_diterima"],
                nilai["nilai_belum_diterima"],
                nilai["nilai_dibatalkan"],
                po.get_status_display(),
            )
        )
    return _csv(
        "pengadaan",
        [
            "Nomor",
            "Pemasok",
            "Tanggal",
            "Nilai PO",
            "Jumlah Item",
            "Diterima",
            "Nilai Diterima",
            "Nilai Belum Diterima",
            "Nilai Dibatalkan",
            "Status",
        ],
        rows,
    )


def _ekspor_supplier(p):
    qs = selectors.laporan_supplier(
        periode=p["periode"],
        dari=p.get("dari"),
        sampai=p.get("sampai"),
        q=p.get("q", ""),
    )
    return _csv(
        "supplier",
        ["Pemasok", "Kontak", "Telepon", "Transaksi", "Total Pembelian", "Terakhir"],
        [
            (
                s.nama,
                s.kontak,
                s.telepon,
                s.jumlah_transaksi,
                s.total_pembelian or 0,
                s.terakhir_pembelian.isoformat() if s.terakhir_pembelian else "",
            )
            for s in qs
        ],
    )


def _ekspor_pengeluaran(p):
    qs = selectors.laporan_pengeluaran(
        periode=p["periode"],
        dari=p.get("dari"),
        sampai=p.get("sampai"),
        kategori=p.get("kategori", ""),
        q=p.get("q", ""),
    )
    return _csv(
        "pengeluaran",
        ["Nomor", "Tanggal", "Kategori", "Deskripsi", "Nominal", "Metode"],
        [
            (
                e.nomor,
                e.tanggal.isoformat(),
                e.get_kategori_display(),
                e.deskripsi,
                e.nominal,
                e.get_metode_display(),
            )
            for e in qs
        ],
    )


def _ekspor_keuangan(p):
    data = selectors.ringkasan_keuangan(
        periode=p["periode"],
        dari=p.get("dari"),
        sampai=p.get("sampai"),
        pecahan=p["pecahan"],
    )
    return _csv(
        "keuangan",
        [
            "Tanggal",
            "Penjualan",
            "Nilai PO",
            "Pembelian Diterima",
            "Pembelian Belum Diterima",
            "Pembelian Dibatalkan",
            "Pengeluaran",
        ],
        [
            (
                b["tanggal"].isoformat(),
                b["penjualan"],
                b["nilai_po"],
                b["pembelian_diterima"],
                b["pembelian_belum_diterima"],
                b["pembelian_dibatalkan"],
                b["pengeluaran"],
            )
            for b in data["grafik"]
        ],
    )


EKSPOR = {
    "penjualan": (FilterPeriodeSerializer, _ekspor_penjualan),
    "produk-terlaris": (FilterProdukTerlarisSerializer, _ekspor_produk_terlaris),
    "nilai-stok": (FilterNilaiStokSerializer, _ekspor_nilai_stok),
    "stok-menipis": (FilterStokMenipisSerializer, _ekspor_stok_menipis),
    "pengadaan": (FilterLaporanPengadaanSerializer, _ekspor_pengadaan),
    "supplier": (FilterLaporanSupplierSerializer, _ekspor_supplier),
    "pengeluaran": (FilterLaporanPengeluaranSerializer, _ekspor_pengeluaran),
    "keuangan": (FilterKeuanganSerializer, _ekspor_keuangan),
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
