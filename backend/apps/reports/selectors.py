from datetime import date, datetime, time as jam, timedelta

from django.db.models import BigIntegerField, Count, F, Max, Q, Sum
from django.db.models.functions import TruncDate, TruncMonth
from django.utils import timezone

from apps.audit.models import AuditLog
from apps.catalog.models import Varian
from apps.finance.models import Expense
from apps.inventory.selectors import (
    hitung_stok_menipis_habis,
    ringkasan_nilai_stok as _ringkasan_nilai_stok,
    stok_berharga,
    stok_di_bawah_minimum,
)
from apps.orders.models import ItemPesanan, Pesanan
from apps.procurement.models import PurchaseOrder, PurchaseOrderItem, Supplier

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


# --- Laporan pengadaan & keuangan (tahap 7) ---------------------------------

# Draf belum menjadi pembelian; batal tidak dihitung. Nilai PO tetap bukan
# bukti pembayaran ke pemasok.
STATUS_PEMBELIAN = (
    PurchaseOrder.Status.SUBMITTED,
    PurchaseOrder.Status.PARTIAL,
    PurchaseOrder.Status.CLOSED,
    PurchaseOrder.Status.COMPLETED,
)
PECAHAN = (
    ("harian", "Harian"),
    ("mingguan", "Mingguan"),
    ("bulanan", "Bulanan"),
    ("tahunan", "Tahunan"),
)
CATATAN_KEUANGAN = [
    "Penjualan hanya berasal dari pesanan online berstatus dibayar, diproses, "
    "dikirim, atau selesai. Transaksi kasir belum tersimpan di sistem ini.",
    "Nilai PO adalah nilai seluruh item yang diajukan. Pembelian diterima "
    "menghitung qty diterima x harga beli; sisa PO yang ditutup dicatat sebagai "
    "dibatalkan, bukan pembelian.",
    "Nilai PO dan pembelian diterima bukan pembayaran ke pemasok; pembayaran "
    "supplier belum dicatat.",
    "Pengeluaran operasional hanya menghitung pengeluaran berstatus dikonfirmasi.",
    "Laba kotor dan arus kas tidak dihitung karena harga pokok saat penjualan "
    "dan pembayaran pemasok belum dicatat.",
]


def laporan_pengadaan(
    *, periode, dari=None, sampai=None, status="", supplier_id=None, q=""
):
    awal, akhir, _, _ = _batas(periode, dari, sampai)
    qs = (
        PurchaseOrder.objects.select_related("supplier")
        .prefetch_related("items")
        .filter(tanggal__gte=awal, tanggal__lte=akhir)
    )
    if status:
        qs = qs.filter(status=status)
    if supplier_id:
        qs = qs.filter(supplier_id=supplier_id)
    if q:
        qs = qs.filter(Q(nomor__icontains=q) | Q(supplier__nama__icontains=q))
    return qs.order_by("-tanggal", "-id")


def laporan_supplier(*, periode, dari=None, sampai=None, q=""):
    awal, akhir, _, _ = _batas(periode, dari, sampai)
    pembelian = Q(
        purchase_orders__tanggal__gte=awal,
        purchase_orders__tanggal__lte=akhir,
        purchase_orders__status__in=STATUS_PEMBELIAN,
    )
    qs = Supplier.objects.annotate(
        jumlah_transaksi=Count("purchase_orders", filter=pembelian),
        total_pembelian=Sum("purchase_orders__total", filter=pembelian),
        terakhir_pembelian=Max("purchase_orders__tanggal", filter=pembelian),
    )
    if q:
        qs = qs.filter(Q(nama__icontains=q) | Q(kontak__icontains=q))
    return qs.order_by("-total_pembelian", "nama", "id")


def laporan_pengeluaran(*, periode, dari=None, sampai=None, kategori="", q=""):
    """Hanya pengeluaran terkonfirmasi yang masuk laporan keuangan."""
    awal, akhir, _, _ = _batas(periode, dari, sampai)
    qs = Expense.objects.select_related("dibuat_oleh").filter(
        status=Expense.Status.CONFIRMED,
        tanggal__gte=awal,
        tanggal__lte=akhir,
    )
    if kategori:
        qs = qs.filter(kategori=kategori)
    if q:
        qs = qs.filter(Q(nomor__icontains=q) | Q(deskripsi__icontains=q))
    return qs.order_by("-tanggal", "-id")


def _tanggal_nilai(baris, field_tanggal, field_nilai):
    hasil = {}
    for b in baris:
        tanggal = b[field_tanggal]
        if isinstance(tanggal, datetime):
            tanggal = tanggal.date()
        hasil[tanggal] = b[field_nilai] or 0
    return hasil


def _kunci_pecahan(tanggal: date, pecahan: str) -> date:
    if pecahan == "mingguan":
        return tanggal - timedelta(days=tanggal.weekday())
    if pecahan == "bulanan":
        return tanggal.replace(day=1)
    if pecahan == "tahunan":
        return tanggal.replace(month=1, day=1)
    return tanggal


