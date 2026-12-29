"""Kebijakan cache saat Redis mati: publik fail-open, auth/throttle/2FA fail-closed."""

import pytest
from django.core.cache import cache, caches
from django.test import override_settings
from redis.exceptions import ConnectionError as RedisConnectionError
from rest_framework.test import APIClient

from apps.accounts import services, totp
from apps.accounts.models import User
from apps.accounts.throttling import CacheKeamananTidakTersedia

CACHES_REDIS_MATI = {
    "default": {
        "BACKEND": "config.cache.RedisCacheAman",
        "LOCATION": "redis://127.0.0.1:1/0",
        "OPTIONS": {"socket_connect_timeout": 0.2, "socket_timeout": 0.2},
    }
}
CACHES_LOKAL = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "uji-pulih-redis",
    }
}


def test_operasi_cache_mengembalikan_nilai_aman_saat_redis_mati():
    with override_settings(CACHES=CACHES_REDIS_MATI):
        c = caches["default"]
        assert c.tersedia() is False
        assert c.get("kunci") is None
        c.set("kunci", 1, 10)
        assert c.add("kunci", 1, 10) is False
        assert c.delete("kunci") is False
        assert c.delete_many(["a", "b"]) == 0
        assert c.get_many(["a", "b"]) == {}


def test_tersedia_bergerak_saat_koneksi_redis_pulih():
    with override_settings(CACHES=CACHES_REDIS_MATI):
        backend = caches["default"]
        assert backend.tersedia() is False

        class KlienPulih:
            def get(self, key, default=None):
                return default

        backend.__dict__["_cache"] = KlienPulih()
        assert backend.tersedia() is True

        class KlienMati:
            def get(self, key, default=None):
                raise RedisConnectionError("mati")

        backend.__dict__["_cache"] = KlienMati()
        assert backend.tersedia() is False


@pytest.mark.django_db
def test_redis_mati_cache_publik_jalan_tetapi_login_dan_throttle_503():
    admin = User.objects.create_user(
        email="admin-mati@mankota.test",
        password="rahasia-kuat-1",
        nama_lengkap="Admin Mati",
        role=User.Role.ADMIN,
        otp_enabled=True,
        otp_secret=totp.generate_secret(),
    )
    klien_admin = APIClient()
    assert (
        klien_admin.post(
            "/api/v1/auth/masuk/",
            {"email": admin.email, "password": "rahasia-kuat-1"},
            format="json",
        ).status_code
        == 200
    )
    pembeli = User.objects.create_user(
        email="pembeli-mati@mankota.test",
        password="rahasia-kuat-1",
        nama_lengkap="Pembeli Mati",
    )
    klien_pembeli = APIClient()
    klien_pembeli.force_authenticate(user=pembeli)

    with override_settings(CACHES=CACHES_REDIS_MATI):
        # Cache publik tetap dilayani tanpa Redis.
        assert APIClient().get("/api/v1/pengaturan/publik/").status_code == 200
        assert APIClient().get("/api/v1/katalog/produk/").status_code == 200

        # Login, daftar, 2FA, dan endpoint eksternal ditolak (fail-closed).
        for respons in (
            APIClient().post(
                "/api/v1/auth/masuk/",
                {"email": "tidak-ada@mankota.test", "password": "salah"},
                format="json",
            ),
            APIClient().post(
                "/api/v1/auth/daftar/",
                {
                    "email": "baru@mankota.test",
                    "password": "rahasia-kuat-1",
                    "nama_lengkap": "Baru",
                },
                format="json",
            ),
            klien_admin.post(
                "/api/v1/auth/2fa/verify/",
                {"code": totp.code_at(admin.otp_secret)},
                format="json",
            ),
            klien_pembeli.get("/api/v1/ongkir/opsi/?kode_pos=57126"),
        ):
            assert respons.status_code == 503
            assert respons.json()["code"] == "CACHE_KEAMANAN_TIDAK_TERSEDIA"

        with pytest.raises(CacheKeamananTidakTersedia):
            services.periksa_kode_2fa(admin, totp.code_at(admin.otp_secret))


@pytest.mark.django_db
def test_redis_pulih_login_dan_throttle_aktif_kembali():
    with override_settings(CACHES=CACHES_REDIS_MATI):
        respons = APIClient().post(
            "/api/v1/auth/masuk/",
            {"email": "tidak-ada@mankota.test", "password": "salah"},
            format="json",
        )
        assert respons.status_code == 503

    with override_settings(CACHES=CACHES_LOKAL):
        cache.clear()
        klien = APIClient()
        for _ in range(10):
            assert (
                klien.post(
                    "/api/v1/auth/masuk/",
                    {"email": "tidak-ada@mankota.test", "password": "salah"},
                    format="json",
                ).status_code
                == 400
            )
        ditolak = klien.post(
            "/api/v1/auth/masuk/",
            {"email": "tidak-ada@mankota.test", "password": "salah"},
            format="json",
        )
        assert ditolak.status_code == 429
        assert ditolak.json()["code"] == "RATE_LIMITED"
