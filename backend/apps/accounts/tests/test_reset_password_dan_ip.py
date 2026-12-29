import time

import pytest
from django.core.cache import cache
from django.test import RequestFactory, override_settings
from rest_framework.test import APIClient

from apps.accounts import services, totp
from apps.accounts.models import User
from apps.accounts.permissions import ADMIN_2FA_AT_SESSION_KEY, ADMIN_2FA_SESSION_KEY
from apps.accounts.services import client_ip
from apps.audit.models import AuditLog

PASSWORD = "rahasia-kuat-1"


def _klien_terverifikasi(user):
    c = APIClient()
    c.force_login(user)
    sesi = c.session
    sesi[ADMIN_2FA_SESSION_KEY] = user.pk
    sesi[ADMIN_2FA_AT_SESSION_KEY] = int(time.time())
    sesi.save()
    return c


@pytest.mark.django_db
def test_reset_password_mencabut_sesi_lama_target():
    admin = User.objects.create_user(
        email="admin-reset@mankota.test",
        password=PASSWORD,
        role=User.Role.ADMIN,
        otp_enabled=True,
        otp_secret=totp.generate_secret(),
    )
    target = User.objects.create_user(
        email="kasir-reset@mankota.test", password=PASSWORD, role=User.Role.KASIR
    )

    target_client = APIClient()
    assert (
        target_client.post(
            "/api/v1/auth/masuk/",
            {"email": target.email, "password": PASSWORD},
            format="json",
        ).status_code
        == 200
    )
    assert target_client.get("/api/v1/auth/saya/").status_code == 200

    admin_client = APIClient()
    assert (
        admin_client.post(
            "/api/v1/auth/masuk/",
            {"email": admin.email, "password": PASSWORD},
            format="json",
        ).status_code
        == 200
    )
    assert (
        admin_client.post(
            "/api/v1/auth/2fa/verify/",
            {"code": totp.code_at(admin.otp_secret)},
            format="json",
        ).status_code
        == 200
    )
    reset = admin_client.post(
        f"/api/v1/auth/akun/{target.pk}/reset-password/",
        {"password": "sandi-baru-aman-9"},
        format="json",
    )
    assert reset.status_code == 204

    assert target_client.get("/api/v1/auth/saya/").status_code in (401, 403)
    assert (
        APIClient()
        .post(
            "/api/v1/auth/masuk/",
            {"email": target.email, "password": "sandi-baru-aman-9"},
            format="json",
        )
        .status_code
        == 200
    )


@pytest.mark.django_db
def test_reset_password_mencatat_audit_tanpa_kredensial_dan_mencabut_sesi():
    cache.clear()
    admin = User.objects.create_user(
        email="admin-audit-reset@mankota.test",
        password=PASSWORD,
        role=User.Role.ADMIN,
        otp_enabled=True,
        otp_secret=totp.generate_secret(),
    )
    target = User.objects.create_user(
        email="kasir-audit-reset@mankota.test", password=PASSWORD, role=User.Role.KASIR
    )
    target_client = APIClient()
    assert (
        target_client.post(
            "/api/v1/auth/masuk/",
            {"email": target.email, "password": PASSWORD},
            format="json",
        ).status_code
        == 200
    )
    sandi_baru = "sandi-baru-aman-9"
    r = _klien_terverifikasi(admin).post(
        f"/api/v1/auth/akun/{target.pk}/reset-password/",
        {"password": sandi_baru},
        format="json",
        REMOTE_ADDR="203.0.113.9",
    )
    assert r.status_code == 204

    log = AuditLog.objects.get(action=AuditLog.Action.PASSWORD_RESET)
    assert log.actor_id == admin.pk
    assert log.entity == "User" and log.entity_id == str(target.pk)
    assert log.before == {"password_changed": False}
    assert log.after == {"password_changed": True}
    assert log.ip == "203.0.113.9"
    assert log.created_at is not None
    isi = f"{log.before} {log.after} {log.entity} {log.entity_id}"
    assert PASSWORD not in isi and sandi_baru not in isi

    target.refresh_from_db()
    assert target.check_password(sandi_baru) and not target.check_password(PASSWORD)
    assert target_client.get("/api/v1/auth/saya/").status_code in (401, 403)


