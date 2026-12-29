from datetime import date, datetime, time as jam, timedelta
from decimal import Decimal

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
from apps.pos.models import CashExpense, CashShift
from apps.pos.selectors import rekap_shift_batch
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
    pesanan_hari = Pesanan.objects.filter(
        channel=Pesanan.Channel.ONLINE, dibuat__date=hari
    )
    pesanan_terjual = pesanan_hari.filter(status__in=STATUS_TERJUAL)

    stok = hitung_stok_menipis_habis()

    return {
        "tanggal": hari,
        "penjualan_hari_ini": pesanan_terjual.aggregate(total=Sum("total"))["total"]
        or 0,
        # Semua pesanan yang dibuat hari ini, termasuk yang belum dibayar.
        "pesanan_hari_ini": pesanan_hari.count(),
        "pesanan_menunggu_pembayaran": Pesanan.objects.filter(
            channel=Pesanan.Channel.ONLINE, status=Pesanan.Status.MENUNGGU
        ).count(),
        "produk_terjual_hari_ini": ItemPesanan.objects.filter(
            pesanan__channel=Pesanan.Channel.ONLINE,
            pesanan__dibuat__date=hari,
            pesanan__status__in=STATUS_TERJUAL,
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
        pesanan__channel=Pesanan.Channel.ONLINE,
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
        channel=Pesanan.Channel.ONLINE,
        status__in=STATUS_TERJUAL,
        dibuat__gte=mulai,
        dibuat__lt=selesai,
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


# --- Laporan penjualan gabungan POS + online (tahap 4) ---------------------

LABEL_METODE_POS = {
    Pesanan.Metode.TUNAI: "Tunai",
    Pesanan.Metode.QRIS: "QRIS",
    Pesanan.Metode.TRANSFER: "Transfer Bank",
}
LABEL_STATUS_BAYAR = {
    "lunas": "Lunas",
    "menunggu": "Belum dibayar",
    "batal": "Dibatalkan",
}
METODE_PEMBAYARAN_RINGKAS = (
    (Pesanan.Channel.POS, Pesanan.Metode.TUNAI, "Tunai POS"),
    (Pesanan.Channel.POS, Pesanan.Metode.QRIS, "QRIS POS"),
    (Pesanan.Channel.POS, Pesanan.Metode.TRANSFER, "Transfer Bank POS"),
    (Pesanan.Channel.ONLINE, "midtrans", "Online (Midtrans)"),
)


def status_bayar(status: str) -> str:
    if status in STATUS_TERJUAL:
        return "lunas"
    if status == Pesanan.Status.BATAL:
        return "batal"
    return "menunggu"


def _filter_pesanan(qs, *, channel="", metode_bayar="", status_bayar="", q=""):
    if channel:
        qs = qs.filter(channel=channel)
    if metode_bayar:
        if metode_bayar == "midtrans":
            qs = qs.filter(channel=Pesanan.Channel.ONLINE)
        else:
            # Filter metode POS: pembayaran online tidak ikut terkategori POS.
            qs = qs.filter(channel=Pesanan.Channel.POS, metode_bayar=metode_bayar)
    if status_bayar == "lunas":
        qs = qs.filter(status__in=STATUS_TERJUAL)
    elif status_bayar == "menunggu":
        qs = qs.filter(status=Pesanan.Status.MENUNGGU)
    elif status_bayar == "batal":
        qs = qs.filter(status=Pesanan.Status.BATAL)
    if q:
        qs = qs.filter(nomor__icontains=q)
    return qs


def _kunci_metode(channel: str, metode: str) -> tuple[str, str]:
    # Semua pembayaran online digabung sebagai Midtrans agar tidak tertukar dengan POS.
    if channel == Pesanan.Channel.ONLINE:
        return Pesanan.Channel.ONLINE, "midtrans"
    return channel, metode


def _ringkasan_metode(baris) -> list[dict]:
    urutan = []
    buckets = {}
    for channel, metode, label in METODE_PEMBAYARAN_RINGKAS:
        kunci = (channel, metode)
        urutan.append(kunci)
        buckets[kunci] = {
            "channel": channel,
            "metode_bayar": metode,
            "label": label,
            "jumlah_berhasil": 0,
            "total_nominal": 0,
            "jumlah_belum_dibayar": 0,
            "jumlah_dibatalkan": 0,
        }
    for b in baris:
        kunci = _kunci_metode(b["channel"], b["metode_bayar"])
        if kunci not in buckets:
            urutan.append(kunci)
            channel, metode = kunci
            buckets[kunci] = {
                "channel": channel,
                "metode_bayar": metode or "lainnya",
                "label": f"POS {metode or 'lainnya'}",
                "jumlah_berhasil": 0,
                "total_nominal": 0,
                "jumlah_belum_dibayar": 0,
                "jumlah_dibatalkan": 0,
            }
        slot = buckets[kunci]
        if b["status"] in STATUS_TERJUAL:
            slot["jumlah_berhasil"] += b["jumlah"]
            slot["total_nominal"] += b["nominal"] or 0
        elif b["status"] == Pesanan.Status.MENUNGGU:
            slot["jumlah_belum_dibayar"] += b["jumlah"]
        elif b["status"] == Pesanan.Status.BATAL:
            slot["jumlah_dibatalkan"] += b["jumlah"]
    return [buckets[kunci] for kunci in urutan]


def _seri_grafik_channel(queryset, awal, akhir, harian):
    tz = timezone.get_current_timezone()
    lubang = (
        TruncDate("dibuat", tzinfo=tz) if harian else TruncMonth("dibuat", tzinfo=tz)
    )
    baris = (
        queryset.annotate(lubang=lubang)
        .values("lubang", "channel")
        .annotate(omzet=Sum("total"), jumlah=Count("pk"))
    )
    peta = {}
    for b in baris:
        tanggal = (
            b["lubang"].date() if isinstance(b["lubang"], datetime) else b["lubang"]
        )
        kunci = tanggal if harian else tanggal.replace(day=1)
        slot = peta.setdefault(kunci, {"POS": [0, 0], "ONLINE": [0, 0]})
        if b["channel"] in slot:
            slot[b["channel"]][0] += b["omzet"] or 0
            slot[b["channel"]][1] += b["jumlah"] or 0

    seri = []
    kursor = awal if harian else awal.replace(day=1)
    while kursor <= akhir:
        slot = peta.get(kursor, {"POS": [0, 0], "ONLINE": [0, 0]})
        seri.append(
            {
                "tanggal": kursor,
                "omzet_pos": slot["POS"][0],
                "omzet_online": slot["ONLINE"][0],
                "jumlah_transaksi_pos": slot["POS"][1],
                "jumlah_transaksi_online": slot["ONLINE"][1],
            }
        )
        if harian:
            kursor += timedelta(days=1)
        else:
            kursor = date(kursor.year + (kursor.month == 12), kursor.month % 12 + 1, 1)
    return seri


def _margin_persen(laba: int, omzet_produk: int):
    if omzet_produk <= 0:
        return None
    return (Decimal(laba) * Decimal(100) / Decimal(omzet_produk)).quantize(
        Decimal("0.01")
    )


def baris_transaksi_gabungan(daftar) -> list[dict]:
    """Satu baris transaksi tanpa data pribadi pembeli; item sudah di-prefetch."""
    rows = []
    for p in daftar:
        items = list(p.item.all())
        bayar = status_bayar(p.status)
        rows.append(
            {
                "nomor": p.nomor,
                "channel": p.channel,
                "channel_label": p.get_channel_display(),
                "status": p.status,
                "status_label": p.get_status_display(),
                "status_bayar": bayar,
                "status_bayar_label": LABEL_STATUS_BAYAR[bayar],
                "metode_bayar": "midtrans"
                if p.channel == Pesanan.Channel.ONLINE
                else p.metode_bayar,
                "metode_label": "Online (Midtrans)"
                if p.channel == Pesanan.Channel.ONLINE
                else LABEL_METODE_POS.get(p.metode_bayar, p.metode_bayar),
                "dibuat": p.dibuat,
                "dibayar_pada": p.dibayar_pada,
                "kasir": (p.kasir.nama_lengkap or p.kasir.email)
                if p.kasir_id
                else None,
                "subtotal": p.subtotal,
                "diskon": p.diskon,
                "ongkir": p.ongkir,
                "promo_ongkir": p.promo_ongkir,
                "total": p.total,
                "jumlah_item": sum(i.jumlah for i in items),
                # Snapshot HPP 0 dianggap belum tersedia (data lama/harga beli kosong).
                "hpp_lengkap": all(i.unit_cost > 0 for i in items),
            }
        )
    return rows


def laporan_penjualan_gabungan(
    *,
    periode,
    dari=None,
    sampai=None,
    channel="",
    metode_bayar="",
    status_bayar="",
    q="",
) -> dict:
    """Laporan penjualan POS + online dari satu sumber `orders.Pesanan`.

    Omzet = SUM(total) transaksi lunas (memuat ongkir bersih). Laba kotor dihitung
    dari snapshot item: SUM(harga x jumlah) - SUM(unit_cost x jumlah).
    """
    awal, akhir, mulai, selesai = _batas(periode, dari, sampai)
    base = _filter_pesanan(
        Pesanan.objects.filter(dibuat__gte=mulai, dibuat__lt=selesai),
        channel=channel,
        metode_bayar=metode_bayar,
        status_bayar=status_bayar,
        q=q,
    )
    paid = base.filter(status__in=STATUS_TERJUAL)

    jumlah = base.aggregate(
        total_transaksi=Count("pk"),
        jumlah_transaksi_pos=Count("pk", filter=Q(channel=Pesanan.Channel.POS)),
        jumlah_transaksi_online=Count("pk", filter=Q(channel=Pesanan.Channel.ONLINE)),
        jumlah_belum_dibayar=Count("pk", filter=Q(status=Pesanan.Status.MENUNGGU)),
        jumlah_dibatalkan=Count("pk", filter=Q(status=Pesanan.Status.BATAL)),
    )
    omzet = paid.aggregate(
        omzet=Sum("total"),
        omzet_pos=Sum("total", filter=Q(channel=Pesanan.Channel.POS)),
        omzet_online=Sum("total", filter=Q(channel=Pesanan.Channel.ONLINE)),
        total_diskon=Sum("diskon"),
        total_ongkir=Sum("ongkir"),
        total_promo_ongkir=Sum("promo_ongkir"),
    )
    item = ItemPesanan.objects.filter(pesanan__in=paid).aggregate(
        total_item=Sum("jumlah"),
        omzet_produk=Sum(F("harga") * F("jumlah"), output_field=BigIntegerField()),
        total_hpp=Sum(F("unit_cost") * F("jumlah"), output_field=BigIntegerField()),
        item_tanpa_hpp=Count("id", filter=Q(unit_cost=0)),
        transaksi_tanpa_hpp=Count("pesanan_id", distinct=True, filter=Q(unit_cost=0)),
    )
    omzet_produk = item["omzet_produk"] or 0
    total_hpp = item["total_hpp"] or 0
    laba_kotor = omzet_produk - total_hpp
    harian = (akhir - awal).days < BATAS_HARIAN_HARI
    metode = base.values("channel", "metode_bayar", "status").annotate(
        jumlah=Count("pk"), nominal=Sum("total")
    )

    return {
        "periode": periode,
        "dari": awal,
        "sampai": akhir,
        "granularitas": "harian" if harian else "bulanan",
        "ringkasan": {
            **{k: v or 0 for k, v in jumlah.items()},
            "omzet": omzet["omzet"] or 0,
            "omzet_pos": omzet["omzet_pos"] or 0,
            "omzet_online": omzet["omzet_online"] or 0,
            "total_item": item["total_item"] or 0,
            "omzet_produk": omzet_produk,
            "total_diskon": omzet["total_diskon"] or 0,
            "total_ongkir": omzet["total_ongkir"] or 0,
            "total_promo_ongkir": omzet["total_promo_ongkir"] or 0,
            "ongkir_bersih": (omzet["total_ongkir"] or 0)
            - (omzet["total_promo_ongkir"] or 0),
            "total_hpp": total_hpp,
            "laba_kotor": laba_kotor,
            "margin_persen": _margin_persen(laba_kotor, omzet_produk),
            "hpp_lengkap": (item["item_tanpa_hpp"] or 0) == 0,
            "item_tanpa_hpp": item["item_tanpa_hpp"] or 0,
            "transaksi_tanpa_hpp": item["transaksi_tanpa_hpp"] or 0,
        },
        "grafik": _seri_grafik_channel(paid, awal, akhir, harian),
        "metode_pembayaran": _ringkasan_metode(metode),
        "transaksi": base.select_related("kasir")
        .prefetch_related("item")
        .order_by("-dibuat", "-id"),
    }


# --- Rekonsiliasi shift kasir (tahap 4) -------------------------------------


def filter_shift_rekonsiliasi(*, periode, dari=None, sampai=None, status=""):
    _, _, mulai, selesai = _batas(periode, dari, sampai)
    qs = CashShift.objects.select_related("employee").filter(
        opened_at__gte=mulai, opened_at__lt=selesai
    )
    if status == "terbuka":
        qs = qs.filter(is_open=True)
    elif status == "tertutup":
        qs = qs.filter(is_open=False)
    return qs.order_by("-opened_at", "-id")


def _baris_rekonsiliasi(shift: CashShift, rekap: dict) -> dict:
    return {
        "id": shift.pk,
        "kasir": shift.holder_name,
        "status": "terbuka" if shift.is_open else "tertutup",
        "status_label": "Terbuka" if shift.is_open else "Ditutup",
        "dibuka": shift.opened_at,
        "ditutup": shift.closed_at,
        **rekap,
    }


def lengkapi_rekonsiliasi_shift(shifts) -> list[dict]:
    daftar = list(shifts)
    rekap = rekap_shift_batch(daftar)
    return [_baris_rekonsiliasi(s, rekap[s.pk]) for s in daftar]


def detail_rekonsiliasi_shift(shift: CashShift) -> dict:
    data = _baris_rekonsiliasi(shift, rekap_shift_batch([shift])[shift.pk])
    transaksi = Pesanan.objects.filter(
        channel=Pesanan.Channel.POS, shift=shift, status=Pesanan.Status.DIBAYAR
    ).order_by("dibuat", "id")
    data["transaksi"] = [
        {
            "nomor": p.nomor,
            "dibuat": p.dibuat,
            "metode_bayar": p.metode_bayar,
            "metode_label": LABEL_METODE_POS.get(p.metode_bayar, p.metode_bayar),
            "total": p.total,
        }
        for p in transaksi
    ]
    data["pengeluaran"] = [
        {
            "id": e.pk,
            "waktu": e.created_at,
            "jumlah": e.amount,
            "keterangan": e.description,
        }
        for e in CashExpense.objects.filter(shift=shift).order_by("created_at", "id")
    ]
    return data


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
    "Penjualan mencakup pesanan online dan transaksi kasir (POS) berstatus "
    "dibayar, diproses, dikirim, atau selesai. Pesanan menunggu pembayaran dan "
    "dibatalkan tidak dihitung.",
    "Nilai PO adalah nilai seluruh item yang diajukan. Pembelian diterima "
    "menghitung qty diterima x harga beli; sisa PO yang ditutup dicatat sebagai "
    "dibatalkan, bukan pembelian.",
    "Nilai PO dan pembelian diterima bukan pembayaran ke pemasok; pembayaran "
    "supplier belum dicatat.",
    "Pengeluaran operasional hanya menghitung pengeluaran berstatus dikonfirmasi.",
    "Penjualan memuat ongkir bersih setelah promo ongkir; ongkir tidak dihitung "
    "sebagai pendapatan produk.",
    "Laba kotor = total penjualan item (harga jual snapshot x jumlah) - total HPP "
    "(snapshot unit_cost x jumlah) dari transaksi lunas. Item dengan snapshot HPP "
    "0 dianggap belum tersedia dan tidak diganti harga modal produk saat ini.",
    "Arus kas belum tersedia karena saldo akun kas/bank dan pembayaran pemasok "
    "belum dicatat.",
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

    penjualan_qs = Pesanan.objects.filter(
        status__in=STATUS_TERJUAL, dibuat__gte=mulai, dibuat__lt=selesai
    )

    def _penjualan_channel(channel):
        return _tanggal_nilai(
            penjualan_qs.filter(channel=channel)
            .annotate(tanggal_lokal=TruncDate("dibuat", tzinfo=tz))
            .values("tanggal_lokal")
            .annotate(nilai=Sum("total")),
            "tanggal_lokal",
            "nilai",
        )

    penjualan_pos = _penjualan_channel(Pesanan.Channel.POS)
    penjualan_online = _penjualan_channel(Pesanan.Channel.ONLINE)
    hpp_item = ItemPesanan.objects.filter(pesanan__in=penjualan_qs).aggregate(
        omzet_produk=Sum(F("harga") * F("jumlah"), output_field=BigIntegerField()),
        total_hpp=Sum(F("unit_cost") * F("jumlah"), output_field=BigIntegerField()),
        item_tanpa_hpp=Count("id", filter=Q(unit_cost=0)),
        transaksi_tanpa_hpp=Count("pesanan_id", distinct=True, filter=Q(unit_cost=0)),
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
                "penjualan_pos": 0,
                "penjualan_online": 0,
                "nilai_po": 0,
                "pembelian_diterima": 0,
                "pembelian_belum_diterima": 0,
                "pembelian_dibatalkan": 0,
                "pengeluaran": 0,
            },
        )
        pos = penjualan_pos.get(kursor, 0)
        online = penjualan_online.get(kursor, 0)
        baris["penjualan_pos"] += pos
        baris["penjualan_online"] += online
        baris["penjualan"] += pos + online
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
    total_penjualan_pos = sum(b["penjualan_pos"] for b in seri)
    total_penjualan_online = sum(b["penjualan_online"] for b in seri)
    total_nilai_po = sum(b["nilai_po"] for b in seri)
    total_diterima = sum(b["pembelian_diterima"] for b in seri)
    total_belum = sum(b["pembelian_belum_diterima"] for b in seri)
    total_dibatalkan = sum(b["pembelian_dibatalkan"] for b in seri)
    total_pengeluaran = sum(b["pengeluaran"] for b in seri)
    omzet_produk = hpp_item["omzet_produk"] or 0
    total_hpp = hpp_item["total_hpp"] or 0
    laba_kotor = omzet_produk - total_hpp

    return {
        "periode": periode,
        "dari": awal,
        "sampai": akhir,
        "pecahan": pecahan,
        "penjualan": total_penjualan,
        "penjualan_pos": total_penjualan_pos,
        "penjualan_online": total_penjualan_online,
        "nilai_po": total_nilai_po,
        "pembelian_diterima": total_diterima,
        "pembelian_belum_diterima": total_belum,
        "pembelian_dibatalkan": total_dibatalkan,
        "pengeluaran_operasional": total_pengeluaran,
        "pemasukan_tercatat": total_penjualan,
        "pengeluaran_tercatat": total_pengeluaran,
        "omzet_produk": omzet_produk,
        "total_hpp": total_hpp,
        "laba_kotor": laba_kotor,
        "margin_persen": _margin_persen(laba_kotor, omzet_produk),
        "hpp_lengkap": (hpp_item["item_tanpa_hpp"] or 0) == 0,
        "item_tanpa_hpp": hpp_item["item_tanpa_hpp"] or 0,
        "transaksi_tanpa_hpp": hpp_item["transaksi_tanpa_hpp"] or 0,
        "arus_kas": None,
        "catatan": CATATAN_KEUANGAN,
        "grafik": seri,
    }
