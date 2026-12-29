"""Rate limit endpoint provider eksternal; webhook tidak ikut dibatasi."""

import pytest
from django.core.cache import cache
from rest_framework.test import APIClient

from apps.accounts.models import User


@pytest.fixture(autouse=True)
def _bersihkan_cache():
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def pembeli(db):
    return User.objects.create_user(
        email="pembeli-throttle@mankota.test",
        password="rahasia-kuat-1",
        nama_lengkap="Pembeli",
    )


def _klien(user):
    klien = APIClient()
    klien.force_authenticate(user=user)
    return klien


def test_opsi_ongkir_dibatasi_per_pengguna(pembeli):
    klien = _klien(pembeli)
    for _ in range(20):
        assert klien.get("/api/v1/ongkir/opsi/?kode_pos=12").status_code == 400

    ditolak = klien.get("/api/v1/ongkir/opsi/?kode_pos=12")
    assert ditolak.status_code == 429
    assert ditolak.json()["code"] == "RATE_LIMITED"

    lain = User.objects.create_user(
        email="lain@mankota.test", password="rahasia-kuat-1", nama_lengkap="Lain"
    )
    assert _klien(lain).get("/api/v1/ongkir/opsi/?kode_pos=12").status_code == 400


def test_checkout_dibatasi_per_pengguna(pembeli):
    klien = _klien(pembeli)
    for i in range(10):
        respons = klien.post(
            "/api/v1/pesanan/",
            {"nama_lengkap": "x"},
            format="json",
            headers={"Idempotency-Key": f"throttle-{i}"},
        )
        assert respons.status_code == 400

    ditolak = klien.post(
        "/api/v1/pesanan/",
        {"nama_lengkap": "x"},
        format="json",
        headers={"Idempotency-Key": "throttle-akhir"},
    )
    assert ditolak.status_code == 429
    assert ditolak.json()["code"] == "RATE_LIMITED"

    # GET daftar pesanan tidak ikut throttle checkout.
    assert klien.get("/api/v1/pesanan/").status_code == 200


def test_webhook_tidak_terhambat_throttle():
    klien = APIClient()
    for _ in range(25):
        bayar = klien.post("/api/v1/pembayaran/webhook/", {}, format="json")
        kirim = klien.post("/api/v1/pengiriman/webhook/", {}, format="json")
        assert bayar.status_code == 403
        # Ping kosong Biteship diterima 200 tanpa secret dan tidak di-throttle.
        assert kirim.status_code == 200
    # Payload berisi data tanpa secret tetap ditolak 403, bukan 429.
    for _ in range(25):
        tolak = klien.post(
            "/api/v1/pengiriman/webhook/", {"order_id": "bsid-1"}, format="json"
        )
        assert tolak.status_code == 403
