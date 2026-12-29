import ipaddress
import time

from django.conf import settings
from django.contrib.auth import login
from django.contrib.sessions.models import Session
from django.core.cache import cache
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import APIException, ValidationError

from apps.audit.models import AuditLog
from apps.audit.services import catat

from . import totp
from .models import AlamatTersimpan, User
from .permissions import ADMIN_2FA_AT_SESSION_KEY, ADMIN_2FA_SESSION_KEY
from .throttling import wajib_cache

BATAS_GAGAL_2FA = 5
KUNCI_2FA_DETIK = 15 * 60


class TotpAlreadyEnrolled(APIException):
    status_code = 409
    default_detail = {
        "code": "TOTP_ALREADY_ENROLLED",
        "message": "2FA sudah aktif untuk akun ini.",
    }
    default_code = "totp_already_enrolled"


class TotpLocked(APIException):
    status_code = 429
    default_detail = {
        "code": "TOTP_LOCKED",
        "message": "Terlalu banyak kode salah. Coba lagi nanti.",
    }
    default_code = "totp_locked"


def _ip_valid(nilai: str) -> str | None:
    try:
        return str(ipaddress.ip_address(nilai))
    except ValueError:
        return None


def client_ip(request):
    """IP klien untuk throttle/audit; X-Forwarded-For hanya dipakai bila env diaktifkan."""
    if getattr(settings, "TRUST_PROXY_HEADERS", False):
        for bagian in (request.META.get("HTTP_X_FORWARDED_FOR") or "").split(","):
            if ip := _ip_valid(bagian.strip()):
                return ip
    return _ip_valid(request.META.get("REMOTE_ADDR") or "") or None


def masuk(request, user):
    login(request, user, backend="django.contrib.auth.backends.ModelBackend")
    request.session.pop(ADMIN_2FA_SESSION_KEY, None)
    request.session.pop(ADMIN_2FA_AT_SESSION_KEY, None)
    if user.role == User.Role.ADMIN:
        catat(
            actor=user,
            action=AuditLog.Action.ADMIN_LOGIN,
            entity="User",
            entity_id=user.pk,
            ip=client_ip(request),
        )


def buat_akun(data):
    return User.objects.create_user(**data)


def ubah_akun(actor, akun, data, ip=None):
    if akun.pk == actor.pk:
        if "role" in data and data["role"] != akun.role:
            raise ValidationError(
                {"role": "Anda tidak dapat mengubah role akun sendiri."}
            )
        if data.get("is_active") is False:
            raise ValidationError(
                {"is_active": "Anda tidak dapat menonaktifkan akun sendiri."}
            )

    with transaction.atomic():
        role_lama = akun.role
        for field, value in data.items():
            setattr(akun, field, value)
        akun.save()
        if akun.role != role_lama:
            catat(
                actor=actor,
                action=AuditLog.Action.ROLE_CHANGE,
                entity="User",
                entity_id=akun.pk,
                before={"role": role_lama},
                after={"role": akun.role},
                ip=ip,
            )
    return akun


def reset_password(akun, password, *, actor, ip=None):
    with transaction.atomic():
        akun.set_password(password)
        akun.save(update_fields=["password"])
        _cabut_sesi(akun)
        catat(
            actor=actor,
            action=AuditLog.Action.PASSWORD_RESET,
            entity="User",
            entity_id=akun.pk,
            before={"password_changed": False},
            after={"password_changed": True},
            ip=ip,
        )


def mulai_2fa(user):
    if user.otp_enabled:
        raise TotpAlreadyEnrolled()
    # Secret lama yang bukan base32 (data dari generator versi lain) tidak akan
    # pernah lolos verifikasi; ganti dengan secret valid. Akun yang sudah aktif
    # tidak disentuh (ditolak 409 di atas).
    if not totp.is_valid_secret(user.otp_secret):
        user.otp_secret = totp.generate_secret()
        user.save(update_fields=["otp_secret"])
    return user.otp_secret


def _kunci_gagal(user):
    return f"2fa-gagal:{user.pk}"


