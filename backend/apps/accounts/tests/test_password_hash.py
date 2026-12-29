"""Argon2 aktif, hash lama tetap bisa login, dan diupgrade otomatis saat login."""

import pytest
from django.contrib.auth.hashers import check_password, make_password
from django.core.cache import cache
from django.test import override_settings
from rest_framework.test import APIClient

from apps.accounts.models import User

SANDI = "rahasia-kuat-1"
HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2SHA1PasswordHasher",
    "django.contrib.auth.hashers.ScryptPasswordHasher",
]


@pytest.fixture(autouse=True)
def _bersihkan_cache():
    cache.clear()
    yield
    cache.clear()


def test_pengaturan_dasar_memakai_argon2_lebih_dulu():
    from config.settings import base

    assert base.PASSWORD_HASHERS[0] == HASHERS[0]
    assert HASHERS[1] in base.PASSWORD_HASHERS


@pytest.mark.django_db
@override_settings(PASSWORD_HASHERS=HASHERS)
def test_login_hash_lama_pbkdf2_diupgrade_ke_argon2():
    hash_lama = make_password(SANDI, hasher="pbkdf2_sha256")
    assert hash_lama.startswith("pbkdf2_sha256$")
    user = User.objects.create(
        email="lama@mankota.test",
        nama_lengkap="Pengguna Lama",
        password=hash_lama,
    )

    respons = APIClient().post(
        "/api/v1/auth/masuk/",
        {"email": user.email, "password": SANDI},
        format="json",
    )
    assert respons.status_code == 200, respons.content

    user.refresh_from_db()
    assert user.password.startswith("argon2")
    assert check_password(SANDI, user.password)


@pytest.mark.django_db
@override_settings(PASSWORD_HASHERS=HASHERS)
def test_pengguna_baru_memakai_argon2_dan_bisa_login():
    user = User.objects.create_user(
        email="baru@mankota.test", password=SANDI, nama_lengkap="Pengguna Baru"
    )
    assert user.password.startswith("argon2")

    respons = APIClient().post(
        "/api/v1/auth/masuk/",
        {"email": user.email, "password": SANDI},
        format="json",
    )
    assert respons.status_code == 200, respons.content
    user.refresh_from_db()
    assert user.password.startswith("argon2")
