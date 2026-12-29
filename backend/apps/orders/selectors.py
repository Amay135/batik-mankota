from django.db.models import Count, Q, QuerySet

from . import services
from .models import Pesanan


def _online() -> QuerySet[Pesanan]:
    # Transaksi POS tidak pernah tampil di dashboard pesanan marketplace.
    return Pesanan.objects.filter(channel=Pesanan.Channel.ONLINE)


def daftar_pesanan_online(
    *,
    q: str = "",
    status: str = "",
    status_bayar: str = "",
    status_kirim: str = "",
    status_refund: str = "",
    dari=None,
    sampai=None,
) -> QuerySet[Pesanan]:
    qs = _online().order_by("-dibuat", "-id")
    if q:
        qs = qs.filter(Q(nomor__icontains=q) | Q(nama_lengkap__icontains=q))
    if status:
        qs = qs.filter(status=status)
    if status_bayar == "lunas":
        qs = qs.filter(
            Q(status__in=services.STATUS_LUNAS) | Q(dibayar_pada__isnull=False)
        )
    elif status_bayar == "menunggu":
        qs = qs.filter(status=Pesanan.Status.MENUNGGU, dibayar_pada__isnull=True)
    elif status_bayar == "batal":
        qs = qs.filter(status=Pesanan.Status.BATAL)
    if status_kirim == "belum":
        qs = qs.filter(status_kirim="", biteship_order_id="")
    elif status_kirim:
        qs = qs.filter(status_kirim=status_kirim)
    if status_refund == "perlu":
        qs = qs.filter(perlu_refund=True, refund_selesai_pada__isnull=True)
    elif status_refund == "selesai":
        qs = qs.filter(perlu_refund=True, refund_selesai_pada__isnull=False)
    if dari:
        qs = qs.filter(dibuat__date__gte=dari)
    if sampai:
        qs = qs.filter(dibuat__date__lte=sampai)
    return qs


def detail_pesanan_online() -> QuerySet[Pesanan]:
    return (
        _online()
        .select_related("user", "pelanggan", "refund_diproses_oleh")
        .prefetch_related("item", "riwayat__aktor")
    )


def ringkasan_pesanan_online() -> dict:
    return _online().aggregate(
        total=Count("id"),
        menunggu_pembayaran=Count("id", filter=Q(status=Pesanan.Status.MENUNGGU)),
        perlu_diproses=Count(
            "id",
            filter=Q(status__in=[Pesanan.Status.DIBAYAR, Pesanan.Status.DIPROSES]),
        ),
        dalam_pengiriman=Count("id", filter=Q(status=Pesanan.Status.DIKIRIM)),
        selesai=Count("id", filter=Q(status=Pesanan.Status.SELESAI)),
    )
