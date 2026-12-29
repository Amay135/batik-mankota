import hashlib
import json
from datetime import time

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.audit.models import AuditLog
from apps.audit.services import catat
from apps.catalog.models import Varian
from apps.crm.models import Pelanggan
from apps.inventory.exceptions import InsufficientStock
from apps.inventory.models import StockMovement
from apps.inventory.services import consume_direct
from apps.notifications import services as notifications
from apps.orders.models import ItemPesanan, Pesanan
from apps.orders.services import nomor_unik
from apps.store.models import StoreSettings

from . import selectors
from .models import Attendance, CashExpense, CashShift, Employee

JAM_MASUK_DEFAULT = time(8, 0)


class PosError(Exception):
    def __init__(self, code: str, message: str, status_code: int = 409):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code


def batas_terlambat() -> time:
    jam = StoreSettings.objects.filter(pk=1).values_list("jam_buka", flat=True).first()
    return jam or JAM_MASUK_DEFAULT


def status_masuk(now) -> str:
    terlambat = timezone.localtime(now).time() > batas_terlambat()
    return Attendance.Status.TERLAMBAT if terlambat else Attendance.Status.HADIR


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
                status=status_masuk(now),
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
    if attendance.status in (Attendance.Status.IZIN, Attendance.Status.SAKIT):
        raise PosError(
            "STATUS_TIDAK_BISA_PULANG",
            "Absensi berstatus izin atau sakit tidak dapat dicatat pulang.",
        )
    if attendance.check_out:
        raise PosError(
            "SUDAH_ABSEN_PULANG", "Karyawan ini sudah absen pulang hari ini."
        )
    attendance.check_out = now
    attendance.save(update_fields=["check_out"])
    return attendance


def _snapshot(a: Attendance) -> dict:
    def waktu(nilai):
        return timezone.localtime(nilai).isoformat() if nilai else None

    return {
        "tanggal": str(a.date),
        "status": a.status,
        "masuk": waktu(a.check_in),
        "pulang": waktu(a.check_out),
        "keterangan": a.note,
    }


def catat_absensi_admin(
    *, employee: Employee, tanggal, status, masuk, pulang, keterangan, actor, ip=None
) -> Attendance:
    """Entri manual admin (mis. Izin/Sakit); tercatat di audit log."""
    try:
        with transaction.atomic():
            absensi = Attendance.objects.create(
                employee=employee,
                date=tanggal,
                status=status,
                check_in=masuk,
                check_out=pulang,
                note=keterangan.strip(),
                recorded_by=actor,
            )
            catat(
                actor=actor,
                action=AuditLog.Action.ATTENDANCE_CHANGE,
                entity="absensi",
                entity_id=absensi.pk,
                before={},
                after=_snapshot(absensi),
                ip=ip,
            )
            return absensi
    except IntegrityError as exc:
        raise PosError(
            "ABSENSI_SUDAH_ADA",
            "Absensi karyawan pada tanggal itu sudah ada. Gunakan koreksi.",
        ) from exc


@transaction.atomic
def koreksi_absensi(
    absensi_id: int, *, data: dict, alasan: str, actor, ip=None
) -> Attendance:
    try:
        absensi = Attendance.objects.select_for_update().get(pk=absensi_id)
    except Attendance.DoesNotExist as exc:
        raise PosError("ABSENSI_TIDAK_DITEMUKAN", "Absensi tidak ditemukan.") from exc
    if (
        Attendance.objects.filter(
            employee_id=absensi.employee_id, date=data.get("tanggal", absensi.date)
        )
        .exclude(pk=absensi.pk)
        .exists()
    ):
        raise PosError(
            "ABSENSI_SUDAH_ADA",
            "Absensi karyawan pada tanggal itu sudah ada.",
        )
    sebelum = _snapshot(absensi)
    pemetaan = {
        "tanggal": "date",
        "status": "status",
        "masuk": "check_in",
        "pulang": "check_out",
        "keterangan": "note",
    }
    for kunci, field in pemetaan.items():
        if kunci in data:
            nilai = data[kunci]
            setattr(absensi, field, nilai.strip() if isinstance(nilai, str) else nilai)
    absensi.save()
    catat(
        actor=actor,
        action=AuditLog.Action.ATTENDANCE_CHANGE,
        entity="absensi",
        entity_id=absensi.pk,
        before=sebelum,
        after={**_snapshot(absensi), "alasan": alasan},
        ip=ip,
    )
    return absensi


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


def _pemilik_shift(shift: CashShift, user) -> bool:
    return shift.opened_by_id == user.pk or shift.employee.user_id == user.pk


