from django.db import transaction
from django.utils import timezone

from apps.audit.models import AuditLog
from apps.audit.services import catat
from apps.inventory.services import add_stock

from .models import GoodsReceipt, GoodsReceiptItem, PurchaseOrder, PurchaseOrderItem


class PengadaanError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


def _validasi_keuangan(nilai: int, label: str) -> None:
    if not isinstance(nilai, int) or nilai <= 0:
        raise PengadaanError(
            "NILAI_TIDAK_VALID", f"{label} harus bilangan bulat lebih dari 0."
        )


def _validasi_items(items) -> list[tuple[int, int, int]]:
    """items = [(varian_id, qty, unit_cost)] tanpa duplikat varian."""
    hasil = []
    terlihat = set()
    for varian_id, qty, unit_cost in items:
        _validasi_keuangan(qty, "Jumlah")
        _validasi_keuangan(unit_cost, "Harga beli")
        vid = int(varian_id)
        if vid in terlihat:
            raise PengadaanError(
                "VARIAN_DUPLIKAT", "Satu varian hanya boleh muncul sekali."
            )
        terlihat.add(vid)
        hasil.append((vid, qty, unit_cost))
    if not hasil:
        raise PengadaanError("ITEM_KOSONG", "Pengadaan membutuhkan minimal satu item.")
    return hasil


def _nomor(model, prefix: str, tanggal, pk: int) -> str:
    return f"{prefix}-{tanggal:%Y%m%d}-{pk:04d}"


@transaction.atomic
def buat_pesanan(*, supplier, tanggal, items, catatan: str, actor) -> PurchaseOrder:
    if not supplier.aktif:
        raise PengadaanError(
            "PEMASOK_NONAKTIF", "Pemasok tidak aktif dan tidak bisa dipakai."
        )
    daftar = _validasi_items(items)
    pesanan = PurchaseOrder.objects.create(
        supplier=supplier,
        tanggal=tanggal or timezone.localdate(),
        catatan=catatan.strip(),
        dibuat_oleh=actor,
    )
    pesanan.nomor = _nomor(PurchaseOrder, "PO", pesanan.tanggal, pesanan.pk)
    PurchaseOrderItem.objects.bulk_create(
        [
            PurchaseOrderItem(
                pesanan=pesanan, varian_id=vid, qty=qty, unit_cost=unit_cost
            )
            for vid, qty, unit_cost in daftar
        ]
    )
    pesanan.total = sum(qty * unit_cost for _, qty, unit_cost in daftar)
    pesanan.save(update_fields=["nomor", "total"])
    catat(
        actor=actor,
        action=AuditLog.Action.PURCHASE_ORDER_CHANGE,
        entity="purchase_order",
        entity_id=pesanan.pk,
        after={"nomor": pesanan.nomor, "total": pesanan.total},
    )
    return pesanan


@transaction.atomic
def ubah_pesanan(
    pesanan_id: int, *, supplier=None, tanggal=None, catatan=None, items=None, actor
) -> PurchaseOrder:
    pesanan = PurchaseOrder.objects.select_for_update().get(pk=pesanan_id)
    if pesanan.status != PurchaseOrder.Status.DRAFT:
        raise PengadaanError(
            "PESANAN_TIDAK_DAPAT_DIEDIT",
            "Hanya pengadaan berstatus draf yang dapat diubah.",
        )
    if supplier is not None:
        if not supplier.aktif:
            raise PengadaanError(
                "PEMASOK_NONAKTIF", "Pemasok tidak aktif dan tidak bisa dipakai."
            )
        pesanan.supplier = supplier
    if tanggal is not None:
        pesanan.tanggal = tanggal
    if catatan is not None:
        pesanan.catatan = catatan.strip()

    if items is not None:
        daftar = _validasi_items(items)
        PurchaseOrderItem.objects.filter(pesanan=pesanan).delete()
        PurchaseOrderItem.objects.bulk_create(
            [
                PurchaseOrderItem(
                    pesanan=pesanan, varian_id=vid, qty=qty, unit_cost=unit_cost
                )
                for vid, qty, unit_cost in daftar
            ]
        )
        pesanan.total = sum(qty * unit_cost for _, qty, unit_cost in daftar)

    pesanan.save()
    catat(
        actor=actor,
        action=AuditLog.Action.PURCHASE_ORDER_CHANGE,
        entity="purchase_order",
        entity_id=pesanan.pk,
        after={"nomor": pesanan.nomor, "total": pesanan.total},
    )
    return pesanan


@transaction.atomic
def ajukan_pesanan(pesanan_id: int, *, actor) -> PurchaseOrder:
    pesanan = PurchaseOrder.objects.select_for_update().get(pk=pesanan_id)
    if pesanan.status != PurchaseOrder.Status.DRAFT:
        raise PengadaanError(
            "STATUS_TIDAK_VALID", "Hanya pengadaan draf yang dapat diajukan."
        )
    pesanan.status = PurchaseOrder.Status.SUBMITTED
    pesanan.save(update_fields=["status", "diperbarui"])
    catat(
        actor=actor,
        action=AuditLog.Action.PURCHASE_ORDER_CHANGE,
        entity="purchase_order",
        entity_id=pesanan.pk,
        before={"status": PurchaseOrder.Status.DRAFT},
        after={"status": pesanan.status},
    )
    return pesanan


