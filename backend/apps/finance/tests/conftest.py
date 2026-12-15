import time

import pytest
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.accounts.permissions import ADMIN_2FA_AT_SESSION_KEY, ADMIN_2FA_SESSION_KEY

PASSWORD = "rahasia-kuat-1"


def _client(user):
    client = APIClient()
    client.force_login(user)
    return client


def _verified_client(user):
    client = _client(user)
    session = client.session
    session[ADMIN_2FA_SESSION_KEY] = user.pk
    session[ADMIN_2FA_AT_SESSION_KEY] = int(time.time())
    session.save()
    return client


@pytest.fixture
def admin(db):
    return User.objects.create_user(
        email="admin-keuangan@mankota.test",
        password=PASSWORD,
        nama_lengkap="Admin",
        role=User.Role.ADMIN,
        otp_enabled=True,
        otp_secret="JBSWY3DPEHPK3PXP",
    )


@pytest.fixture
def kasir(db):
    return User.objects.create_user(
        email="kasir-keuangan@mankota.test",
        password=PASSWORD,
        nama_lengkap="Kasir",
        role=User.Role.KASIR,
    )


@pytest.fixture
def user(db):
    return User.objects.create_user(
        email="user-keuangan@mankota.test",
        password=PASSWORD,
        nama_lengkap="Pelanggan",
    )


@pytest.fixture
def verified(admin):
    return _verified_client(admin)


@pytest.fixture
def unverified(admin):
    return _client(admin)


@pytest.fixture
def kasir_client(kasir):
    return _client(kasir)


@pytest.fixture
def user_client(user):
    return _client(user)
