"""Penanganan refund manual admin: izin, validasi, idempotensi, audit, filter."""

import time

import pytest
from django.core.cache import cache
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts import totp
from apps.accounts.models import User
from apps.accounts.permissions import ADMIN_2FA_AT_SESSION_KEY, ADMIN_2FA_SESSION_KEY
from apps.audit.models import AuditLog
from apps.notifications.models import Notification
from apps.orders import services
from apps.orders.models import Pesanan, RiwayatStatusPesanan
from apps.pos.models import CashShift, Employee

PASSWORD = "rahasia-kuat-1"
LIST_URL = "/api/v1/admin/pesanan/"


@pytest.fixture(autouse=True)
def _cache():
    cache.clear()


def _user(email, role=User.Role.USER, **extra):
    return User.objects.create_user(
        email=email,
        password=PASSWORD,
        nama_lengkap=email.split("@")[0],
        role=role,
        **extra,
    )


@pytest.fixture
def admin(db):
    return _user(
        "admin-refund@mankota.test",
        User.Role.ADMIN,
        otp_enabled=True,
        otp_secret=totp.generate_secret(),
    )


@pytest.fixture
def kasir(db):
    return _user("kasir-refund@mankota.test", User.Role.KASIR)


@pytest.fixture
def pembeli(db):
    return _user("pembeli-refund@mankota.test")


def _admin_client(user, *, verified=True):
    c = APIClient()
    c.force_login(user)
    if verified:
        session = c.session
        session[ADMIN_2FA_SESSION_KEY] = user.pk
        session[ADMIN_2FA_AT_SESSION_KEY] = int(time.time())
        session.save()
    return c


def _online(
    pembeli, nomor, *, perlu_refund=False, status=Pesanan.Status.BATAL, **extra
):
    return Pesanan.objects.create(
        nomor=nomor,
        user=pembeli,
        status=status,
        nama_lengkap="Rina Wulandari",
        whatsapp="0812 8690 1234",
        email="rina@email.com",
        alamat="Jl. A",
        kurir="JNE Reguler",
        kurir_kode="jne",
        layanan_kode="reg",
        subtotal=365_000,
        ongkir=10_000,
        total=375_000,
        metode_bayar=Pesanan.Metode.TRANSFER,
        id_transaksi="trx-1",
        perlu_refund=perlu_refund,
        **extra,
    )


def _url(nomor):
    return f"{LIST_URL}{nomor}/refund/"


def test_hanya_admin_terverifikasi_yang_boleh_menandai_refund(admin, kasir, pembeli):
    p = _online(pembeli, "MK-RF-1", perlu_refund=True)
    pembeli_client = APIClient()
    pembeli_client.force_login(pembeli)
    kasir_client = APIClient()
    kasir_client.force_login(kasir)

    # Tamu, pembeli, kasir, dan admin belum 2FA ditolak; data tidak berubah.
    assert APIClient().post(_url(p.nomor), {"catatan": "x"}).status_code in (401, 403)
    assert pembeli_client.post(_url(p.nomor), {"catatan": "x"}).status_code == 403
    assert kasir_client.post(_url(p.nomor), {"catatan": "x"}).status_code == 403
    assert (
        _admin_client(admin, verified=False)
        .post(_url(p.nomor), {"catatan": "x"})
        .status_code
        == 403
    )
    p.refresh_from_db()
    assert p.refund_selesai_pada is None and not AuditLog.objects.exists()

    r = _admin_client(admin).post(
        _url(p.nomor), {"catatan": "Refund TRX-1"}, format="json"
    )
    assert r.status_code == 200, r.content
    p.refresh_from_db()
    assert p.refund_selesai_pada is not None


def test_tandai_selesai_menyimpan_admin_catatan_audit_tanpa_mengubah_status(
    admin, pembeli
):
    p = _online(pembeli, "MK-RF-2", perlu_refund=True)
    awal_riwayat = p.riwayat.count()

    r = _admin_client(admin).post(
        _url(p.nomor), {"catatan": "Transfer balik BCA ref 123"}, format="json"
    )
    assert r.status_code == 200, r.content
    data = r.json()
    assert data["status"] == "dibatalkan"
    assert data["refund_selesai_pada"] is not None
    assert data["refund_diproses_oleh_email"] == admin.email
    assert data["refund_catatan"] == "Transfer balik BCA ref 123"
    assert data["perlu_refund"] is True

    p.refresh_from_db()
    assert p.status == Pesanan.Status.BATAL
    assert p.dibayar_pada is None
    assert p.refund_diproses_oleh_id == admin.pk
    assert p.riwayat.count() == awal_riwayat + 1
    riwayat = p.riwayat.last()
    assert riwayat.sumber == RiwayatStatusPesanan.Sumber.ADMIN
    assert riwayat.aktor_id == admin.pk
    assert "Refund manual ditandai selesai" in riwayat.catatan

    audit = AuditLog.objects.get(action=AuditLog.Action.MANUAL_REFUND)
    assert audit.actor_id == admin.pk and audit.entity_id == p.nomor
    assert audit.after["refund_selesai"] is True
    assert audit.after["refund_catatan"] == "Transfer balik BCA ref 123"


