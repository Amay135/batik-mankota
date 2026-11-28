from datetime import date, datetime, time as jam, timedelta

from django.db.models import BigIntegerField, Count, F, Q, Sum
from django.db.models.functions import TruncDate, TruncMonth
from django.utils import timezone

from apps.audit.models import AuditLog
from apps.catalog.models import Varian
from apps.inventory.selectors import (
    hitung_stok_menipis_habis,
    ringkasan_nilai_stok as _ringkasan_nilai_stok,
    stok_berharga,
    stok_di_bawah_minimum,
)
from apps.orders.models import ItemPesanan, Pesanan

# Status pesanan yang sudah dibayar atau sesudahnya. Pesanan menunggu/batal
# bukan penjualan.
STATUS_TERJUAL = (
    Pesanan.Status.DIBAYAR,
    Pesanan.Status.DIPROSES,
    Pesanan.Status.DIKIRIM,
    Pesanan.Status.SELESAI,
)
JUMLAH_AKTIVITAS = 5


def ringkasan_admin():
    """KPI dashboard admin dari database. Tidak memakai snapshot HPP."""
    hari = timezone.localdate()  # Asia/Jakarta (settings.TIME_ZONE)
    pesanan_hari = Pesanan.objects.filter(dibuat__date=hari)
    pesanan_terjual = pesanan_hari.filter(status__in=STATUS_TERJUAL)

    stok = hitung_stok_menipis_habis()

    return {
        "tanggal": hari,
        "penjualan_hari_ini": pesanan_terjual.aggregate(total=Sum("total"))["total"]
        or 0,
        # Semua pesanan yang dibuat hari ini, termasuk yang belum dibayar.
        "pesanan_hari_ini": pesanan_hari.count(),
        "pesanan_menunggu_pembayaran": Pesanan.objects.filter(
            status=Pesanan.Status.MENUNGGU
        ).count(),
        "produk_terjual_hari_ini": ItemPesanan.objects.filter(
            pesanan__dibuat__date=hari, pesanan__status__in=STATUS_TERJUAL
        ).aggregate(total=Sum("jumlah"))["total"]
        or 0,
        # Menipis dan habis dipisah agar tidak dihitung dua kali.
        "varian_stok_menipis": stok["menipis"],
        "varian_stok_habis": stok["habis"],
        "aktivitas": AuditLog.objects.select_related("actor").order_by(
            "-created_at", "-id"
        )[:JUMLAH_AKTIVITAS],
    }


# --- Laporan (fase 4) -------------------------------------------------------

PERIODE = (
    ("hari-ini", "Hari ini"),
    ("7-hari", "7 hari terakhir"),
    ("30-hari", "30 hari terakhir"),
    ("bulan-ini", "Bulan ini"),
    ("bulan-lalu", "Bulan sebelumnya"),
    ("tahun-ini", "Tahun ini"),
    ("custom", "Rentang tanggal"),
)
BATAS_HARIAN_HARI = 92


def rentang(periode: str, dari: date | None, sampai: date | None) -> tuple[date, date]:
    """Tanggal lokal (Asia/Jakarta), inklusif. `custom` sudah divalidasi serializer."""
    if periode == "custom":
        return dari, sampai

    hari = timezone.localdate()
    if periode == "hari-ini":
        return hari, hari
    if periode == "7-hari":
        return hari - timedelta(days=6), hari
    if periode == "bulan-ini":
        return hari.replace(day=1), hari
    if periode == "bulan-lalu":
        akhir = hari.replace(day=1) - timedelta(days=1)
        return akhir.replace(day=1), akhir
    if periode == "tahun-ini":
        return date(hari.year, 1, 1), hari
    return hari - timedelta(days=29), hari  # default 30 hari


def _batas(periode, dari, sampai):
    """Ubah tanggal lokal inklusif menjadi batas datetime UTC [mulai, selesai)."""
    awal, akhir = rentang(periode, dari, sampai)
    tz = timezone.get_current_timezone()
    mulai = timezone.make_aware(datetime.combine(awal, jam.min), tz)
    selesai = timezone.make_aware(
        datetime.combine(akhir + timedelta(days=1), jam.min), tz
    )
    return awal, akhir, mulai, selesai


def _filter_item(mulai, selesai, kategori=None):
    filter_ = Q(
        pesanan__status__in=STATUS_TERJUAL,
        pesanan__dibuat__gte=mulai,
        pesanan__dibuat__lt=selesai,
    )
    if kategori:
        filter_ &= Q(varian__produk__kategori__slug=kategori)
    return filter_


