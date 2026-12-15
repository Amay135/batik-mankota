from django.db.models import Q

from .models import Expense


def daftar_pengeluaran(
    *, q: str = "", kategori: str = "", status: str = "", dari=None, sampai=None
):
    qs = Expense.objects.select_related("dibuat_oleh", "dikonfirmasi_oleh")
    if q:
        qs = qs.filter(Q(nomor__icontains=q) | Q(deskripsi__icontains=q))
    if kategori:
        qs = qs.filter(kategori=kategori)
    if status:
        qs = qs.filter(status=status)
    if dari:
        qs = qs.filter(tanggal__gte=dari)
    if sampai:
        qs = qs.filter(tanggal__lte=sampai)
    return qs.order_by("-tanggal", "-id")
