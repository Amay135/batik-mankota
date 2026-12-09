from django.db.models import Q

from .models import GoodsReceipt, PurchaseOrder, Supplier


def daftar_pemasok(*, q: str = "", aktif=None):
    qs = Supplier.objects.all()
    if q:
        qs = qs.filter(
            Q(nama__icontains=q) | Q(kontak__icontains=q) | Q(telepon__icontains=q)
        )
    if aktif is not None:
        qs = qs.filter(aktif=aktif)
    return qs.order_by("nama", "id")


def daftar_pesanan(*, q: str = "", status: str = "", supplier_id=None):
    qs = PurchaseOrder.objects.select_related("supplier").prefetch_related("items")
    if q:
        qs = qs.filter(Q(nomor__icontains=q) | Q(supplier__nama__icontains=q))
    if status:
        qs = qs.filter(status=status)
    if supplier_id:
        qs = qs.filter(supplier_id=supplier_id)
    return qs.order_by("-tanggal", "-id")


def detail_pesanan(pesanan_id: int) -> PurchaseOrder:
    return (
        PurchaseOrder.objects.select_related("supplier", "dibuat_oleh")
        .prefetch_related(
            "items__varian__produk",
            "penerimaan__items__item__varian__produk",
        )
        .get(pk=pesanan_id)
    )


def riwayat_penerimaan(pesanan_id: int):
    return (
        GoodsReceipt.objects.filter(pesanan_id=pesanan_id)
        .select_related("dibuat_oleh")
        .prefetch_related("items__item__varian__produk")
        .order_by("-tanggal", "-id")
    )


def nilai_pesanan(pesanan: PurchaseOrder) -> dict[str, int]:
    """Nilai PO, nilai diterima, dan sisa. Sisa PO ditutup/batal = dibatalkan."""
    items = list(pesanan.items.all())
    nilai_po = sum(item.qty * item.unit_cost for item in items)
    nilai_diterima = sum(item.qty_diterima * item.unit_cost for item in items)
    sisa = nilai_po - nilai_diterima
    dibatalkan = pesanan.status in (
        PurchaseOrder.Status.CLOSED,
        PurchaseOrder.Status.CANCELLED,
    )
    return {
        "nilai_po": nilai_po,
        "nilai_diterima": nilai_diterima,
        "nilai_belum_diterima": 0 if dibatalkan else sisa,
        "nilai_dibatalkan": sisa if dibatalkan else 0,
    }
