"""Katalog kasir: produk/varian aktif, stok tersedia, pencarian, filter, izin."""

import time

import pytest
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.accounts.permissions import ADMIN_2FA_AT_SESSION_KEY, ADMIN_2FA_SESSION_KEY
from apps.catalog.models import Kategori, Produk, Varian
from apps.inventory.services import add_stock, reserve

URL = "/api/v1/kasir/produk/"
PASSWORD = "rahasia-kuat-1"


def _klien(user):
    client = APIClient()
    client.force_login(user)
    return client


@pytest.fixture
def kasir(db):
    user = User.objects.create_user(
        email="kasir-katalog@mankota.test", password=PASSWORD, role=User.Role.KASIR
    )
    return _klien(user)


@pytest.fixture
def produk(db):
    kategori = Kategori.objects.create(
        nama="Batik Pria", slug="batik-pria", label_pendek="Pria"
    )
    return Produk.objects.create(
        nama="Kemeja Parang",
        slug="kemeja-parang",
        kategori=kategori,
        bentuk="kemeja",
        warna_utama="indigo",
        harga=365_000,
    )


@pytest.fixture
def varian(db, produk):
    v = Varian.objects.create(
        produk=produk, warna="indigo", ukuran="M", sku="KP-ID-M", harga_beli=200_000
    )
    add_stock(v.pk, 10)
    return v


def test_hanya_produk_dan_varian_aktif_dengan_stok_tersedia(kasir, produk, varian):
    Varian.objects.create(
        produk=produk, warna="soga", ukuran="L", sku="KP-SG-L", aktif=False
    )
    produk_nonaktif = Produk.objects.create(
        nama="Produk Arsip",
        slug="produk-arsip",
        kategori=produk.kategori,
        bentuk="kemeja",
        warna_utama="soga",
        harga=100_000,
        aktif=False,
    )
    v_arsip = Varian.objects.create(
        produk=produk_nonaktif, warna="soga", ukuran="M", sku="ARSIP-M"
    )
    add_stock(v_arsip.pk, 5)
    # 2 unit direservasi pesanan online -> tersedia 8, bukan 10.
    reserve([(varian.pk, 2)], order_ref="MK-TEST", expires_at=None)

    resp = kasir.get(URL)
    assert resp.status_code == 200
    data = resp.json()
    assert data["count"] == 1
    produk_data = data["results"][0]
    assert produk_data["nama"] == "Kemeja Parang"
    assert produk_data["harga"] == 365_000
    assert len(produk_data["varian"]) == 1
    v = produk_data["varian"][0]
    assert v["sku"] == "KP-ID-M"
    assert v["barcode"] == varian.barcode
    assert v["stok"] == 8
    assert v["warna_label"] == "Indigo"
    assert "harga_beli" not in v
    assert "harga_beli" not in produk_data


def test_pencarian_nama_sku_barcode_dan_filter_kategori(kasir, produk, varian):
    kategori_lain = Kategori.objects.create(
        nama="Aksesori", slug="aksesori", label_pendek="Aksesori"
    )
    blus = Produk.objects.create(
        nama="Blus Kawung",
        slug="blus-kawung",
        kategori=kategori_lain,
        bentuk="blus",
        warna_utama="soga",
        harga=425_000,
    )
    v_blus = Varian.objects.create(produk=blus, warna="soga", ukuran="S", sku="BK-SG-S")
    add_stock(v_blus.pk, 4)

    assert kasir.get(URL, {"q": "kawung"}).json()["count"] == 1
    assert kasir.get(URL, {"q": "KP-ID"}).json()["count"] == 1
    assert kasir.get(URL, {"q": varian.barcode}).json()["results"][0]["id"] == produk.id
    assert (
        kasir.get(URL, {"kategori": "aksesori"}).json()["results"][0]["nama"]
        == "Blus Kawung"
    )
    assert kasir.get(URL, {"kategori": "tidak-ada"}).json()["count"] == 0


def test_izin_katalog_kasir_sesuai_role(db):
    assert APIClient().get(URL).status_code == 401
    user = User.objects.create_user(
        email="user-katalog@mankota.test", password=PASSWORD, role=User.Role.USER
    )
    assert _klien(user).get(URL).status_code == 403

    admin = User.objects.create_user(
        email="admin-katalog@mankota.test",
        password=PASSWORD,
        role=User.Role.ADMIN,
        otp_enabled=True,
    )
    klien = _klien(admin)
    assert klien.get(URL).status_code == 403  # admin wajib 2FA
    sesi = klien.session
    sesi[ADMIN_2FA_SESSION_KEY] = admin.pk
    sesi[ADMIN_2FA_AT_SESSION_KEY] = int(time.time())
    sesi.save()
    assert klien.get(URL).status_code == 200


def test_produk_tanpa_varian_aktif_tidak_tampil(kasir, produk):
    v = Varian.objects.create(
        produk=produk, warna="indigo", ukuran="M", sku="KP-ID-M", aktif=False
    )
    add_stock(v.pk, 3)
    assert kasir.get(URL).json()["count"] == 0
