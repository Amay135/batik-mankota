from django.db.models import (
    BigIntegerField,
    Case,
    CharField,
    ExpressionWrapper,
    F,
    Sum,
    Value,
    When,
)

from .models import Stock

AMBANG_STOK_SEDIKIT = 5


def available_qty(stock: Stock) -> int:
    return stock.qty_on_hand - stock.qty_reserved


def available_for_variant(varian) -> int:
    """Stok tersedia untuk satu varian; 0 bila baris Stock belum ada."""
    stock = getattr(varian, "stock", None)
    return available_qty(stock) if stock else 0


def available_stocks(*, ukuran=(), warna=()):
    """Baris Stock yang tersedia, untuk filter katalog tanpa menyentuh qty_*."""
    qs = Stock.objects.filter(qty_on_hand__gt=F("qty_reserved"))
    if ukuran:
        qs = qs.filter(variant__ukuran__in=ukuran)
    if warna:
        qs = qs.filter(variant__warna__in=warna)
    return qs


def hitung_stok_menipis_habis() -> dict[str, int]:
    """Jumlah varian menipis (tersedia 1..min) dan habis (tersedia 0)."""
    stok = Stock.objects.annotate(tersedia=F("qty_on_hand") - F("qty_reserved"))
    return {
        "menipis": stok.filter(tersedia__gt=0, tersedia__lte=F("min_stock")).count(),
        "habis": stok.filter(tersedia__lte=0).count(),
    }


def stock_status(stock: Stock) -> str:
    """Label PRD 5.10; min_stock disimpan untuk peringatan restock, bukan label."""
    tersedia = available_qty(stock)
    if tersedia <= 0:
        return "Habis"
    if tersedia <= AMBANG_STOK_SEDIKIT:
        return "Tinggal sedikit"
    return "Tersedia"


# --- Laporan stok (fase 4). Field qty_* tetap hanya diakses di app inventory. ---


def _stok_dengan_ringkasan():
    return Stock.objects.select_related("variant__produk").annotate(
        stok_fisik=F("qty_on_hand"),
        stok_terpesan=F("qty_reserved"),
        stok_tersedia=F("qty_on_hand") - F("qty_reserved"),
    )


def stok_berharga(*, kategori=""):
    """Stok fisik > 0 beserta nilai persediaan (stok fisik x harga beli)."""
    qs = (
        _stok_dengan_ringkasan()
        .filter(stok_fisik__gt=0)
        .annotate(
            nilai_stok=ExpressionWrapper(
                F("stok_fisik") * F("variant__harga_beli"),
                output_field=BigIntegerField(),
            )
        )
    )
    if kategori:
        qs = qs.filter(variant__produk__kategori__slug=kategori)
    return qs


def ringkasan_nilai_stok(queryset) -> dict[str, int]:
    agg = queryset.aggregate(
        total_unit=Sum("stok_fisik"), total_nilai=Sum("nilai_stok")
    )
    return {
        "jumlah_sku": queryset.count(),
        "total_unit": agg["total_unit"] or 0,
        "total_nilai": agg["total_nilai"] or 0,
        # Varian tanpa harga beli dinilai 0, bukan ditebak dari harga jual.
        "varian_tanpa_harga_modal": queryset.filter(variant__harga_beli=0).count(),
    }


def stok_di_bawah_minimum():
    """Tersedia <= minimum; status membedakan fisik kosong dan terpesan penuh."""
    return (
        _stok_dengan_ringkasan()
        .annotate(
            status_laporan=Case(
                When(qty_on_hand=0, then=Value("habis")),
                When(stok_tersedia__lte=0, then=Value("kritis")),
                default=Value("menipis"),
                output_field=CharField(),
            )
        )
        .filter(stok_tersedia__lte=F("min_stock"))
        .order_by("stok_tersedia", "variant_id")
    )