@transaction.atomic
def batalkan_pesanan(pesanan_id: int, *, actor) -> PurchaseOrder:
    pesanan = PurchaseOrder.objects.select_for_update().get(pk=pesanan_id)
    if pesanan.status not in (
        PurchaseOrder.Status.DRAFT,
        PurchaseOrder.Status.SUBMITTED,
    ):
        raise PengadaanError(
            "PESANAN_TIDAK_DAPAT_DIBATALKAN",
            "Pengadaan yang sudah menerima barang tidak dapat dibatalkan.",
        )
    sebelum = pesanan.status
    pesanan.status = PurchaseOrder.Status.CANCELLED
    pesanan.save(update_fields=["status", "diperbarui"])
    catat(
        actor=actor,
        action=AuditLog.Action.PURCHASE_ORDER_CHANGE,
        entity="purchase_order",
        entity_id=pesanan.pk,
        before={"status": sebelum},
        after={"status": pesanan.status},
    )
    return pesanan


@transaction.atomic
def tutup_pesanan(pesanan_id: int, *, actor) -> PurchaseOrder:
    """Tutup sisa PO yang diterima sebagian tanpa mengubah histori penerimaan."""
    pesanan = PurchaseOrder.objects.select_for_update().get(pk=pesanan_id)
    if pesanan.status != PurchaseOrder.Status.PARTIAL:
        raise PengadaanError(
            "STATUS_TIDAK_VALID",
            "Hanya pengadaan yang diterima sebagian dapat ditutup sisanya.",
        )
    pesanan.status = PurchaseOrder.Status.CLOSED
    pesanan.save(update_fields=["status", "diperbarui"])
    catat(
        actor=actor,
        action=AuditLog.Action.PURCHASE_ORDER_CHANGE,
        entity="purchase_order",
        entity_id=pesanan.pk,
        before={"status": PurchaseOrder.Status.PARTIAL},
        after={"status": pesanan.status},
    )
    return pesanan


@transaction.atomic
def terima_barang(
    pesanan_id: int, items, *, tanggal=None, catatan: str = "", actor
) -> GoodsReceipt:
    """Catat penerimaan; satu-satunya jalur yang menambah stok dari pengadaan."""
    pesanan = PurchaseOrder.objects.select_for_update().get(pk=pesanan_id)
    if pesanan.status not in (
        PurchaseOrder.Status.SUBMITTED,
        PurchaseOrder.Status.PARTIAL,
    ):
        raise PengadaanError(
            "PESANAN_BELUM_DIAJUKAN",
            "Pengadaan harus berstatus diajukan sebelum barang diterima.",
        )

    item_tersedia = {
        item.pk: item
        for item in pesanan.items.select_for_update().order_by("varian_id")
    }
    rencana = []
    terlihat = set()
    for item_id, qty in items:
        _validasi_keuangan(qty, "Jumlah diterima")
        iid = int(item_id)
        if iid in terlihat:
            raise PengadaanError(
                "ITEM_DUPLIKAT", "Satu item hanya boleh diterima sekali per penerimaan."
            )
        terlihat.add(iid)
        item = item_tersedia.get(iid)
        if item is None:
            raise PengadaanError(
                "ITEM_TIDAK_DITEMUKAN", "Item bukan bagian dari pengadaan ini."
            )
        if qty > item.sisa:
            raise PengadaanError(
                "QTY_MELEBIHI_SISA",
                f"Jumlah diterima melebihi sisa pesanan ({item.sisa}).",
            )
        rencana.append((item, qty))
    if not rencana:
        raise PengadaanError("ITEM_KOSONG", "Penerimaan membutuhkan minimal satu item.")

    penerimaan = GoodsReceipt.objects.create(
        pesanan=pesanan,
        tanggal=tanggal or timezone.localdate(),
        catatan=catatan.strip(),
        dibuat_oleh=actor,
    )
    penerimaan.nomor = _nomor(GoodsReceipt, "GR", penerimaan.tanggal, penerimaan.pk)
    penerimaan.save(update_fields=["nomor"])

    # Urut varian agar penguncian stok konsisten dan bebas deadlock.
    for item, qty in sorted(rencana, key=lambda x: x[0].varian_id):
        add_stock(
            item.varian_id,
            qty,
            actor=actor,
            ref_type="purchase_order",
            ref_id=pesanan.pk,
            note=f"Penerimaan {penerimaan.nomor}"[:255],
        )
        item.qty_diterima += qty
        item.save(update_fields=["qty_diterima"])

    GoodsReceiptItem.objects.bulk_create(
        [
            GoodsReceiptItem(penerimaan=penerimaan, item=item, qty=qty)
            for item, qty in rencana
        ]
    )

    semua_diterima = all(
        item.qty_diterima >= item.qty for item in item_tersedia.values()
    )
    pesanan.status = (
        PurchaseOrder.Status.COMPLETED
        if semua_diterima
        else PurchaseOrder.Status.PARTIAL
    )
    pesanan.save(update_fields=["status", "diperbarui"])
    catat(
        actor=actor,
        action=AuditLog.Action.GOODS_RECEIVED,
        entity="purchase_order",
        entity_id=pesanan.pk,
        after={
            "penerimaan": penerimaan.nomor,
            "items": [{"item": item.pk, "qty": qty} for item, qty in rencana],
            "status": pesanan.status,
        },
    )
    return penerimaan
