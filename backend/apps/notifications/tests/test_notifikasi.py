"""Notifikasi internal: izin, idempotensi, email opsional, dan ketahanan kegagalan."""

import smtplib

import pytest
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.catalog.models import Kategori, Produk, Varian
from apps.inventory.services import add_stock
from apps.notifications import services as notif
from apps.notifications.models import Notification
from apps.orders.models import Pesanan
from apps.pos import services as pos_services
from apps.pos.models import Employee

URL = "/api/v1/notifikasi/"
PASSWORD = "rahasia-kuat-1"


def _klien(user):
    c = APIClient()
    c.force_login(user)
    return c


@pytest.fixture
def admin(db):
    return User.objects.create_user(
        email="admin-notif@mankota.test",
        password=PASSWORD,
        role=User.Role.ADMIN,
        otp_enabled=True,
    )


@pytest.fixture
def kasir_user(db):
    return User.objects.create_user(
        email="kasir-notif@mankota.test", password=PASSWORD, role=User.Role.KASIR
    )


@pytest.fixture
def user(db):
    return User.objects.create_user(
        email="user-notif@mankota.test", password=PASSWORD, role=User.Role.USER
    )


def test_api_hanya_menampilkan_notifikasi_milik_sendiri(admin, user):
    notif.kirim(user, kind="payment_success", title="Milik user", key="k1")
    notif.kirim(admin, kind="new_order", title="Milik admin", key="k2")

    klien_user = _klien(user)
    data = klien_user.get(URL).json()
    assert data["count"] == 1
    assert data["results"][0]["title"] == "Milik user"
    assert data["jumlah_belum_dibaca"] == 1

    data_admin = _klien(admin).get(URL).json()
    assert [n["title"] for n in data_admin["results"]] == ["Milik admin"]
    assert APIClient().get(URL).status_code == 403


def test_tandai_baca_dan_baca_semua_hanya_milik_sendiri(admin, user):
    n1 = notif.kirim(user, kind="payment_success", title="Satu", key="k1")
    n2 = notif.kirim(user, kind="order_shipped", title="Dua", key="k2")
    milik_admin = notif.kirim(admin, kind="new_order", title="Admin", key="k3")

    klien = _klien(user)
    # Notifikasi pengguna lain tidak bisa ditandai.
    assert klien.post(f"{URL}{milik_admin.pk}/baca/").status_code == 404

    r = klien.post(f"{URL}{n1.pk}/baca/")
    assert r.status_code == 200 and r.json()["is_read"] is True
    assert klien.get(URL).json()["jumlah_belum_dibaca"] == 1

    r = klien.post(f"{URL}baca-semua/")
    assert r.json()["jumlah_dibaca"] == 1
    assert klien.get(URL).json()["jumlah_belum_dibaca"] == 0
    n2.refresh_from_db()
    assert n2.is_read is True

    milik_admin.refresh_from_db()
    assert milik_admin.is_read is False


def test_kirim_idempoten_per_pengguna_dan_kunci(user, admin):
    notif.kirim(user, kind="payment_success", title="Bayar", key="order-paid-X")
    notif.kirim(user, kind="payment_success", title="Bayar lagi", key="order-paid-X")
    assert Notification.objects.filter(user=user, key="order-paid-X").count() == 1

    # Kunci peristiwa sama untuk admin adalah baris terpisah (penerima berbeda).
    notif.kirim(admin, kind="payment_success", title="Bayar", key="order-paid-X")
    assert Notification.objects.filter(key="order-paid-X").count() == 2


def test_kegagalan_notifikasi_tidak_menggagalkan_transaksi(kasir_user, monkeypatch):
    def rusak(*args, **kwargs):
        raise RuntimeError("tabel notifikasi bermasalah")

    monkeypatch.setattr(Notification.objects, "get_or_create", rusak)

    kategori = Kategori.objects.create(
        nama="Batik Pria", slug="batik-pria", label_pendek="Pria"
    )
    produk = Produk.objects.create(
        nama="Kemeja Parang",
        slug="kemeja-parang",
        kategori=kategori,
        bentuk="kemeja",
        warna_utama="indigo",
        harga=365_000,
    )
    varian = Varian.objects.create(
        produk=produk, warna="indigo", ukuran="M", sku="KP-ID-M", harga_beli=200_000
    )
    add_stock(varian.pk, 5)
    karyawan = Employee.objects.create(name="Sari", user=kasir_user)
    pos_services.open_shift(karyawan, 500_000, kasir_user)

    klien = _klien(kasir_user)
    r = klien.post(
        "/api/v1/kasir/transaksi/",
        {
            "item": [{"varian_id": varian.pk, "jumlah": 1}],
            "metode_bayar": "tunai",
            "uang_diterima": 400_000,
        },
        format="json",
        headers={"Idempotency-Key": "notif-gagal-1"},
    )
    assert r.status_code == 201, r.content
    assert Pesanan.objects.filter(channel=Pesanan.Channel.POS).count() == 1