def _kunci_lock(user):
    return f"2fa-lock:{user.pk}"


def _cabut_sesi(user):
    # shortcut: iterasi sesi aktif; ganti bila jumlah sesi besar.
    for sesi in Session.objects.filter(expire_date__gte=timezone.now()):
        if sesi.get_decoded().get("_auth_user_id") == str(user.pk):
            sesi.delete()


def reset_2fa(actor, akun, ip=None):
    if akun.pk == actor.pk:
        raise ValidationError("Anda tidak dapat me-reset 2FA akun sendiri.")
    with transaction.atomic():
        sebelum = {"otp_enabled": akun.otp_enabled}
        akun.otp_secret = ""
        akun.otp_enabled = False
        akun.save(update_fields=["otp_secret", "otp_enabled"])
        _cabut_sesi(akun)
        cache.delete_many([_kunci_gagal(akun), _kunci_lock(akun)])
        catat(
            actor=actor,
            action=AuditLog.Action.OTP_RESET,
            entity="User",
            entity_id=akun.pk,
            before=sebelum,
            after={"otp_enabled": False},
            ip=ip,
        )
    return akun


def periksa_kode_2fa(user, code):
    """Verifikasi TOTP + hitung gagal. Lockout memakai cache karena django-axes
    belum dipakai di proyek ini. Tanpa cache, verifikasi ditolak (fail-closed)."""
    wajib_cache()
    if cache.get(_kunci_lock(user)):
        raise TotpLocked()
    if totp.verify(user.otp_secret, code):
        cache.delete(_kunci_gagal(user))
        return True
    gagal = cache.get(_kunci_gagal(user), 0) + 1
    cache.set(_kunci_gagal(user), gagal, KUNCI_2FA_DETIK)
    if gagal >= BATAS_GAGAL_2FA:
        cache.set(_kunci_lock(user), True, KUNCI_2FA_DETIK)
    return False


def verifikasi_2fa(request):
    user = request.user
    user.otp_enabled = True
    user.save(update_fields=["otp_enabled"])
    request.session[ADMIN_2FA_SESSION_KEY] = user.pk
    request.session[ADMIN_2FA_AT_SESSION_KEY] = int(time.time())


@transaction.atomic
def simpan_alamat(user, data: dict, *, pk: int | None = None) -> AlamatTersimpan:
    """Buat atau perbarui alamat. Jika `utama=True`, alamat utama lama diturunkan."""
    # Kunci baris user agar dua request bersamaan tidak membuat dua alamat utama.
    User.objects.select_for_update().get(pk=user.pk)
    milik = AlamatTersimpan.objects.filter(user=user)

    if pk is not None:
        alamat = get_object_or_404(milik, pk=pk)
        for k, v in data.items():
            setattr(alamat, k, v)
    else:
        if milik.count() >= AlamatTersimpan.MAKS_PER_USER:
            raise ValidationError(
                {
                    "detail": f"Maksimal {AlamatTersimpan.MAKS_PER_USER} alamat tersimpan."
                }
            )
        alamat = AlamatTersimpan(user=user, **data)
        if not milik.exists():
            alamat.utama = True  # alamat pertama otomatis jadi utama

    if alamat.utama:
        milik.filter(utama=True).exclude(pk=alamat.pk).update(utama=False)
    elif pk is not None and not milik.filter(utama=True).exclude(pk=pk).exists():
        # Tidak boleh melepas status utama jika tidak ada penggantinya.
        alamat.utama = True
    alamat.save()
    return alamat


@transaction.atomic
def hapus_alamat(user, pk: int) -> None:
    """Hapus alamat; bila alamat utama dihapus, yang terbaru berikutnya jadi utama."""
    User.objects.select_for_update().get(pk=user.pk)
    alamat = get_object_or_404(AlamatTersimpan, pk=pk, user=user)
    was_utama = alamat.utama
    alamat.delete()
    if was_utama:
        berikut = AlamatTersimpan.objects.filter(user=user).first()
        if berikut:
            berikut.utama = True
            berikut.save(update_fields=["utama", "diperbarui"])
