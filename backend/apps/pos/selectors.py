from datetime import date
from decimal import Decimal

from django.db.models import Count, Q, Sum
from django.utils import timezone

from apps.orders.models import Pesanan

from .models import Attendance, CashExpense, CashShift, Employee

LABEL_STATUS = {
    **dict(Attendance.Status.choices),
    "belum": "Belum absen",
}


def durasi_menit(masuk, pulang) -> int | None:
    if not masuk or not pulang:
        return None
    return int((pulang - masuk).total_seconds() // 60)


def baris_absensi(a: Attendance) -> dict:
    return {
        "id": a.pk,
        "karyawan_id": a.employee_id,
        "nama": a.employee.name,
        "jabatan": a.employee.position,
        "hp": a.employee.phone,
        "akun": a.employee.user.email if a.employee.user_id else None,
        "tanggal": a.date,
        "masuk": a.check_in,
        "pulang": a.check_out,
        "durasi_menit": durasi_menit(a.check_in, a.check_out),
        "status": a.status,
        "status_label": LABEL_STATUS[a.status],
        "keterangan": a.note,
        "tercatat_oleh": a.recorded_by.email,
    }


def daftar_karyawan(*, q="", status="", jabatan=""):
    qs = Employee.objects.select_related("user")
    if q:
        qs = qs.filter(
            Q(name__icontains=q) | Q(phone__icontains=q) | Q(position__icontains=q)
        )
    if status == "aktif":
        qs = qs.filter(is_active=True)
    elif status == "nonaktif":
        qs = qs.filter(is_active=False)
    if jabatan:
        qs = qs.filter(position=jabatan)
    return qs.order_by("name", "id")


def jabatan_karyawan() -> list[str]:
    return list(
        Employee.objects.exclude(position="")
        .values_list("position", flat=True)
        .distinct()
        .order_by("position")
    )


def _filter_karyawan(qs, q, jabatan):
    if q:
        qs = qs.filter(name__icontains=q)
    if jabatan:
        qs = qs.filter(position=jabatan)
    return qs


def monitoring_absensi(
    *, q="", tanggal=None, dari=None, sampai=None, jabatan="", status=""
) -> list[dict]:
    """Satu tanggal: gabungkan karyawan aktif yang belum absen (status `belum`).
    Rentang tanggal: hanya baris Attendance yang benar-benar ada."""
    batas = timezone.localdate()
    if tanggal is not None:
        absensi = (
            Attendance.objects.filter(date=tanggal)
            .select_related("employee", "employee__user", "recorded_by")
            .order_by("employee__name", "id")
        )
        baris = []
        terisi = set()
        for a in absensi:
            terisi.add(a.employee_id)
            if q and q.lower() not in a.employee.name.lower():
                continue
            if jabatan and a.employee.position != jabatan:
                continue
            baris.append(baris_absensi(a))
        if tanggal <= batas:
            aktif = _filter_karyawan(
                Employee.objects.filter(is_active=True), q, jabatan
            )
            for k in aktif.exclude(pk__in=terisi):
                baris.append(
                    {
                        "id": None,
                        "karyawan_id": k.pk,
                        "nama": k.name,
                        "jabatan": k.position,
                        "hp": k.phone,
                        "akun": k.user.email if k.user_id else None,
                        "tanggal": tanggal,
                        "masuk": None,
                        "pulang": None,
                        "durasi_menit": None,
                        "status": "belum",
                        "status_label": LABEL_STATUS["belum"],
                        "keterangan": "",
                        "tercatat_oleh": None,
                    }
                )
        if status:
            baris = [b for b in baris if b["status"] == status]
        return sorted(baris, key=lambda b: (b["nama"].lower(), b["karyawan_id"]))

    if status == "belum":
        return []
    qs = Attendance.objects.filter(date__range=(dari, sampai)).select_related(
        "employee", "employee__user", "recorded_by"
    )
    if q:
        qs = qs.filter(employee__name__icontains=q)
    if jabatan:
        qs = qs.filter(employee__position=jabatan)
    if status:
        qs = qs.filter(status=status)
    return [baris_absensi(a) for a in qs.order_by("-date", "employee__name", "id")]


def ringkasan_absensi(tanggal: date) -> dict:
    aktif = Employee.objects.filter(is_active=True)
    total = aktif.count()
    hitung = dict.fromkeys(Attendance.Status.values, 0)
    for status in Attendance.objects.filter(
        date=tanggal, employee__is_active=True
    ).values_list("status", flat=True):
        hitung[status] = hitung.get(status, 0) + 1
    tercatat = sum(hitung.values())
    return {
        "tanggal": tanggal,
        "total_karyawan": total,
        "hadir": hitung[Attendance.Status.HADIR],
        "terlambat": hitung[Attendance.Status.TERLAMBAT],
        "izin": hitung[Attendance.Status.IZIN],
        "sakit": hitung[Attendance.Status.SAKIT],
        "belum_absen": max(total - tercatat, 0),
    }


def rekap_absensi(*, dari: date, sampai: date, karyawan_id=None) -> list[dict]:
    qs = Employee.objects.all()
    if karyawan_id:
        qs = qs.filter(pk=karyawan_id)
    dalam = Q(attendances__date__range=(dari, sampai))
    qs = qs.annotate(
        hadir=Count(
            "attendances",
            filter=dalam & Q(attendances__status=Attendance.Status.HADIR),
        ),
        terlambat=Count(
            "attendances",
            filter=dalam & Q(attendances__status=Attendance.Status.TERLAMBAT),
        ),
        izin=Count(
            "attendances",
            filter=dalam & Q(attendances__status=Attendance.Status.IZIN),
        ),
        sakit=Count(
            "attendances",
            filter=dalam & Q(attendances__status=Attendance.Status.SAKIT),
        ),
    ).order_by("name", "id")
    return [
        {
            "karyawan_id": k.pk,
            "nama": k.name,
            "jabatan": k.position,
            "hadir": k.hadir,
            "terlambat": k.terlambat,
            "izin": k.izin,
            "sakit": k.sakit,
            "total_hari": k.hadir + k.terlambat + k.izin + k.sakit,
        }
        for k in qs
    ]


def riwayat_absensi_saya(user) -> list[dict]:
    employee = Employee.objects.filter(user=user).first()
    if employee is None:
        return []
    qs = (
        Attendance.objects.filter(employee=employee)
        .select_related("employee", "employee__user", "recorded_by")
        .order_by("-date", "-id")
    )
    return [baris_absensi(a) for a in qs]


# ---------------------------------------------------------------- transaksi POS


# Satu sumber rekap shift untuk kasir, laporan admin, dan respons penutupan.
# Hanya transaksi channel POS berstatus dibayar pada shift itu; transaksi online,
# belum dibayar, dan dibatalkan tidak termasuk.
KUNCI_METODE_SHIFT = {
    Pesanan.Metode.TUNAI: "total_tunai",
    Pesanan.Metode.QRIS: "total_qris",
    Pesanan.Metode.TRANSFER: "total_transfer",
}


def _penjualan_shift(shift_ids) -> dict[int, dict]:
    ids = list(shift_ids)
    peta = {
        sid: {
            "jumlah_transaksi": 0,
            "total_tunai": 0,
            "total_qris": 0,
            "total_transfer": 0,
            "total_penjualan": 0,
        }
        for sid in ids
    }
    if not ids:
        return peta
    baris = (
        Pesanan.objects.filter(
            channel=Pesanan.Channel.POS,
            status=Pesanan.Status.DIBAYAR,
            shift_id__in=ids,
        )
        .values("shift_id", "metode_bayar")
        .annotate(total=Sum("total"), jumlah=Count("pk"))
    )
    for b in baris:
        slot = peta[b["shift_id"]]
        slot["jumlah_transaksi"] += b["jumlah"]
        slot["total_penjualan"] += b["total"] or 0
        kunci = KUNCI_METODE_SHIFT.get(b["metode_bayar"])
        if kunci:
            slot[kunci] += b["total"] or 0
    return peta


def _pengeluaran_shift(shift_ids) -> dict[int, int]:
    ids = list(shift_ids)
    if not ids:
        return {}
    baris = (
        CashExpense.objects.filter(shift_id__in=ids)
        .values("shift_id")
        .annotate(total=Sum("amount"))
    )
    return {b["shift_id"]: b["total"] or 0 for b in baris}


def rekap_shift_batch(shifts) -> dict[int, dict]:
    """Rekap kas per shift. Kas seharusnya = kas awal + tunai - pengeluaran kas."""
    daftar = list(shifts)
    penjualan = _penjualan_shift([s.pk for s in daftar])
    pengeluaran = _pengeluaran_shift([s.pk for s in daftar])
    hasil = {}
    for shift in daftar:
        p = penjualan[shift.pk]
        keluar = pengeluaran.get(shift.pk, 0)
        # Decimal untuk penjumlahan uang; API tetap mengembalikan rupiah bulat.
        kas_seharusnya = (
            Decimal(shift.opening_cash) + Decimal(p["total_tunai"]) - Decimal(keluar)
        )
        aktual = shift.counted_cash
        selisih = None if aktual is None else Decimal(aktual) - kas_seharusnya
        hasil[shift.pk] = {
            "saldo_awal": shift.opening_cash,
            "jumlah_transaksi": p["jumlah_transaksi"],
            "total_tunai": p["total_tunai"],
            "total_qris": p["total_qris"],
            "total_transfer": p["total_transfer"],
            "total_penjualan": p["total_penjualan"],
            "pengeluaran_kas": keluar,
            "kas_seharusnya": int(kas_seharusnya),
            "kas_aktual": aktual,
            "selisih": int(selisih) if selisih is not None else None,
        }
    return hasil


def rekap_shift(shift: CashShift) -> dict:
    return rekap_shift_batch([shift])[shift.pk]


def daftar_shift(kasir=None):
    qs = CashShift.objects.prefetch_related("expenses")
    if kasir is not None:
        # Kasir hanya melihat shift miliknya (pembuka atau akun karyawan tertaut).
        qs = qs.filter(Q(opened_by=kasir) | Q(employee__user=kasir))
    shifts = list(qs[:100])
    peta = rekap_shift_batch(shifts)
    for shift in shifts:
        shift._rekap = peta[shift.pk]
    return shifts


def transaksi_pos_qs():
    return (
        Pesanan.objects.filter(channel=Pesanan.Channel.POS)
        .select_related("kasir", "shift", "pelanggan")
        .prefetch_related("item")
    )


def daftar_transaksi_pos(*, kasir=None, q="", dari=None, sampai=None, metode_bayar=""):
    qs = transaksi_pos_qs()
    if kasir is not None:
        qs = qs.filter(kasir=kasir)
    if q:
        qs = qs.filter(nomor__icontains=q)
    if dari:
        qs = qs.filter(dibuat__date__gte=dari)
    if sampai:
        qs = qs.filter(dibuat__date__lte=sampai)
    if metode_bayar:
        qs = qs.filter(metode_bayar=metode_bayar)
    return qs.order_by("-dibuat", "-id")