def test_permintaan_berulang_idempoten_tanpa_audit_riwayat_notifikasi_ganda(
    admin, pembeli
):
    p = _online(pembeli, "MK-RF-3", perlu_refund=True)
    c = _admin_client(admin)

    r1 = c.post(_url(p.nomor), {"catatan": "ref-1"}, format="json")
    assert r1.status_code == 200
    selesai_awal = r1.json()["refund_selesai_pada"]
    jumlah_riwayat = p.riwayat.count()
    jumlah_notif = Notification.objects.count()

    for catatan in ("ref-1", "catatan lain"):
        r2 = c.post(_url(p.nomor), {"catatan": catatan}, format="json")
        assert r2.status_code == 200
        assert r2.json()["refund_selesai_pada"] == selesai_awal
        assert r2.json()["refund_catatan"] == "ref-1"

    assert AuditLog.objects.filter(action=AuditLog.Action.MANUAL_REFUND).count() == 1
    assert p.riwayat.count() == jumlah_riwayat
    assert Notification.objects.count() == jumlah_notif


def test_bukan_kasus_refund_dan_catatan_terlalu_panjang_ditolak(admin, pembeli):
    biasa = _online(pembeli, "MK-RF-4", perlu_refund=False)
    c = _admin_client(admin)

    r = c.post(_url(biasa.nomor), {"catatan": "x"}, format="json")
    assert r.status_code == 409
    assert r.json()["code"] == "BUKAN_KASUS_REFUND"
    assert r.json()["message"]
    assert not AuditLog.objects.exists()

    kasus = _online(pembeli, "MK-RF-5", perlu_refund=True)
    r = c.post(_url(kasus.nomor), {"catatan": "x" * 301}, format="json")
    assert r.status_code == 400
    kasus.refresh_from_db()
    assert kasus.refund_selesai_pada is None


def test_flag_refund_pada_pesanan_yang_tidak_dibatalkan_ditolak(admin, pembeli):
    p = _online(
        pembeli,
        "MK-RF-6",
        perlu_refund=True,
        status=Pesanan.Status.DIBAYAR,
    )
    r = _admin_client(admin).post(_url(p.nomor), {}, format="json")
    assert r.status_code == 409
    assert r.json()["code"] == "BUKAN_KASUS_REFUND"


def test_pesanan_pos_tidak_bisa_ditandai_refund(admin, pembeli):
    karyawan = Employee.objects.create(name="Kasir Satu")
    shift = CashShift.objects.create(
        employee=karyawan,
        holder_name="Kasir Satu",
        opening_cash=0,
        opened_by=admin,
    )
    pos = Pesanan.objects.create(
        nomor="POS-RF-1",
        channel=Pesanan.Channel.POS,
        kasir=admin,
        shift=shift,
        status=Pesanan.Status.DIBAYAR,
        metode_bayar=Pesanan.Metode.TUNAI,
        cash_received=100_000,
        subtotal=100_000,
        total=100_000,
    )
    assert _admin_client(admin).post(_url(pos.nomor), {}).status_code == 404


def test_filter_daftar_dan_ringkasan_refund(admin, pembeli):
    _online(pembeli, "MK-RF-7", perlu_refund=True)
    _online(
        pembeli,
        "MK-RF-8",
        perlu_refund=True,
        refund_selesai_pada=timezone.now(),
        refund_diproses_oleh=admin,
        refund_catatan="selesai",
    )
    _online(pembeli, "MK-RF-9", perlu_refund=False)
    c = _admin_client(admin)

    perlu = c.get(f"{LIST_URL}?status_refund=perlu").json()
    assert [p["nomor"] for p in perlu["results"]] == ["MK-RF-7"]

    selesai = c.get(f"{LIST_URL}?status_refund=selesai").json()
    assert [p["nomor"] for p in selesai["results"]] == ["MK-RF-8"]
    assert selesai["results"][0]["refund_selesai_pada"] is not None

    assert c.get(f"{LIST_URL}?status_refund=tidak-valid").status_code == 400


def test_layanan_tandai_refund_tidak_menyentuh_stok(admin, pembeli, monkeypatch):
    p = _online(pembeli, "MK-RF-10", perlu_refund=True)
    dipanggil = []
    monkeypatch.setattr(services, "add_stock", lambda *a, **k: dipanggil.append(a))
    assert _admin_client(admin).post(_url(p.nomor), {}).status_code == 200
    assert dipanggil == []
