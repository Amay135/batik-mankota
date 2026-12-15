from django.db import transaction
from django.utils import timezone

from apps.audit.models import AuditLog
from apps.audit.services import catat

from .models import Expense


class KeuanganError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


def _nomor(pengeluaran: Expense) -> str:
    return f"PGL-{pengeluaran.tanggal:%Y%m%d}-{pengeluaran.pk:04d}"


@transaction.atomic
def buat_pengeluaran(*, tanggal, kategori, deskripsi, nominal, metode, catatan, actor):
    pengeluaran = Expense.objects.create(
        tanggal=tanggal or timezone.localdate(),
        kategori=kategori,
        deskripsi=deskripsi.strip(),
        nominal=nominal,
        metode=metode,
        catatan=catatan.strip(),
        dibuat_oleh=actor,
    )
    pengeluaran.nomor = _nomor(pengeluaran)
    pengeluaran.save(update_fields=["nomor"])
    catat(
        actor=actor,
        action=AuditLog.Action.EXPENSE_CHANGE,
        entity="expense",
        entity_id=pengeluaran.pk,
        after={"nomor": pengeluaran.nomor, "nominal": pengeluaran.nominal},
    )
    return pengeluaran


@transaction.atomic
def ubah_pengeluaran(pengeluaran_id: int, *, data: dict, actor) -> Expense:
    pengeluaran = Expense.objects.select_for_update().get(pk=pengeluaran_id)
    if pengeluaran.status != Expense.Status.DRAFT:
        raise KeuanganError(
            "PENGELUARAN_SUDAH_DIKONFIRMASI",
            "Pengeluaran yang sudah dikonfirmasi tidak dapat diubah.",
        )
    sebelum = {
        "tanggal": str(pengeluaran.tanggal),
        "kategori": pengeluaran.kategori,
        "nominal": pengeluaran.nominal,
    }
    for field in ("tanggal", "kategori", "deskripsi", "nominal", "metode", "catatan"):
        if field in data:
            nilai = data[field]
            setattr(
                pengeluaran, field, nilai.strip() if isinstance(nilai, str) else nilai
            )
    pengeluaran.save()
    catat(
        actor=actor,
        action=AuditLog.Action.EXPENSE_CHANGE,
        entity="expense",
        entity_id=pengeluaran.pk,
        before=sebelum,
        after={
            "tanggal": str(pengeluaran.tanggal),
            "kategori": pengeluaran.kategori,
            "nominal": pengeluaran.nominal,
        },
    )
    return pengeluaran


@transaction.atomic
def konfirmasi_pengeluaran(pengeluaran_id: int, *, actor) -> Expense:
    pengeluaran = Expense.objects.select_for_update().get(pk=pengeluaran_id)
    if pengeluaran.status == Expense.Status.CONFIRMED:
        raise KeuanganError(
            "PENGELUARAN_SUDAH_DIKONFIRMASI", "Pengeluaran sudah dikonfirmasi."
        )
    pengeluaran.status = Expense.Status.CONFIRMED
    pengeluaran.dikonfirmasi_oleh = actor
    pengeluaran.dikonfirmasi_pada = timezone.now()
    pengeluaran.save(
        update_fields=[
            "status",
            "dikonfirmasi_oleh",
            "dikonfirmasi_pada",
            "diperbarui",
        ]
    )
    catat(
        actor=actor,
        action=AuditLog.Action.EXPENSE_CHANGE,
        entity="expense",
        entity_id=pengeluaran.pk,
        before={"status": Expense.Status.DRAFT},
        after={"status": pengeluaran.status},
    )
    return pengeluaran


@transaction.atomic
def hapus_pengeluaran(pengeluaran_id: int, *, actor) -> None:
    pengeluaran = Expense.objects.select_for_update().get(pk=pengeluaran_id)
    if pengeluaran.status != Expense.Status.DRAFT:
        raise KeuanganError(
            "PENGELUARAN_SUDAH_DIKONFIRMASI",
            "Pengeluaran yang sudah dikonfirmasi tidak dapat dihapus.",
        )
    nomor = pengeluaran.nomor
    pengeluaran.delete()
    catat(
        actor=actor,
        action=AuditLog.Action.EXPENSE_CHANGE,
        entity="expense",
        entity_id=pengeluaran_id,
        before={"nomor": nomor},
    )