def test_transaksi_pos_membuat_notifikasi_kasir_idempoten(kasir_user):
    kategori = Kategori.objects.create(
        nama="Batik Pria", slug="batik-pria", label_pendek="Pria"
    )
    produk = Produk.objects.create(
        nama="Kemeja Parang",
        slug="kemeja-parang",
        kategori=kategori,
        bentuk="kemeja",
        warna_utama="indigo",
        harga=365_000,
    )
    varian = Varian.objects.create(
        produk=produk, warna="indigo", ukuran="M", sku="KP-ID-M", harga_beli=200_000
    )
    add_stock(varian.pk, 5)
    karyawan = Employee.objects.create(name="Sari", user=kasir_user)
    pos_services.open_shift(karyawan, 500_000, kasir_user)

    klien = _klien(kasir_user)
    data = {
        "item": [{"varian_id": varian.pk, "jumlah": 1}],
        "metode_bayar": "qris",
    }
    headers = {"Idempotency-Key": "notif-pos-1"}
    assert (
        klien.post(
            "/api/v1/kasir/transaksi/", data, format="json", headers=headers
        ).status_code
        == 201
    )
    # Retry dengan key sama mengembalikan pesanan yang sama, bukan notifikasi baru.
    assert (
        klien.post(
            "/api/v1/kasir/transaksi/", data, format="json", headers=headers
        ).status_code
        == 200
    )

    rows = Notification.objects.filter(user=kasir_user)
    assert rows.count() == 1
    assert rows.get().kind == Notification.Kind.POS_TRANSACTION
    assert rows.get().link == "/kasir/riwayat"


def test_email_tidak_dikirim_tanpa_smtp(
    user, settings, mailoutbox, django_capture_on_commit_callbacks
):
    settings.EMAIL_HOST = ""
    settings.EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
    with django_capture_on_commit_callbacks(execute=True):
        notif.kirim(user, kind="payment_success", title="Bayar", key="email-1")
    assert mailoutbox == []


def test_email_dikirim_setelah_commit_bila_smtp_dikonfigurasi(
    user, settings, mailoutbox, django_capture_on_commit_callbacks
):
    settings.EMAIL_HOST = "smtp.contoh.test"
    settings.EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
    with django_capture_on_commit_callbacks(execute=True):
        notif.kirim(
            user,
            kind="payment_success",
            title="Pembayaran berhasil",
            message="Pesanan MK-1 dibayar.",
            key="email-2",
        )
    assert len(mailoutbox) == 1
    assert mailoutbox[0].to == [user.email]
    assert "MK-1" in mailoutbox[0].body


def test_kegagalan_email_tidak_melempar(
    user, settings, django_capture_on_commit_callbacks, monkeypatch
):
    settings.EMAIL_HOST = "smtp.contoh.test"

    def gagal(*args, **kwargs):
        raise OSError("smtp mati")

    monkeypatch.setattr("apps.notifications.services.send_mail", gagal)
    with django_capture_on_commit_callbacks(execute=True):
        n = notif.kirim(user, kind="payment_success", title="Bayar", key="email-3")
    assert n is not None


@pytest.mark.parametrize("mode", ["timeout", "koneksi", "auth"])
def test_smtp_timeout_koneksi_dan_auth_gagal_tidak_menggagalkan_notifikasi(
    user, settings, django_capture_on_commit_callbacks, monkeypatch, caplog, mode
):
    settings.EMAIL_HOST = "smtp.contoh.test"
    settings.EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
    settings.EMAIL_HOST_USER = "pengirim@mankota.test"
    settings.EMAIL_HOST_PASSWORD = "rahasia-smtp-uji"
    settings.EMAIL_USE_TLS = False
    settings.EMAIL_TIMEOUT = 7
    tercatat = {}

    class SMTPGagal:
        def __init__(self, host, port, timeout=None, **kwargs):
            tercatat["timeout"] = timeout
            if mode == "koneksi":
                raise ConnectionRefusedError("koneksi ditolak")

        def ehlo(self):
            pass

        def login(self, username, password):
            if mode == "auth":
                raise smtplib.SMTPAuthenticationError(535, b"auth gagal")

        def sendmail(self, from_addr, to_addrs, msg):
            if mode == "timeout":
                raise TimeoutError("batas waktu habis")
            return {}

        def quit(self):
            pass

        def close(self):
            pass

    monkeypatch.setattr("django.core.mail.backends.smtp.smtplib.SMTP", SMTPGagal)
    with caplog.at_level("WARNING"):
        with django_capture_on_commit_callbacks(execute=True):
            n = notif.kirim(
                user, kind="payment_success", title="Bayar", key=f"email-smtp-{mode}"
            )

    assert n is not None
    assert Notification.objects.filter(user=user, key=f"email-smtp-{mode}").exists()
    assert tercatat["timeout"] == 7
    log = caplog.text
    assert "Gagal mengirim email notifikasi" in log
    assert user.email not in log
    assert "rahasia-smtp-uji" not in log


def test_email_tidak_dikirim_ulang_saat_notifikasi_idempoten(
    user, settings, mailoutbox, django_capture_on_commit_callbacks
):
    settings.EMAIL_HOST = "smtp.contoh.test"
    settings.EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
    with django_capture_on_commit_callbacks(execute=True):
        notif.kirim(user, kind="payment_success", title="Bayar", key="email-ulang")
        notif.kirim(user, kind="payment_success", title="Bayar", key="email-ulang")
    assert len(mailoutbox) == 1