def _locked_open_shift(shift_id: int, actor=None) -> CashShift:
    """Kunci baris shift agar tidak ditutup/diubah bersamaan."""
    shift = (
        CashShift.objects.select_for_update()
        .select_related("employee")
        .get(pk=shift_id)
    )
    if (
        actor is not None
        and getattr(actor, "role", "") == "kasir"
        and not _pemilik_shift(shift, actor)
    ):
        raise PosError(
            "SHIFT_BUKAN_MILIK_ANDA",
            "Kasir hanya dapat mengelola shift miliknya sendiri.",
            403,
        )
    if not shift.is_open:
        raise PosError("SHIFT_SUDAH_DITUTUP", "Shift ini sudah ditutup.")
    return shift


@transaction.atomic
def set_opening_cash(shift_id: int, opening_cash: int, user) -> CashShift:
    shift = _locked_open_shift(shift_id, user)
    shift.opening_cash = opening_cash
    shift.save(update_fields=["opening_cash"])
    return shift


@transaction.atomic
def add_expense(shift_id: int, amount: int, description: str, user) -> CashShift:
    shift = _locked_open_shift(shift_id, user)
    CashExpense.objects.create(
        shift=shift, amount=amount, description=description, recorded_by=user
    )
    return shift


@transaction.atomic
def close_shift(shift_id: int, counted_cash: int, user) -> CashShift:
    shift = _locked_open_shift(shift_id, user)
    shift.counted_cash = counted_cash
    shift.is_open = False
    shift.closed_at = timezone.now()
    shift.closed_by = user
    shift.save(update_fields=["counted_cash", "is_open", "closed_at", "closed_by"])
    # Hitung ulang dari transaksi & pengeluaran aktual di database selagi baris terkunci.
    shift._rekap = selectors.rekap_shift(shift)
    return shift


# ---------------------------------------------------------------- transaksi POS

METODE_POS = (
    Pesanan.Metode.TUNAI,
    Pesanan.Metode.QRIS,
    Pesanan.Metode.TRANSFER,
)


def _hash_transaksi(items, metode_bayar, uang_diterima, pelanggan_id=None) -> str:
    isi = {
        "item": [[vid, qty] for vid, qty in items],
        "metode_bayar": metode_bayar,
        "uang_diterima": uang_diterima,
    }
    # Hanya ikut bila diisi agar hash transaksi lama (tanpa pelanggan) tetap cocok saat retry.
    if pelanggan_id is not None:
        isi["pelanggan_id"] = pelanggan_id
    return hashlib.sha256(json.dumps(isi, sort_keys=True).encode()).hexdigest()


def _gabung_item(items) -> list[tuple[int, int]]:
    hasil: dict[int, int] = {}
    for varian_id, jumlah in items:
        if (
            not isinstance(varian_id, int)
            or isinstance(varian_id, bool)
            or varian_id <= 0
        ):
            raise PosError("VARIAN_TIDAK_VALID", "Varian tidak valid.", 400)
        if not isinstance(jumlah, int) or isinstance(jumlah, bool) or jumlah <= 0:
            raise PosError(
                "JUMLAH_TIDAK_VALID", "Jumlah harus bilangan bulat minimal 1.", 400
            )
        hasil[varian_id] = hasil.get(varian_id, 0) + jumlah
    if not hasil:
        raise PosError("ITEM_KOSONG", "Transaksi harus berisi minimal satu item.", 400)
    return sorted(hasil.items())


def _cari_idempoten(key: str, hash_: str, user) -> Pesanan | None:
    ada = Pesanan.objects.filter(idempotency_key=key).first()
    if ada is None:
        return None
    if (
        ada.channel != Pesanan.Channel.POS
        or ada.idempotency_hash != hash_
        or ada.kasir_id != user.pk
    ):
        raise PosError(
            "IDEMPOTENCY_KEY_KONFLIK",
            "Idempotency-Key sudah dipakai untuk transaksi yang berbeda.",
            409,
        )
    return ada


def _shift_aktif(user) -> CashShift:
    # Hanya satu shift terbuka (constraint DB); kunci baris agar tidak tertutup bersamaan.
    shift = (
        CashShift.objects.select_for_update()
        .select_related("employee")
        .filter(is_open=True)
        .first()
    )
    if shift is None or not _pemilik_shift(shift, user):
        raise PosError(
            "SHIFT_TIDAK_AKTIF",
            "Kasir tidak memiliki shift aktif. Buka shift terlebih dahulu.",
        )
    return shift