@pytest.mark.django_db
def test_reset_password_hanya_admin_terverifikasi_dan_akun_staf():
    cache.clear()
    admin = User.objects.create_user(
        email="admin-izin-reset@mankota.test",
        password=PASSWORD,
        role=User.Role.ADMIN,
        otp_enabled=True,
        otp_secret=totp.generate_secret(),
    )
    admin_belum_2fa = APIClient()
    admin_belum_2fa.force_login(admin)
    kasir = User.objects.create_user(
        email="kasir-izin-reset@mankota.test", password=PASSWORD, role=User.Role.KASIR
    )
    target = User.objects.create_user(
        email="target-izin-reset@mankota.test",
        password=PASSWORD,
        role=User.Role.KASIR,
    )
    pelanggan = User.objects.create_user(
        email="pelanggan-izin-reset@mankota.test", password=PASSWORD
    )
    kasir_client = APIClient()
    kasir_client.force_login(kasir)
    pelanggan_client = APIClient()
    pelanggan_client.force_login(pelanggan)
    url = f"/api/v1/auth/akun/{target.pk}/reset-password/"
    body = {"password": "sandi-baru-aman-9"}

    for klien in (
        APIClient(),
        kasir_client,
        pelanggan_client,
        admin_belum_2fa,
    ):
        assert klien.post(url, body, format="json").status_code in (401, 403)
    assert not AuditLog.objects.filter(action=AuditLog.Action.PASSWORD_RESET).exists()
    target.refresh_from_db()
    assert target.check_password(PASSWORD)

    # Admin terverifikasi tetap terbatas pada akun staf (bukan akun pelanggan).
    terverifikasi = _klien_terverifikasi(admin)
    assert (
        terverifikasi.post(
            f"/api/v1/auth/akun/{pelanggan.pk}/reset-password/",
            body,
            format="json",
        ).status_code
        == 404
    )
    assert not AuditLog.objects.filter(action=AuditLog.Action.PASSWORD_RESET).exists()
    # Kasir tidak dapat mereset akun admin, termasuk akunnya sendiri.
    assert (
        kasir_client.post(
            f"/api/v1/auth/akun/{admin.pk}/reset-password/",
            body,
            format="json",
        ).status_code
        == 403
    )
    assert (
        kasir_client.post(
            f"/api/v1/auth/akun/{kasir.pk}/reset-password/",
            body,
            format="json",
        ).status_code
        == 403
    )


@pytest.mark.django_db
def test_reset_password_rollback_bila_pencatatan_audit_gagal(monkeypatch):
    admin = User.objects.create_user(
        email="admin-rollback-reset@mankota.test",
        password=PASSWORD,
        role=User.Role.ADMIN,
    )
    target = User.objects.create_user(
        email="kasir-rollback-reset@mankota.test",
        password=PASSWORD,
        role=User.Role.KASIR,
    )

    def gagal(**kwargs):
        raise RuntimeError("audit gagal")

    monkeypatch.setattr(services, "catat", gagal)
    with pytest.raises(RuntimeError):
        services.reset_password(target, "sandi-baru-aman-9", actor=admin)
    target.refresh_from_db()
    assert target.check_password(PASSWORD)
    assert not AuditLog.objects.filter(action=AuditLog.Action.PASSWORD_RESET).exists()


def test_client_ip_default_memakai_remote_addr():
    req = RequestFactory().get(
        "/", REMOTE_ADDR="10.0.0.1", HTTP_X_FORWARDED_FOR="203.0.113.5"
    )
    assert client_ip(req) == "10.0.0.1"


@override_settings(TRUST_PROXY_HEADERS=True)
def test_client_ip_memakai_forwarded_for_bila_diaktifkan():
    req = RequestFactory().get(
        "/", REMOTE_ADDR="127.0.0.1", HTTP_X_FORWARDED_FOR="203.0.113.5, 10.0.0.2"
    )
    assert client_ip(req) == "203.0.113.5"

    palsu = RequestFactory().get(
        "/", REMOTE_ADDR="127.0.0.1", HTTP_X_FORWARDED_FOR="bukan-ip"
    )
    assert client_ip(palsu) == "127.0.0.1"
