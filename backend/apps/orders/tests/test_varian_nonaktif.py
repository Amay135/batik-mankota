"""Produk dan varian nonaktif tidak boleh masuk keranjang atau checkout."""

import pytest
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.catalog.models import Kategori, Motif, Produk, Varian
from apps.inventory.models import Stock, StockMovement, StockReservation
from apps.inventory.services import add_stock, adjust
from apps.orders.models import ItemKeranjang, Pesanan

ALAMAT = {
    "nama_lengkap": "Rina Wulandari",
    "whatsapp": "0812 8690 1234",
    "email": "rina@email.com",
    "alamat": "Jl. Slamet Riyadi No. 18",
    "provinsi": "Jawa Tengah",
    "kota": "Kota Surakarta",
    "kecamatan": "Laweyan",
    "kode_pos": "57148",
    "kurir_kode": "jne",
    "layanan_kode": "reg",
}
KUNCI = {"Idempotency-Key": "uji-varian"}


@pytest.fixture
def data(db):
    kategori = Kategori.objects.create(
        nama="Batik Pria", slug="batik-pria", label_pendek="Pria"
    )
    motif = Motif.objects.create(nama="Parang", slug="parang")
    produk = Produk.objects.create(
        nama="Kemeja Parang Indigo",
        slug="kemeja-parang-indigo",
        kategori=kategori,
        teknik="cap",
        motif=motif,
        bentuk="kemeja",
        warna_utama="indigo",
        harga=365_000,
    )
    varian = Varian.objects.create(
        produk=produk, warna="indigo", ukuran="L", sku="KM-TST-ID-L"
    )
    add_stock(varian.pk, 10)
    user = User.objects.create_user(
        email="pembeli@mankota.test",
        password="rahasia-kuat-1",
        nama_lengkap="Pembeli",
    )
    client = APIClient()
    assert client.login(username=user.email, password="rahasia-kuat-1")
    return client, produk, varian


def _tambah(client, varian, jumlah=2):
    return client.post(
        "/api/v1/keranjang/item/",
        {"varian_id": varian.id, "jumlah": jumlah},
        format="json",
    )


def test_produk_dan_varian_aktif_boleh_dibeli(data):
    client, _, varian = data
    assert _tambah(client, varian).status_code == 200

    r = client.post("/api/v1/pesanan/", ALAMAT, format="json", headers=KUNCI)

    assert r.status_code == 201, r.content
    stok = Stock.objects.get(variant=varian)
    assert stok.qty_on_hand == 10 and stok.qty_reserved == 2
    assert (
        StockReservation.objects.filter(
            order_ref=r.json()["nomor"], status=StockReservation.Status.ACTIVE
        ).count()
        == 1
    )
    assert Pesanan.objects.filter(item__sku=varian.sku).count() == 1


def test_produk_nonaktif_tidak_boleh_dibeli(data):
    client, produk, varian = data
    produk.aktif = False
    produk.save(update_fields=["aktif"])

    r = _tambah(client, varian)

    assert r.status_code == 400
    assert r.json()["detail"] == "Produk tidak tersedia."


def test_varian_nonaktif_tidak_boleh_dibeli(data):
    client, _, varian = data
    varian.aktif = False
    varian.save(update_fields=["aktif"])

    r = _tambah(client, varian)

    assert r.status_code == 400
    assert r.json()["detail"] == "Varian produk tidak aktif."


def test_varian_dinonaktifkan_setelah_masuk_keranjang_checkout_ditolak(data):
    client, _, varian = data
    assert _tambah(client, varian).status_code == 200
    item = ItemKeranjang.objects.get(varian=varian)
    varian.aktif = False
    varian.save(update_fields=["aktif"])

    r_ubah = client.patch(
        f"/api/v1/keranjang/item/{item.id}/", {"jumlah": 1}, format="json"
    )
    r_checkout = client.post("/api/v1/pesanan/", ALAMAT, format="json", headers=KUNCI)

    assert r_ubah.status_code == 400
    assert r_ubah.json()["detail"] == "Varian produk tidak aktif."
    assert r_checkout.status_code == 400
    assert r_checkout.json()["detail"] == "Varian produk tidak aktif."
    assert Pesanan.objects.count() == 0
    assert Stock.objects.get(variant=varian).qty_on_hand == 10
    assert not StockMovement.objects.filter(type=StockMovement.Type.ONLINE_OUT).exists()
    assert ItemKeranjang.objects.filter(pk=item.pk).exists()


def test_varian_aktif_kembali_boleh_dibeli_sesuai_stok(data):
    client, _, varian = data
    assert _tambah(client, varian).status_code == 200
    varian.aktif = False
    varian.save(update_fields=["aktif"])
    assert client.post("/api/v1/pesanan/", ALAMAT, format="json", headers=KUNCI).status_code == 400

    varian.aktif = True
    varian.save(update_fields=["aktif"])
    r = client.post("/api/v1/pesanan/", ALAMAT, format="json", headers=KUNCI)

    assert r.status_code == 201, r.content
    stok = Stock.objects.get(variant=varian)
    assert stok.qty_on_hand == 10 and stok.qty_reserved == 2


def test_stok_tidak_cukup_setelah_varian_aktif_kembali_tetap_ditolak(data):
    client, _, varian = data
    assert _tambah(client, varian, jumlah=10).status_code == 200
    varian.aktif = False
    varian.save(update_fields=["aktif"])
    varian.aktif = True
    varian.save(update_fields=["aktif"])
    adjust(
        varian.pk,
        -5,
        actor=User.objects.get(email="pembeli@mankota.test"),
        note="Stok berkurang",
    )

    r = client.post("/api/v1/pesanan/", ALAMAT, format="json", headers=KUNCI)

    assert r.status_code == 400
    assert Pesanan.objects.count() == 0
