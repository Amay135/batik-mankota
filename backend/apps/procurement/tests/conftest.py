import time

import pytest
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.accounts.permissions import ADMIN_2FA_AT_SESSION_KEY, ADMIN_2FA_SESSION_KEY
from apps.catalog.models import Kategori, Motif, Produk, Varian
from apps.procurement.models import Supplier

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
        email="admin-pengadaan@mankota.test",
        password=PASSWORD,
        nama_lengkap="Admin",
        role=User.Role.ADMIN,
        otp_enabled=True,
        otp_secret="JBSWY3DPEHPK3PXP",
    )


@pytest.fixture
def kasir(db):
    return User.objects.create_user(
        email="kasir-pengadaan@mankota.test",
        password=PASSWORD,
        nama_lengkap="Kasir",
        role=User.Role.KASIR,
    )


@pytest.fixture
def user(db):
    return User.objects.create_user(
        email="user-pengadaan@mankota.test",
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


@pytest.fixture
def pemasok(db):
    return Supplier.objects.create(
        nama="PT Batik Sumber",
        kontak="Rina",
        telepon="081234567890",
        email="sumber@mankota.test",
        alamat="Jl. Solo 1",
    )


@pytest.fixture
def varian(db):
    kategori = Kategori.objects.create(nama="Pria", slug="pria", label_pendek="Pria")
    motif = Motif.objects.create(nama="Parang", slug="parang")
    produk = Produk.objects.create(
        nama="Kemeja Parang",
        slug="kemeja-parang",
        kategori=kategori,
        teknik="cap",
        motif=motif,
        bentuk="kemeja",
        warna_utama="indigo",
        harga=150_000,
    )
    return Varian.objects.create(
        produk=produk, warna="indigo", ukuran="L", sku="PND-A", harga_beli=70_000
    )


@pytest.fixture
def varian_b(varian):
    return Varian.objects.create(
        produk=varian.produk,
        warna="soga",
        ukuran="M",
        sku="PND-B",
        harga_beli=80_000,
    )
