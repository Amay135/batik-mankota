import csv
import io
import re
import zipfile
from decimal import Decimal
from xml.sax.saxutils import escape

from django.conf import settings
from django.db.models import Sum
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsAdmin
from apps.pos.models import CashShift
from apps.pos.selectors import rekap_absensi
from apps.pos.serializers import FilterRekapAbsensiSerializer
from apps.procurement.selectors import nilai_pesanan

from . import selectors
from .serializers import (
    BarisPengadaanSerializer,
    BarisPengeluaranSerializer,
    BarisSupplierSerializer,
    BarisTransaksiGabunganSerializer,
    DetailRekonsiliasiShiftSerializer,
    FilterKeuanganSerializer,
    FilterLaporanPengadaanSerializer,
    FilterLaporanPengeluaranSerializer,
    FilterLaporanShiftSerializer,
    FilterLaporanSupplierSerializer,
    FilterNilaiStokSerializer,
    FilterPenjualanGabunganSerializer,
    FilterPeriodeSerializer,
    FilterProdukTerlarisSerializer,
    FilterStokMenipisSerializer,
    GrafikPenjualanChannelSerializer,
    HalamanNilaiStokSerializer,
    HalamanPengadaanSerializer,
    HalamanPengeluaranLaporanSerializer,
    HalamanPenjualanGabunganSerializer,
    HalamanProdukTerlarisSerializer,
    HalamanRekonsiliasiShiftSerializer,
    HalamanStokMenipisSerializer,
    HalamanSupplierSerializer,
    LaporanPenjualanSerializer,
    RingkasanMetodePembayaranSerializer,
    NilaiStokSerializer,
    ProdukTerlarisSerializer,
    RekonsiliasiShiftSerializer,
    RingkasanDasborSerializer,
    RingkasanKeuanganSerializer,
    RingkasanPenjualanGabunganSerializer,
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


# --- Laporan penjualan gabungan & rekonsiliasi shift (tahap 4) --------------


class PenjualanGabunganView(APIView):
    permission_classes = [IsAdmin]

    @extend_schema(
        parameters=[FilterPenjualanGabunganSerializer],
        responses=HalamanPenjualanGabunganSerializer,
    )
    def get(self, request):
        p = _validated(FilterPenjualanGabunganSerializer, request)
        data = selectors.laporan_penjualan_gabungan(
            periode=p["periode"],
            dari=p.get("dari"),
            sampai=p.get("sampai"),
            channel=p.get("channel", ""),
            metode_bayar=p.get("metode_bayar", ""),
            status_bayar=p.get("status_bayar", ""),
            q=p.get("q", "").strip(),
        )
        paginator = LaporanPagination()
        halaman = paginator.paginate_queryset(data["transaksi"], request)
        response = paginator.get_paginated_response(
            BarisTransaksiGabunganSerializer(
                selectors.baris_transaksi_gabungan(halaman), many=True
            ).data
        )
        for kunci in ("periode", "dari", "sampai", "granularitas"):
            response.data[kunci] = data[kunci]
        response.data["ringkasan"] = RingkasanPenjualanGabunganSerializer(
            data["ringkasan"]
        ).data
        response.data["grafik"] = GrafikPenjualanChannelSerializer(
            data["grafik"], many=True
        ).data
        response.data["metode_pembayaran"] = RingkasanMetodePembayaranSerializer(
            data["metode_pembayaran"], many=True
        ).data
        return response


class RekonsiliasiShiftListView(APIView):
    permission_classes = [IsAdmin]

    @extend_schema(
        parameters=[FilterLaporanShiftSerializer],
        responses=HalamanRekonsiliasiShiftSerializer,
    )
    def get(self, request):
        p = _validated(FilterLaporanShiftSerializer, request)
        qs = selectors.filter_shift_rekonsiliasi(
            periode=p["periode"],
            dari=p.get("dari"),
            sampai=p.get("sampai"),
            status=p.get("status", ""),
        )
        paginator = LaporanPagination()
        halaman = paginator.paginate_queryset(qs, request)
        rows = selectors.lengkapi_rekonsiliasi_shift(halaman)
        return paginator.get_paginated_response(
            RekonsiliasiShiftSerializer(rows, many=True).data
        )


class RekonsiliasiShiftDetailView(APIView):
    permission_classes = [IsAdmin]

    @extend_schema(responses=DetailRekonsiliasiShiftSerializer)
    def get(self, request, pk):
        shift = get_object_or_404(CashShift.objects.select_related("employee"), pk=pk)
        return Response(
            DetailRekonsiliasiShiftSerializer(
                selectors.detail_rekonsiliasi_shift(shift)
            ).data
        )


# --- Ekspor CSV / Excel / PDF (read-only, filter sama dengan API) ----------


def _aman(nilai):
    # Cegah CSV injection bila nama produk diawali karakter formula.
    teks = str(nilai)
    return "'" + teks if teks[:1] in ("=", "+", "-", "@") else teks


def _rp(nilai) -> str:
    """Nominal ringkasan dalam format Rupiah (bulat, tanpa desimal)."""
    if nilai is None or nilai == "":
        return ""
    return "Rp" + f"{int(nilai):,}".replace(",", ".")


def _waktu(dt) -> str:
    if not dt:
        return ""
    return timezone.localtime(dt).strftime("%d-%m-%Y %H:%M")


def _nama_toko() -> str:
    from apps.store.models import StoreSettings

    toko = StoreSettings.objects.filter(pk=1).first()
    return toko.nama_toko if toko else settings.TOKO_NAMA


def _periode_teks(p: dict) -> str:
    dari, sampai = p.get("dari"), p.get("sampai")
    if dari and sampai:
        return f"{dari.strftime('%d-%m-%Y')} s.d. {sampai.strftime('%d-%m-%Y')} (WIB)"
    if p.get("periode"):
        return dict(selectors.PERIODE).get(p["periode"], p["periode"])
    return "kondisi saat ini"


def _laporan(judul, headers, rows, ringkasan=None) -> dict:
    return {
        "judul": judul,
        "headers": list(headers),
        "rows": [list(r) for r in rows],
        "ringkasan": list(ringkasan or []),
    }


def _data_penjualan(p):
    data = selectors.laporan_penjualan(
        periode=p["periode"], dari=p.get("dari"), sampai=p.get("sampai")
    )
    return _laporan(
        "Laporan Penjualan Online",
        ["Tanggal", "Omzet", "Jumlah Transaksi"],
        [
            (b["tanggal"].isoformat(), b["omzet"], b["jumlah_transaksi"])
            for b in data["grafik"]
        ],
        [
            ("Total omzet", _rp(data["omzet"])),
            ("Jumlah transaksi", data["jumlah_transaksi"]),
            ("Total item terjual", data["total_item"]),
            ("Rata-rata transaksi", _rp(data["rata_rata_transaksi"])),
        ],
    )


def _data_produk_terlaris(p):
    baris, total_omzet = selectors.produk_terlaris(
        periode=p["periode"],
        dari=p.get("dari"),
        sampai=p.get("sampai"),
        kategori=p.get("kategori"),
        urut=p["urut"],
    )
    rows = selectors.lengkapi_produk_terlaris(list(baris))
    return _laporan(
        "Laporan Produk Terlaris",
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
        [
            ("Total omzet produk", _rp(total_omzet)),
            ("Jumlah varian terjual", len(rows)),
        ],
    )


def _data_nilai_stok(p):
    qs = selectors.nilai_stok(q=p.get("q", ""), kategori=p.get("kategori"))
    urutan = "-nilai_stok" if p["urut"] == "nilai" else "-stok_fisik"
    qs = qs.order_by(urutan, "variant_id")
    ringkasan = selectors.ringkasan_nilai_stok(qs)
    data = NilaiStokSerializer(qs, many=True).data
    return _laporan(
        "Laporan Nilai Stok",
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
        [
            ("Jumlah SKU", ringkasan["jumlah_sku"]),
            ("Total unit", ringkasan["total_unit"]),
            ("Total nilai stok", _rp(ringkasan["total_nilai"])),
            ("Varian tanpa harga modal", ringkasan["varian_tanpa_harga_modal"]),
        ],
    )


def _data_stok_menipis(p):
    qs = selectors.stok_menipis(status=p.get("status", ""), q=p.get("q", ""))
    data = StokMenipisSerializer(qs, many=True).data
    return _laporan(
        "Laporan Stok Menipis",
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
        [("Jumlah varian", len(data))],
    )


def _data_pengadaan(p):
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
    return _laporan(
        "Laporan Pengadaan",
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


def _data_supplier(p):
    qs = selectors.laporan_supplier(
        periode=p["periode"],
        dari=p.get("dari"),
        sampai=p.get("sampai"),
        q=p.get("q", ""),
    )
    return _laporan(
        "Laporan Pemasok",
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


def _data_pengeluaran(p):
    qs = selectors.laporan_pengeluaran(
        periode=p["periode"],
        dari=p.get("dari"),
        sampai=p.get("sampai"),
        kategori=p.get("kategori", ""),
        q=p.get("q", ""),
    )
    rows = [
        (
            e.nomor,
            e.tanggal.isoformat(),
            e.get_kategori_display(),
            e.deskripsi,
            e.nominal,
            e.get_metode_display(),
        )
        for e in qs
    ]
    return _laporan(
        "Laporan Pengeluaran",
        ["Nomor", "Tanggal", "Kategori", "Deskripsi", "Nominal", "Metode"],
        rows,
        [("Total nominal", _rp(sum(r[4] for r in rows)))],
    )


def _data_keuangan(p):
    data = selectors.ringkasan_keuangan(
        periode=p["periode"],
        dari=p.get("dari"),
        sampai=p.get("sampai"),
        pecahan=p["pecahan"],
    )
    ringkasan = [
        ("Penjualan", _rp(data["penjualan"])),
        ("Penjualan POS", _rp(data["penjualan_pos"])),
        ("Penjualan online", _rp(data["penjualan_online"])),
        ("Nilai PO", _rp(data["nilai_po"])),
        ("Pembelian diterima", _rp(data["pembelian_diterima"])),
        ("Pembelian belum diterima", _rp(data["pembelian_belum_diterima"])),
        ("Pembelian dibatalkan", _rp(data["pembelian_dibatalkan"])),
        ("Pengeluaran operasional", _rp(data["pengeluaran_operasional"])),
        ("Pemasukan tercatat", _rp(data["pemasukan_tercatat"])),
        ("Omzet produk", _rp(data["omzet_produk"])),
        ("Total HPP", _rp(data["total_hpp"])),
        ("Laba kotor", _rp(data["laba_kotor"])),
        (
            "Margin (%)",
            data["margin_persen"] if data["margin_persen"] is not None else "",
        ),
        ("HPP lengkap", "Ya" if data["hpp_lengkap"] else "Tidak"),
        ("Item tanpa HPP", data["item_tanpa_hpp"]),
    ]
    return _laporan(
        "Laporan Keuangan",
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
        ringkasan,
    )


def _data_absensi(p):
    rows = rekap_absensi(
        dari=p["dari"], sampai=p["sampai"], karyawan_id=p.get("karyawan_id")
    )
    return _laporan(
        "Rekap Absensi",
        [
            "Nama Karyawan",
            "Jabatan",
            "Hadir",
            "Terlambat",
            "Izin",
            "Sakit",
            "Total Hari Tercatat",
        ],
        [
            (
                r["nama"],
                r["jabatan"],
                r["hadir"],
                r["terlambat"],
                r["izin"],
                r["sakit"],
                r["total_hari"],
            )
            for r in rows
        ],
    )


def _data_penjualan_gabungan(p):
    data = selectors.laporan_penjualan_gabungan(
        periode=p["periode"],
        dari=p.get("dari"),
        sampai=p.get("sampai"),
        channel=p.get("channel", ""),
        metode_bayar=p.get("metode_bayar", ""),
        status_bayar=p.get("status_bayar", ""),
        q=p.get("q", "").strip(),
    )
    baris = selectors.baris_transaksi_gabungan(data["transaksi"])
    r = data["ringkasan"]
    ringkasan = [
        ("Jumlah transaksi", r["total_transaksi"]),
        ("Transaksi POS", r["jumlah_transaksi_pos"]),
        ("Transaksi online", r["jumlah_transaksi_online"]),
        ("Omzet (lunas)", _rp(r["omzet"])),
        ("Omzet POS", _rp(r["omzet_pos"])),
        ("Omzet online", _rp(r["omzet_online"])),
        ("Belum dibayar", r["jumlah_belum_dibayar"]),
        ("Dibatalkan", r["jumlah_dibatalkan"]),
        ("Total item terjual", r["total_item"]),
        ("Omzet produk", _rp(r["omzet_produk"])),
        ("Total diskon", _rp(r["total_diskon"])),
        ("Ongkir bersih", _rp(r["ongkir_bersih"])),
        ("Total HPP", _rp(r["total_hpp"])),
        ("Laba kotor", _rp(r["laba_kotor"])),
        ("Margin (%)", r["margin_persen"] if r["margin_persen"] is not None else ""),
        ("HPP lengkap", "Ya" if r["hpp_lengkap"] else "Tidak"),
    ]
    for m in data["metode_pembayaran"]:
        ringkasan.append(
            (
                f"Metode {m['label']} ({m['jumlah_berhasil']} trx berhasil)",
                _rp(m["total_nominal"]),
            )
        )
    return _laporan(
        "Laporan Penjualan Gabungan POS dan Online",
        [
            "Nomor",
            "Channel",
            "Dibuat",
            "Dibayar",
            "Kasir",
            "Metode",
            "Status Pesanan",
            "Status Bayar",
            "Subtotal",
            "Diskon",
            "Ongkir",
            "Total",
            "Jumlah Item",
            "Kelengkapan HPP",
        ],
        [
            (
                b["nomor"],
                b["channel_label"],
                _waktu(b["dibuat"]),
                _waktu(b["dibayar_pada"]),
                b["kasir"] or "",
                b["metode_label"],
                b["status_label"],
                b["status_bayar_label"],
                b["subtotal"],
                b["diskon"],
                b["ongkir"],
                b["total"],
                b["jumlah_item"],
                "Lengkap" if b["hpp_lengkap"] else "Belum lengkap",
            )
            for b in baris
        ],
        ringkasan,
    )


def _data_shift(p):
    qs = selectors.filter_shift_rekonsiliasi(
        periode=p["periode"],
        dari=p.get("dari"),
        sampai=p.get("sampai"),
        status=p.get("status", ""),
    )
    data = selectors.lengkapi_rekonsiliasi_shift(qs)
    rows = [
        (
            b["id"],
            b["kasir"],
            b["status_label"],
            _waktu(b["dibuka"]),
            _waktu(b["ditutup"]),
            b["saldo_awal"],
            b["jumlah_transaksi"],
            b["total_tunai"],
            b["total_qris"],
            b["total_transfer"],
            b["total_penjualan"],
            b["pengeluaran_kas"],
            b["kas_seharusnya"],
            "" if b["kas_aktual"] is None else b["kas_aktual"],
            "" if b["selisih"] is None else b["selisih"],
        )
        for b in data
    ]
    ringkasan = [
        ("Jumlah shift", len(data)),
        ("Saldo awal", _rp(sum(b["saldo_awal"] for b in data))),
        ("Penjualan tunai", _rp(sum(b["total_tunai"] for b in data))),
        ("Penjualan QRIS", _rp(sum(b["total_qris"] for b in data))),
        ("Penjualan transfer", _rp(sum(b["total_transfer"] for b in data))),
        ("Total penjualan POS", _rp(sum(b["total_penjualan"] for b in data))),
        ("Pengeluaran kas", _rp(sum(b["pengeluaran_kas"] for b in data))),
        (
            "Total selisih (shift tertutup)",
            _rp(sum(b["selisih"] for b in data if b["selisih"] is not None)),
        ),
    ]
    return _laporan(
        "Laporan Rekonsiliasi Shift",
        [
            "ID Shift",
            "Kasir",
            "Status",
            "Dibuka",
            "Ditutup",
            "Saldo Awal",
            "Jumlah Transaksi",
            "Tunai",
            "QRIS",
            "Transfer",
            "Total Penjualan",
            "Pengeluaran Kas",
            "Kas Seharusnya",
            "Kas Aktual",
            "Selisih",
        ],
        rows,
        ringkasan,
    )


EKSPOR = {
    "absensi": (FilterRekapAbsensiSerializer, _data_absensi),
    "penjualan": (FilterPeriodeSerializer, _data_penjualan),
    "penjualan-gabungan": (FilterPenjualanGabunganSerializer, _data_penjualan_gabungan),
    "produk-terlaris": (FilterProdukTerlarisSerializer, _data_produk_terlaris),
    "nilai-stok": (FilterNilaiStokSerializer, _data_nilai_stok),
    "stok-menipis": (FilterStokMenipisSerializer, _data_stok_menipis),
    "pengadaan": (FilterLaporanPengadaanSerializer, _data_pengadaan),
    "supplier": (FilterLaporanSupplierSerializer, _data_supplier),
    "pengeluaran": (FilterLaporanPengeluaranSerializer, _data_pengeluaran),
    "keuangan": (FilterKeuanganSerializer, _data_keuangan),
    "shift": (FilterLaporanShiftSerializer, _data_shift),
}


def _meta(p, lap, created):
    return [
        ("Toko", _nama_toko()),
        ("Laporan", lap["judul"]),
        ("Periode", _periode_teks(p)),
        ("Dibuat", created),
    ]


def _csv(lap, p, created, nama, tanggal):
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = (
        f'attachment; filename="laporan-{nama}-{tanggal}.csv"'
    )
    response.write("\ufeff")  # Excel membaca UTF-8 dengan benar.
    writer = csv.writer(response)
    for k, v in _meta(p, lap, created):
        writer.writerow([_aman(k), _aman(v)])
    writer.writerow([])
    writer.writerow([_aman(h) for h in lap["headers"]])
    for row in lap["rows"]:
        writer.writerow([_aman(nilai) for nilai in row])
    if lap["ringkasan"]:
        writer.writerow([])
        writer.writerow(["Ringkasan", "Nilai"])
        for k, v in lap["ringkasan"]:
            writer.writerow([_aman(k), _aman(v)])
    return response


# --- Excel (.xlsx) tanpa dependensi tambahan: OOXML minimal via zipfile ---

_XML_TIDAK_VALID = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


def _xml_aman(teks: str) -> str:
    return _XML_TIDAK_VALID.sub("", teks)


def _kolom_xlsx(indeks: int) -> str:
    hasil = ""
    indeks += 1
    while indeks:
        indeks, sisa = divmod(indeks - 1, 26)
        hasil = chr(65 + sisa) + hasil
    return hasil


def _sel_xlsx(ref: str, nilai) -> str:
    if nilai is None or nilai == "":
        return f'<c r="{ref}"/>'
    if isinstance(nilai, int) and not isinstance(nilai, bool):
        return f'<c r="{ref}"><v>{nilai}</v></c>'
    if isinstance(nilai, Decimal):
        return f'<c r="{ref}"><v>{nilai}</v></c>'
    teks = escape(_xml_aman(str(nilai)))
    return f'<c r="{ref}" t="inlineStr"><is><t xml:space="preserve">{teks}</t></is></c>'


def _xlsx(lap, p, created, nama, tanggal):
    rows: list[list] = []
    for k, v in _meta(p, lap, created):
        rows.append([k, v])
    rows.append([])
    rows.append(lap["headers"])
    rows.extend(lap["rows"])
    if lap["ringkasan"]:
        rows.append([])
        rows.append(["Ringkasan", "Nilai"])
        rows.extend([list(x) for x in lap["ringkasan"]])

    isi_sheet = []
    for i, row in enumerate(rows, start=1):
        sel = "".join(
            _sel_xlsx(f"{_kolom_xlsx(j)}{i}", nilai) for j, nilai in enumerate(row)
        )
        isi_sheet.append(f'<row r="{i}">{sel}</row>')

    ns = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    ns_rel = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    pkg = "http://schemas.openxmlformats.org/package/2006/relationships"
    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        "</Types>"
    )
    rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<Relationships xmlns="{pkg}">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
        "</Relationships>"
    )
    workbook = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<workbook xmlns="{ns}" xmlns:r="{ns_rel}">'
        '<sheets><sheet name="Laporan" sheetId="1" r:id="rId1"/></sheets>'
        "</workbook>"
    )
    workbook_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<Relationships xmlns="{pkg}">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
        "</Relationships>"
    )
    sheet = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<worksheet xmlns="{ns}"><sheetData>'
        + "".join(isi_sheet)
        + "</sheetData></worksheet>"
    )
    # shortcut: seluruh workbook disusun di memori; pindah ke streaming bila ekspor rutin > puluhan ribu baris.
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", content_types)
        z.writestr("_rels/.rels", rels)
        z.writestr("xl/workbook.xml", workbook)
        z.writestr("xl/_rels/workbook.xml.rels", workbook_rels)
        z.writestr("xl/worksheets/sheet1.xml", sheet)
    response = HttpResponse(
        buf.getvalue(),
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    response["Content-Disposition"] = (
        f'attachment; filename="laporan-{nama}-{tanggal}.xlsx"'
    )
    return response


def _teks_pdf(nilai) -> str:
    teks = "" if nilai is None else str(nilai)
    teks = (
        teks.replace("\u2212", "-")
        .replace("\u2013", "-")
        .replace("\u2014", "-")
        .replace("\u2019", "'")
        .replace("\u2026", "...")
    )
    # Font standar PDF hanya mendukung cp1252; karakter di luar itu diganti '?'.
    return teks.encode("cp1252", "replace").decode("cp1252")


def _pdf(lap, p, created, nama, tanggal):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import (
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )

    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=landscape(A4),
        leftMargin=12 * mm,
        rightMargin=12 * mm,
        topMargin=12 * mm,
        bottomMargin=12 * mm,
        title=f"{lap['judul']} - {tanggal}",
    )
    judul_gaya = ParagraphStyle(
        "judul", fontName="Helvetica-Bold", fontSize=14, leading=17
    )
    kecil = ParagraphStyle("kecil", fontName="Helvetica", fontSize=8, leading=10)
    sel_gaya = ParagraphStyle("sel", fontName="Helvetica", fontSize=7, leading=8.5)
    kepala_gaya = ParagraphStyle(
        "kepala",
        fontName="Helvetica-Bold",
        fontSize=7,
        leading=8.5,
        textColor=colors.white,
    )

    flow = [Paragraph(escape(_teks_pdf(lap["judul"])), judul_gaya), Spacer(1, 2 * mm)]
    meta = [
        [Paragraph(escape(_teks_pdf(k)), kecil), Paragraph(escape(_teks_pdf(v)), kecil)]
        for k, v in _meta(p, lap, created)
    ]
    tabel_meta = Table(meta, colWidths=[30 * mm, doc.width - 30 * mm])
    tabel_meta.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
                ("TOPPADDING", (0, 0), (-1, -1), 1),
            ]
        )
    )
    flow.extend([tabel_meta, Spacer(1, 3 * mm)])

    def buat_tabel(headers, rows, lebar_kolom=None):
        data = [[Paragraph(escape(_teks_pdf(h)), kepala_gaya) for h in headers]] + [
            [Paragraph(escape(_teks_pdf(v)), sel_gaya) for v in row] for row in rows
        ]
        t = Table(data, colWidths=lebar_kolom, repeatRows=1)
        t.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#6b2430")),
                    ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#c9beab")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 3),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 3),
                    ("TOPPADDING", (0, 0), (-1, -1), 2),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                    (
                        "ROWBACKGROUNDS",
                        (0, 1),
                        (-1, -1),
                        [colors.white, colors.HexColor("#faf6ee")],
                    ),
                ]
            )
        )
        return t

    if lap["rows"]:
        n = len(lap["headers"])
        # Lebar kolom mengikuti panjang isi (sampel 200 baris pertama), dibagi rata bila kosong.
        sampel = [lap["headers"], *lap["rows"][:200]]
        bobot = [
            min(max(max(len(_teks_pdf(r[j])) for r in sampel), 4), 40) for j in range(n)
        ]
        total_bobot = sum(bobot) or 1
        lebar = [max(10 * mm, doc.width * b / total_bobot) for b in bobot]
        skala = doc.width / sum(lebar)
        lebar = [w * skala for w in lebar]
        flow.append(buat_tabel(lap["headers"], lap["rows"], lebar))
    else:
        flow.append(Paragraph("Tidak ada data untuk filter ini.", kecil))

    if lap["ringkasan"]:
        flow.append(Spacer(1, 4 * mm))
        flow.append(
            Paragraph(
                "Ringkasan",
                ParagraphStyle(
                    "sub", fontName="Helvetica-Bold", fontSize=10, leading=12
                ),
            )
        )
        flow.append(Spacer(1, 1.5 * mm))
        flow.append(
            buat_tabel(
                ["Keterangan", "Nilai"],
                [[k, v] for k, v in lap["ringkasan"]],
                [doc.width * 0.6, doc.width * 0.4],
            )
        )

    doc.build(flow)
    response = HttpResponse(buf.getvalue(), content_type="application/pdf")
    response["Content-Disposition"] = (
        f'attachment; filename="laporan-{nama}-{tanggal}.pdf"'
    )
    return response


