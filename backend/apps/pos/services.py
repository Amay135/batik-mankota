from django.db import IntegrityError, transaction
from django.utils import timezone

from .models import Attendance, CashExpense, CashShift, Employee


class PosError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


def check_in(employee: Employee, user) -> Attendance:
    """Jam dan tanggal diambil dari server (Asia/Jakarta), bukan dari tablet."""
    now = timezone.now()
    try:
        # Constraint unik menjaga bila dua tablet menekan tombol bersamaan.
        with transaction.atomic():
            return Attendance.objects.create(
                employee=employee,
                date=timezone.localdate(now),
                check_in=now,
                recorded_by=user,
            )
    except IntegrityError as exc:
        raise PosError(
            "SUDAH_ABSEN_MASUK", "Karyawan ini sudah absen masuk hari ini."
        ) from exc


@transaction.atomic
def check_out(employee: Employee) -> Attendance:
    now = timezone.now()
    attendance = (
        Attendance.objects.select_for_update()
        .filter(employee=employee, date=timezone.localdate(now))
        .first()
    )
    if attendance is None:
        raise PosError("BELUM_ABSEN_MASUK", "Karyawan ini belum absen masuk hari ini.")
    if attendance.check_out:
        raise PosError(
            "SUDAH_ABSEN_PULANG", "Karyawan ini sudah absen pulang hari ini."
        )
    attendance.check_out = now
    attendance.save(update_fields=["check_out"])
    return attendance


def open_shift(employee: Employee, opening_cash: int, user) -> CashShift:
    try:
        # Constraint unik menolak shift kedua, termasuk dari tablet lain.
        with transaction.atomic():
            return CashShift.objects.create(
                employee=employee,
                holder_name=employee.name,
                opening_cash=opening_cash,
                opened_by=user,
            )
    except IntegrityError as exc:
        raise PosError(
            "SHIFT_MASIH_AKTIF", "Masih ada shift aktif. Tutup shift itu dulu."
        ) from exc


def _locked_open_shift(shift_id: int) -> CashShift:
    """Kunci baris shift agar tidak ditutup saat sedang diubah."""
    shift = CashShift.objects.select_for_update().get(pk=shift_id)
    if not shift.is_open:
        raise PosError("SHIFT_SUDAH_DITUTUP", "Shift ini sudah ditutup.")
    return shift


@transaction.atomic
def set_opening_cash(shift_id: int, opening_cash: int) -> CashShift:
    shift = _locked_open_shift(shift_id)
    shift.opening_cash = opening_cash
    shift.save(update_fields=["opening_cash"])
    return shift


@transaction.atomic
def add_expense(shift_id: int, amount: int, description: str, user) -> CashShift:
    shift = _locked_open_shift(shift_id)
    CashExpense.objects.create(
        shift=shift, amount=amount, description=description, recorded_by=user
    )
    return shift


@transaction.atomic
def close_shift(shift_id: int, counted_cash: int, user) -> CashShift:
    shift = _locked_open_shift(shift_id)
    shift.counted_cash = counted_cash
    shift.is_open = False
    shift.closed_at = timezone.now()
    shift.closed_by = user
    shift.save(update_fields=["counted_cash", "is_open", "closed_at", "closed_by"])
    return shift
