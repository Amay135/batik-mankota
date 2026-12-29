"""CSRF pada endpoint autentikasi: masuk/daftar anonim wajib token + Origin tepercaya."""

import pytest
from django.core.cache import cache
from rest_framework.test import APIClient

from apps.accounts.models import User

PASSWORD = "rahasia-kuat-1"
MASUK = "/api/v1/auth/masuk/"
DAFTAR = "/api/v1/auth/daftar/"
CSRF = "/api/v1/auth/csrf/"
ASING = "https://jahat.example"


@pytest.fixture(autouse=True)
def _bersih():
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def user(db):
    return User.objects.create_user(
        email="csrf@mankota.test", password=PASSWORD, nama_lengkap="Pengguna CSRF"
    )


def _klien():
    return APIClient(enforce_csrf_checks=True)


def _token(klien):
    r = klien.get(CSRF)
    assert r.status_code == 200
    return r.json()["csrf"]


def _masuk(klien, token, **extra):
    return klien.post(
        MASUK,
        {"email": "csrf@mankota.test", "password": PASSWORD},
        format="json",
        HTTP_X_CSRFTOKEN=token,
        **extra,
    )


def _daftar(klien, token=None, **extra):
    headers = {"HTTP_X_CSRFTOKEN": token} if token else {}
    return klien.post(
        DAFTAR,
        {
            "email": "baru-csrf@mankota.test",
            "password": PASSWORD,
            "nama_lengkap": "Pendaftar CSRF",
        },
        format="json",
        **headers,
        **extra,
    )


def test_login_tanpa_csrf_ditolak(user):
    klien = _klien()
    r = klien.post(
        MASUK,
        {"email": user.email, "password": PASSWORD},
        format="json",
    )
    assert r.status_code == 403
    assert "sessionid" not in r.cookies
    assert klien.get("/api/v1/auth/saya/").status_code == 403


def test_register_tanpa_csrf_ditolak(db):
    klien = _klien()
    r = _daftar(klien)
    assert r.status_code == 403
    assert not User.objects.filter(email="baru-csrf@mankota.test").exists()
    assert "sessionid" not in r.cookies


@pytest.mark.parametrize("origin", [ASING, "http://localhost:9999"])
def test_login_dengan_origin_asing_ditolak_walau_token_valid(user, origin):
    klien = _klien()
    token = _token(klien)
    r = _masuk(klien, token, HTTP_ORIGIN=origin)
    assert r.status_code == 403
    assert "sessionid" not in r.cookies
    r2 = _masuk(klien, token, HTTP_ORIGIN=origin, HTTP_HOST="testserver")
    assert r2.status_code == 403


def test_register_dengan_origin_asing_ditolak_walau_token_valid(db):
    klien = _klien()
    token = _token(klien)
    r = _daftar(klien, token, HTTP_ORIGIN=ASING)
    assert r.status_code == 403
    assert not User.objects.filter(email="baru-csrf@mankota.test").exists()


def test_login_dengan_csrf_valid_berhasil_dan_set_cookie_sesi(user):
    klien = _klien()
    token = _token(klien)
    r = _masuk(klien, token)
    assert r.status_code == 200, r.content
    assert r.json()["email"] == user.email
    cookie = r.cookies["sessionid"]
    assert cookie["httponly"] is True
    assert cookie["samesite"] == "Lax"
    # Sesi benar-benar berlaku untuk request berikutnya.
    assert klien.get("/api/v1/auth/saya/").json()["email"] == user.email


def test_register_dengan_csrf_valid_berhasil_dan_set_cookie_sesi(db):
    klien = _klien()
    token = _token(klien)
    r = _daftar(klien, token)
    assert r.status_code == 201, r.content
    assert r.json()["role"] == "user"
    cookie = r.cookies["sessionid"]
    assert cookie["httponly"] is True
    assert cookie["samesite"] == "Lax"
    assert klien.get("/api/v1/auth/saya/").status_code == 200


def test_origin_frontend_tepercaya_diterima(user, settings):
    settings.CSRF_TRUSTED_ORIGINS = ["http://localhost:3000"]
    klien = _klien()
    token = _token(klien)
    r = _masuk(klien, token, HTTP_ORIGIN="http://localhost:3000")
    assert r.status_code == 200, r.content


def test_csrf_endpoint_merotasi_token_dan_token_basi_ditolak(user):
    klien = _klien()
    token_lama = _token(klien)
    token_baru = _token(klien)
    assert token_baru != token_lama
    # Token lama tidak berlaku setelah rotasi; klien harus memakai token terbaru.
    assert _masuk(klien, token_lama).status_code == 403
    assert _masuk(klien, token_baru).status_code == 200


def test_endpoint_auth_terautentikasi_tetap_wajib_csrf(user):
    klien = _klien()
    assert _masuk(klien, _token(klien)).status_code == 200

    assert (
        klien.patch(
            "/api/v1/auth/saya/", {"nama_lengkap": "Tanpa Token"}, format="json"
        ).status_code
        == 403
    )
    assert klien.post("/api/v1/auth/keluar/").status_code == 403

    # Ambil token terbaru dari cookie (login merotasi token) lalu ulangi.
    token = klien.cookies["csrftoken"].value
    assert (
        klien.patch(
            "/api/v1/auth/saya/",
            {"nama_lengkap": "Dengan Token"},
            format="json",
            HTTP_X_CSRFTOKEN=token,
        ).status_code
        == 200
    )
    assert klien.post("/api/v1/auth/keluar/", HTTP_X_CSRFTOKEN=token).status_code == 204