class EksporView(APIView):
    permission_classes = [IsAdmin]

    @extend_schema(
        parameters=[
            OpenApiParameter(
                "format",
                str,
                enum=["csv", "xlsx", "pdf"],
                description="Format berkas ekspor (default csv).",
            )
        ],
        responses={(200, "application/octet-stream"): OpenApiTypes.BINARY},
    )
    def get(self, request, nama):
        if nama not in EKSPOR:
            return Response(
                {"code": "LAPORAN_TIDAK_DIKENAL", "message": "Laporan tidak dikenal."},
                status=404,
            )
        format_ = (request.query_params.get("format") or "csv").lower()
        if format_ == "excel":
            format_ = "xlsx"
        if format_ not in ("csv", "xlsx", "pdf"):
            return Response(
                {
                    "code": "FORMAT_TIDAK_DIDUKUNG",
                    "message": "Format ekspor tidak didukung. Gunakan csv, xlsx, atau pdf.",
                },
                status=400,
            )
        serializer_class, pembuat = EKSPOR[nama]
        p = _validated(serializer_class, request)
        lap = pembuat(p)
        sekarang = timezone.localtime(timezone.now())
        created = sekarang.strftime("%d-%m-%Y %H:%M:%S WIB")
        tanggal = sekarang.strftime("%Y-%m-%d")
        render = {"csv": _csv, "xlsx": _xlsx, "pdf": _pdf}[format_]
        return render(lap, p, created, nama, tanggal)
