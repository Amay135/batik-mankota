"""Notifikasi internal + email opsional.

Pembuatan notifikasi tidak pernah menggagalkan transaksi bisnis: ditulis dalam savepoint
sendiri dan galatnya hanya di-log. Email hanya dikirim bila SMTP dikonfigurasi (EMAIL_HOST),
di luar transaksi (on_commit), dan kegagalannya juga hanya di-log.
"""

import logging

from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction

from apps.accounts.models import User

from .models import Notification

logger = logging.getLogger(__name__)


def rupiah(nilai: int) -> str:
    return "Rp" + f"{int(nilai):,}".replace(",", ".")


def _admin_users():
    return User.objects.filter(role=User.Role.ADMIN, is_active=True)


def kirim(user, *, kind: str, title: str, message: str = "", link: str = "", key: str):
    """Buat notifikasi idempoten untuk satu pengguna. Galat tidak pernah dilempar ke pemanggil."""
    if user is None:
        return None
    try:
        with transaction.atomic():
            notif, dibuat = Notification.objects.get_or_create(
                user=user,
                key=key,
                defaults={
                    "kind": kind,
                    "title": title,
                    "message": message,
                    "link": link,
                },
            )
    except Exception:
        logger.exception("Gagal membuat notifikasi %s untuk user %s", key, user.pk)
        return None
    if dibuat:
        _kirim_email_saat_commit(user, title, message)
    return notif


def _kirim_email_saat_commit(user, title: str, message: str) -> None:
    # Email hanya bila SMTP nyata dikonfigurasi; tanpa itu tidak ada klaim pengiriman.
    if not user.email or not getattr(settings, "EMAIL_HOST", ""):
        return
    transaction.on_commit(lambda: _email_aman(user.email, title, message))


def _email_aman(tujuan: str, judul: str, isi: str) -> None:
    try:
        send_mail(
            subject=judul,
            message=isi,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[tujuan],
            fail_silently=False,
        )
    except Exception as exc:
        # Cukup jenis galat: pesan exception SMTP bisa memuat alamat penerima/kredensial.
        logger.warning("Gagal mengirim email notifikasi (%s)", type(exc).__name__)


def _kirim_admin(kind: str, title: str, message: str, link: str, key: str) -> None:
    for admin in _admin_users():
        kirim(admin, kind=kind, title=title, message=message, link=link, key=key)


# ---------------------------------------------------------------- peristiwa pesanan


def pesanan_baru(pesanan) -> None:
    _kirim_admin(
        Notification.Kind.NEW_ORDER,
        "Pesanan online baru",
        f"Pesanan {pesanan.nomor} dari {pesanan.nama_lengkap} sebesar {rupiah(pesanan.total)} menunggu pembayaran.",
        "/dashboard/pesanan",
        f"order-new-{pesanan.nomor}",
    )


def pembayaran_berhasil(pesanan) -> None:
    pesan = f"Pembayaran pesanan {pesanan.nomor} sebesar {rupiah(pesanan.total)} berhasil diterima."
    _kirim_admin(
        Notification.Kind.PAYMENT_SUCCESS,
        "Pembayaran online berhasil",
        pesan,
        "/dashboard/pesanan",
        f"order-paid-{pesanan.nomor}",
    )
    # Hanya ke pemilik pesanan; data pelanggan tidak dikirim ke penerima lain.
    kirim(
        pesanan.user,
        kind=Notification.Kind.PAYMENT_SUCCESS,
        title="Pembayaran berhasil",
        message=pesan,
        link=f"/pesanan/{pesanan.nomor}",
        key=f"order-paid-{pesanan.nomor}",
    )


def pembayaran_terlambat(pesanan) -> None:
    """Pembayaran Midtrans masuk setelah pesanan batal: admin perlu memproses refund manual."""
    pesan = (
        f"Pembayaran pesanan {pesanan.nomor} sebesar {rupiah(pesanan.total)} masuk "
        "setelah pesanan dibatalkan. Perlu refund manual."
    )
    _kirim_admin(
        Notification.Kind.MANUAL_REFUND,
        "Pembayaran setelah pembatalan",
        pesan,
        "/dashboard/pesanan",
        f"order-refund-{pesanan.nomor}",
    )


def pesanan_dibatalkan(pesanan, *, oleh_sistem: bool = False) -> None:
    alasan = "karena melewati batas pembayaran" if oleh_sistem else ""
    pesan = (
        f"Pesanan {pesanan.nomor} dibatalkan{(' ' + alasan) if alasan else ''}. "
        "Stok yang direservasi sudah dilepas."
    )
    _kirim_admin(
        Notification.Kind.ORDER_CANCELLED,
        "Pesanan online dibatalkan",
        pesan,
        "/dashboard/pesanan",
        f"order-cancel-{pesanan.nomor}",
    )
    kirim(
        pesanan.user,
        kind=Notification.Kind.ORDER_CANCELLED,
        title="Pesanan dibatalkan",
        message=pesan,
        link=f"/pesanan/{pesanan.nomor}",
        key=f"order-cancel-{pesanan.nomor}",
    )


def pesanan_diproses(pesanan) -> None:
    kirim(
        pesanan.user,
        kind=Notification.Kind.ORDER_PROCESSED,
        title="Pesanan sedang diproses",
        message=f"Pesanan {pesanan.nomor} sedang kami siapkan.",
        link=f"/pesanan/{pesanan.nomor}",
        key=f"order-processed-{pesanan.nomor}",
    )


def pesanan_dikirim(pesanan) -> None:
    resi = f" Nomor resi: {pesanan.resi}." if pesanan.resi else ""
    pesan = f"Pesanan {pesanan.nomor} sudah dikirim melalui {pesanan.kurir or 'kurir'}."
    kirim(
        pesanan.user,
        kind=Notification.Kind.ORDER_SHIPPED,
        title="Pesanan dikirim",
        message=f"{pesan}{resi}",
        link=f"/pesanan/{pesanan.nomor}",
        key=f"order-shipped-{pesanan.nomor}",
    )
    _kirim_admin(
        Notification.Kind.SHIPPING_UPDATE,
        "Pengiriman dibuat",
        f"{pesan}{resi}",
        "/dashboard/pesanan",
        f"order-shipped-{pesanan.nomor}",
    )


def pengiriman_diperbarui(pesanan) -> None:
    status = pesanan.status_kirim or "tanpa status"
    pesan = f"Status pengiriman pesanan {pesanan.nomor}: {status}."
    _kirim_admin(
        Notification.Kind.SHIPPING_UPDATE,
        "Pembaruan pengiriman",
        pesan,
        "/dashboard/pesanan",
        f"order-ship-{pesanan.nomor}-{status}",
    )


def pesanan_selesai(pesanan) -> None:
    kirim(
        pesanan.user,
        kind=Notification.Kind.ORDER_COMPLETED,
        title="Pesanan selesai",
        message=f"Pesanan {pesanan.nomor} sudah diterima. Terima kasih telah berbelanja.",
        link=f"/pesanan/{pesanan.nomor}",
        key=f"order-completed-{pesanan.nomor}",
    )


def transaksi_pos(pesanan) -> None:
    kirim(
        pesanan.kasir,
        kind=Notification.Kind.POS_TRANSACTION,
        title="Transaksi POS berhasil",
        message=f"Transaksi {pesanan.nomor} sebesar {rupiah(pesanan.total)} tersimpan.",
        link="/kasir/riwayat",
        key=f"pos-{pesanan.nomor}",
    )