def _seri_grafik(queryset, awal, akhir, harian):
    """Isi bucket yang kosong dengan nol agar grafik tidak bolong."""
    tz = timezone.get_current_timezone()
    lubang = (
        TruncDate("dibuat", tzinfo=tz) if harian else TruncMonth("dibuat", tzinfo=tz)
    )
    baris = (
        queryset.annotate(lubang=lubang)
        .values("lubang")
        .annotate(omzet=Sum("total"), jumlah_transaksi=Count("pk"))
        .order_by("lubang")
    )
    peta = {}
    for b in baris:
        tanggal = (
            b["lubang"].date() if isinstance(b["lubang"], datetime) else b["lubang"]
        )
        peta[tanggal.replace(day=1) if not harian else tanggal] = b

    seri = []
    kursor = awal if harian else awal.replace(day=1)
    while kursor <= akhir:
        b = peta.get(kursor)
        seri.append(
            {
                "tanggal": kursor,
                "omzet": (b["omzet"] or 0) if b else 0,
                "jumlah_transaksi": (b["jumlah_transaksi"] or 0) if b else 0,
            }
        )
        if harian:
            kursor += timedelta(days=1)
        else:
            kursor = date(kursor.year + (kursor.month == 12), kursor.month % 12 + 1, 1)
    return seri


def laporan_penjualan(*, periode, dari=None, sampai=None):
    awal, akhir, mulai, selesai = _batas(periode, dari, sampai)
    pesanan = Pesanan.objects.filter(
        status__in=STATUS_TERJUAL, dibuat__gte=mulai, dibuat__lt=selesai
    )
    total = pesanan.aggregate(omzet=Sum("total"), jumlah_transaksi=Count("pk"))
    omzet = total["omzet"] or 0
    jumlah = total["jumlah_transaksi"] or 0
    total_item = (
        ItemPesanan.objects.filter(pesanan__in=pesanan).aggregate(total=Sum("jumlah"))[
            "total"
        ]
        or 0
    )
    harian = (akhir - awal).days < BATAS_HARIAN_HARI

    return {
        "periode": periode,
        "dari": awal,
        "sampai": akhir,
        "omzet": omzet,
        "jumlah_transaksi": jumlah,
        # Rupiah integer; pembagian bulat disengaja (tanpa float).
        "rata_rata_transaksi": omzet // jumlah if jumlah else 0,
        "total_item": total_item,
        "granularitas": "harian" if harian else "bulanan",
        "grafik": _seri_grafik(pesanan, awal, akhir, harian),
    }


def produk_terlaris(*, periode, dari=None, sampai=None, kategori=None, urut="jumlah"):
    """Satu baris per varian, dihitung dari snapshot item pesanan yang terjual."""
    _, _, mulai, selesai = _batas(periode, dari, sampai)
    filter_ = _filter_item(mulai, selesai, kategori)

    urutan = "-omzet" if urut == "omzet" else "-jumlah_terjual"
    baris = (
        ItemPesanan.objects.filter(filter_)
        .values("varian_id")
        .annotate(
            jumlah_terjual=Sum("jumlah"),
            omzet=Sum(F("harga") * F("jumlah"), output_field=BigIntegerField()),
        )
        .order_by(urutan, "varian_id")
    )
    total_omzet = (
        ItemPesanan.objects.filter(filter_).aggregate(
            total=Sum(F("harga") * F("jumlah"), output_field=BigIntegerField())
        )["total"]
        or 0
    )
    return baris, total_omzet


def lengkapi_produk_terlaris(baris):
    """Tambahkan data varian (nama, SKU, foto) untuk satu halaman hasil agregat."""
    varian = Varian.objects.select_related("produk").prefetch_related("produk__foto")
    peta = varian.in_bulk([b["varian_id"] for b in baris])
    return [
        {
            "varian": peta[b["varian_id"]],
            "jumlah_terjual": b["jumlah_terjual"],
            "omzet": b["omzet"],
        }
        for b in baris
    ]


def nilai_stok(*, q="", kategori=""):
    """Valuasi memakai stok fisik x harga beli saat ini (bukan harga jual)."""
    # Query stok dibangun inventory.selectors agar qty_* tetap milik app inventory.
    qs = stok_berharga(kategori=kategori)
    if q:
        qs = qs.filter(
            Q(variant__sku__icontains=q) | Q(variant__produk__nama__icontains=q)
        )
    return qs


def ringkasan_nilai_stok(queryset):
    return _ringkasan_nilai_stok(queryset)


def stok_menipis(*, status="", q=""):
    """Tersedia <= minimum. `habis` = fisik 0; `kritis` = fisik ada tetapi terpesan penuh."""
    qs = stok_di_bawah_minimum()
    if status:
        qs = qs.filter(status_laporan=status)
    if q:
        qs = qs.filter(
            Q(variant__sku__icontains=q) | Q(variant__produk__nama__icontains=q)
        )
    return qs