def _peta_pembelian(baris):
    """Pisahkan nilai PO, diterima, belum diterima, dan sisa yang dibatalkan."""
    hasil = {}
    for b in baris:
        tanggal = b["pesanan__tanggal"]
        nilai_po = b["nilai_po"] or 0
        diterima = b["nilai_diterima"] or 0
        sisa = nilai_po - diterima
        slot = hasil.setdefault(
            tanggal,
            {"nilai_po": 0, "diterima": 0, "belum": 0, "dibatalkan": 0},
        )
        slot["nilai_po"] += nilai_po
        slot["diterima"] += diterima
        if b["pesanan__status"] == PurchaseOrder.Status.CLOSED:
            slot["dibatalkan"] += sisa
        else:
            slot["belum"] += sisa
    return hasil


def ringkasan_keuangan(*, periode, dari=None, sampai=None, pecahan="auto"):
    """Ringkasan dari sumber aktual; tidak mengarang angka yang belum ada."""
    awal, akhir, mulai, selesai = _batas(periode, dari, sampai)
    if pecahan == "auto":
        pecahan = "harian" if (akhir - awal).days < BATAS_HARIAN_HARI else "bulanan"
    tz = timezone.get_current_timezone()

    penjualan = _tanggal_nilai(
        Pesanan.objects.filter(
            status__in=STATUS_TERJUAL, dibuat__gte=mulai, dibuat__lt=selesai
        )
        .annotate(tanggal_lokal=TruncDate("dibuat", tzinfo=tz))
        .values("tanggal_lokal")
        .annotate(nilai=Sum("total")),
        "tanggal_lokal",
        "nilai",
    )
    pembelian = _peta_pembelian(
        PurchaseOrderItem.objects.filter(
            pesanan__status__in=STATUS_PEMBELIAN,
            pesanan__tanggal__gte=awal,
            pesanan__tanggal__lte=akhir,
        )
        .values("pesanan__tanggal", "pesanan__status")
        .annotate(
            nilai_po=Sum(F("qty") * F("unit_cost"), output_field=BigIntegerField()),
            nilai_diterima=Sum(
                F("qty_diterima") * F("unit_cost"), output_field=BigIntegerField()
            ),
        )
    )
    pengeluaran = _tanggal_nilai(
        Expense.objects.filter(
            status=Expense.Status.CONFIRMED,
            tanggal__gte=awal,
            tanggal__lte=akhir,
        )
        .values("tanggal")
        .annotate(nilai=Sum("nominal")),
        "tanggal",
        "nilai",
    )

    # Gabungkan ke bucket pecahan yang dipilih; bucket kosong diisi nol.
    bucket = {}
    kursor = awal
    while kursor <= akhir:
        kunci = _kunci_pecahan(kursor, pecahan)
        baris = bucket.setdefault(
            kunci,
            {
                "tanggal": kunci,
                "penjualan": 0,
                "nilai_po": 0,
                "pembelian_diterima": 0,
                "pembelian_belum_diterima": 0,
                "pembelian_dibatalkan": 0,
                "pengeluaran": 0,
            },
        )
        baris["penjualan"] += penjualan.get(kursor, 0)
        beli = pembelian.get(kursor)
        if beli:
            baris["nilai_po"] += beli["nilai_po"]
            baris["pembelian_diterima"] += beli["diterima"]
            baris["pembelian_belum_diterima"] += beli["belum"]
            baris["pembelian_dibatalkan"] += beli["dibatalkan"]
        baris["pengeluaran"] += pengeluaran.get(kursor, 0)
        kursor += timedelta(days=1)

    seri = [bucket[kunci] for kunci in sorted(bucket)]
    total_penjualan = sum(b["penjualan"] for b in seri)
    total_nilai_po = sum(b["nilai_po"] for b in seri)
    total_diterima = sum(b["pembelian_diterima"] for b in seri)
    total_belum = sum(b["pembelian_belum_diterima"] for b in seri)
    total_dibatalkan = sum(b["pembelian_dibatalkan"] for b in seri)
    total_pengeluaran = sum(b["pengeluaran"] for b in seri)

    return {
        "periode": periode,
        "dari": awal,
        "sampai": akhir,
        "pecahan": pecahan,
        "penjualan": total_penjualan,
        "nilai_po": total_nilai_po,
        "pembelian_diterima": total_diterima,
        "pembelian_belum_diterima": total_belum,
        "pembelian_dibatalkan": total_dibatalkan,
        "pengeluaran_operasional": total_pengeluaran,
        "pemasukan_tercatat": total_penjualan,
        "pengeluaran_tercatat": total_pengeluaran,
        # HPP saat penjualan belum disimpan; jangan mengarang laba.
        "laba_kotor": None,
        "arus_kas": None,
        "catatan": CATATAN_KEUANGAN,
        "grafik": seri,
    }