def buat_transaksi_pos(
    user,
    *,
    items,
    metode_bayar: str,
    uang_diterima=None,
    idempotency_key: str,
    ip=None,
    pelanggan_id=None,
) -> tuple[Pesanan, bool]:
    """Simpan transaksi POS atomik: pesanan, item, pembayaran, stok (POS_OUT), audit.

    Mengembalikan (pesanan, dibuat). Idempotency-Key yang sama + payload sama mengembalikan
    transaksi yang sudah ada; payload berbeda ditolak 409.
    """
    key = (idempotency_key or "").strip()
    if not key or len(key) > 64:
        raise PosError(
            "IDEMPOTENCY_KEY_TIDAK_VALID",
            "Header Idempotency-Key wajib diisi (maksimal 64 karakter).",
            400,
        )
    if metode_bayar not in METODE_POS:
        raise PosError("METODE_TIDAK_VALID", "Metode pembayaran tidak didukung.", 400)

    item = _gabung_item(items)
    if metode_bayar != Pesanan.Metode.TUNAI:
        uang_diterima = None
    elif uang_diterima is None:
        raise PosError(
            "UANG_DITERIMA_WAJIB",
            "Uang diterima wajib diisi untuk pembayaran tunai.",
            400,
        )
    if pelanggan_id is not None and (
        not isinstance(pelanggan_id, int)
        or isinstance(pelanggan_id, bool)
        or pelanggan_id <= 0
    ):
        raise PosError("PELANGGAN_TIDAK_VALID", "Pelanggan tidak valid.", 400)
    hash_ = _hash_transaksi(item, metode_bayar, uang_diterima, pelanggan_id)

    ada = _cari_idempoten(key, hash_, user)
    if ada is not None:
        return ada, False

    try:
        with transaction.atomic():
            shift = _shift_aktif(user)
            if (
                pelanggan_id is not None
                and not Pelanggan.objects.filter(pk=pelanggan_id).exists()
            ):
                raise PosError(
                    "PELANGGAN_TIDAK_DITEMUKAN", "Pelanggan tidak ditemukan.", 404
                )
            varian = {
                v.pk: v
                for v in Varian.objects.select_related("produk").filter(
                    pk__in=[vid for vid, _ in item]
                )
            }
            for vid, _ in item:
                v = varian.get(vid)
                if v is None:
                    raise PosError(
                        "VARIAN_TIDAK_DITEMUKAN", "Varian tidak ditemukan.", 404
                    )
                if not v.aktif or not v.produk.aktif:
                    raise PosError(
                        "VARIAN_NONAKTIF",
                        "Varian tidak aktif dan tidak bisa dijual.",
                        409,
                    )

            total = sum(varian[vid].produk.harga * qty for vid, qty in item)
            if metode_bayar == Pesanan.Metode.TUNAI and uang_diterima < total:
                raise PosError(
                    "UANG_DITERIMA_KURANG",
                    "Uang diterima kurang dari total transaksi.",
                    400,
                )

            pesanan = Pesanan.objects.create(
                nomor=nomor_unik("POS"),
                channel=Pesanan.Channel.POS,
                user=None,
                kasir=user,
                shift=shift,
                pelanggan_id=pelanggan_id,
                status=Pesanan.Status.DIBAYAR,
                metode_bayar=metode_bayar,
                cash_received=uang_diterima,
                subtotal=total,
                ongkir=0,
                diskon=0,
                total=total,
                batas_bayar=None,
                dibayar_pada=timezone.now(),
                idempotency_key=key,
                idempotency_hash=hash_,
            )
            ItemPesanan.objects.bulk_create(
                [
                    ItemPesanan(
                        pesanan=pesanan,
                        varian=varian[vid],
                        nama=varian[vid].produk.nama,
                        slug=varian[vid].produk.slug,
                        motif=varian[vid].produk.motif.slug
                        if varian[vid].produk.motif
                        else "",
                        bentuk=varian[vid].produk.bentuk,
                        warna=varian[vid].warna,
                        ukuran=varian[vid].ukuran,
                        sku=varian[vid].sku,
                        harga=varian[vid].produk.harga,
                        unit_cost=varian[vid].harga_beli,
                        jumlah=qty,
                    )
                    for vid, qty in item
                ]
            )
            try:
                consume_direct(
                    [(vid, qty) for vid, qty in item],
                    ref_type="pos",
                    ref_id=pesanan.nomor,
                    actor=user,
                    movement_type=StockMovement.Type.POS_OUT,
                )
            except InsufficientStock as exc:
                v = varian[exc.variant_id]
                raise PosError(
                    "INSUFFICIENT_STOCK",
                    f"Stok {v.produk.nama} ({v.warna}/{v.ukuran}) tidak mencukupi.",
                    409,
                ) from exc

            catat(
                actor=user,
                action=AuditLog.Action.POS_TRANSACTION,
                entity="pesanan",
                entity_id=pesanan.nomor,
                before={},
                after={
                    "nomor": pesanan.nomor,
                    "total": total,
                    "metode_bayar": metode_bayar,
                    "shift_id": shift.pk,
                    "jumlah_item": len(item),
                },
                ip=ip,
            )
            notifications.transaksi_pos(pesanan)
            return pesanan, True
    except IntegrityError:
        # Balapan dua request dengan Idempotency-Key sama: satu menang, satunya membaca yang ada.
        ada = _cari_idempoten(key, hash_, user)
        if ada is not None:
            return ada, False
        raise
