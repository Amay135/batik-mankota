"""Kompatibilitas checkout online: reservasi, konsumsi saat bayar, lepas saat batal/kedaluwarsa."""

from datetime import timedelta

import pytest
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.accounts.models import User
from apps.catalog.models import Kategori, Motif, Produk, Varian
from apps.inventory.models import Stock, StockMovement, StockReservation
from apps.inventory.services import add_stock, consume_direct
from apps.orders import midtrans, services
from apps.orders.models import ItemKeranjang, ItemPesanan, Pesanan
from apps.orders.services import buat_pesanan, keranjang_user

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


@pytest.fixture(autouse=True)
def _postgresql():
    from django.db import connection

    if connection.vendor != "postgresql":
        pytest.skip("Tes stok wajib PostgreSQL")


@pytest.fixture
def varian(db):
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
    return Varian.objects.create(
        produk=produk,
        warna="indigo",
        ukuran="L",
        sku="KM-RES-ID-L",
        harga_beli=200_000,
    )


@pytest.fixture
def pembeli(db):
    return User.objects.create_user(
        email="pembeli-res@mankota.test",
        password="rahasia-kuat-1",
        nama_lengkap="Pembeli",
    )


def _checkout(user, varian, jumlah=2):
    ItemKeranjang.objects.create(
        keranjang=keranjang_user(user), varian=varian, jumlah=jumlah
    )
    return buat_pesanan(user, ALAMAT, idempotency_key="reservasi-uji")[0]


def _status(pesanan, ts="settlement"):
    return {
        "order_id": pesanan.nomor,
        "status_code": "200",
        "gross_amount": f"{pesanan.total}.00",
        "transaction_status": ts,
        "transaction_id": "trx-res-1",
        "payment_type": "qris",
        "fraud_status": "accept",
    }


def test_checkout_mereservasi_stok(varian, pembeli):
    add_stock(varian.pk, 5)
    pesanan = _checkout(pembeli, varian, 2)

    stok = Stock.objects.get(variant=varian)
    assert stok.qty_on_hand == 5 and stok.qty_reserved == 2
    reservasi = StockReservation.objects.get(order_ref=pesanan.nomor)
    assert reservasi.status == StockReservation.Status.ACTIVE
    assert reservasi.qty == 2
    assert not StockMovement.objects.filter(type=StockMovement.Type.ONLINE_OUT).exists()
    item = ItemPesanan.objects.get(pesanan=pesanan)
    assert item.unit_cost == 200_000


def test_stok_tidak_cukup_tidak_membuat_pesanan_atau_reservasi(varian, pembeli):
    add_stock(varian.pk, 1)
    with pytest.raises(ValidationError):
        _checkout(pembeli, varian, 2)
    assert Pesanan.objects.count() == 0
    stok = Stock.objects.get(variant=varian)
    assert stok.qty_on_hand == 1 and stok.qty_reserved == 0


def test_pembayaran_mengonsumsi_reservasi_sekali(varian, pembeli):
    add_stock(varian.pk, 5)
    pesanan = _checkout(pembeli, varian, 2)

    hasil = services.terapkan_status_gateway(pesanan.nomor, _status(pesanan))
    assert hasil.status == Pesanan.Status.DIBAYAR
    # Pengiriman webhook berulang tidak mengonsumsi stok lagi.
    for _ in range(3):
        services.terapkan_status_gateway(pesanan.nomor, _status(pesanan))

    stok = Stock.objects.get(variant=varian)
    assert stok.qty_on_hand == 3 and stok.qty_reserved == 0
    assert (
        StockReservation.objects.get(order_ref=pesanan.nomor).status
        == StockReservation.Status.CONSUMED
    )
    gerak = StockMovement.objects.filter(
        variant=varian, type=StockMovement.Type.ONLINE_OUT
    )
    assert gerak.count() == 1 and gerak.get().qty_delta == -2


def test_pembatalan_melepas_reservasi(varian, pembeli, monkeypatch):
    add_stock(varian.pk, 5)
    pesanan = _checkout(pembeli, varian, 2)
    monkeypatch.setattr(midtrans, "status_transaksi", lambda _nomor: None)

    hasil = services.batalkan_pesanan(pesanan)

    assert hasil.status == Pesanan.Status.BATAL
    stok = Stock.objects.get(variant=varian)
    assert stok.qty_on_hand == 5 and stok.qty_reserved == 0
    assert (
        StockReservation.objects.get(order_ref=pesanan.nomor).status
        == StockReservation.Status.RELEASED
    )
    assert not StockMovement.objects.filter(
        ref_id=pesanan.nomor, type=StockMovement.Type.RETURN_IN
    ).exists()


def test_kedaluwarsa_melepas_reservasi(varian, pembeli, monkeypatch):
    add_stock(varian.pk, 5)
    pesanan = _checkout(pembeli, varian, 2)
    Pesanan.objects.filter(pk=pesanan.pk).update(
        batas_bayar=timezone.now() - timedelta(minutes=1)
    )
    monkeypatch.setattr(midtrans, "status_transaksi", lambda _nomor: None)

    assert services.kedaluwarsakan_pesanan()["dibatalkan"] == 1

    stok = Stock.objects.get(variant=varian)
    assert stok.qty_on_hand == 5 and stok.qty_reserved == 0
    assert StockReservation.objects.get(order_ref=pesanan.nomor).status in (
        StockReservation.Status.EXPIRED,
        StockReservation.Status.RELEASED,
    )


def test_kedaluwarsa_gagal_di_tengah_proses_tidak_mengubah_status_dan_reservasi(
    varian, pembeli, monkeypatch
):
    add_stock(varian.pk, 5)
    pesanan = _checkout(pembeli, varian, 2)
    Pesanan.objects.filter(pk=pesanan.pk).update(
        batas_bayar=timezone.now() - timedelta(minutes=1)
    )

    def gagal(_):
        raise RuntimeError("gangguan simulasi")

    monkeypatch.setattr(services, "_lepas_stok", gagal)
    with pytest.raises(RuntimeError):
        services.kedaluwarsakan_pesanan()

    assert Pesanan.objects.get(pk=pesanan.pk).status == Pesanan.Status.MENUNGGU
    stok = Stock.objects.get(variant=varian)
    assert stok.qty_on_hand == 5 and stok.qty_reserved == 2
    assert (
        StockReservation.objects.get(order_ref=pesanan.nomor).status
        == StockReservation.Status.ACTIVE
    )


def test_pesanan_lama_tanpa_reservasi_tetap_mengembalikan_stok(varian, pembeli):
    """Pesanan yang dibuat sebelum mekanisme reservasi sudah memotong stok saat checkout."""
    add_stock(varian.pk, 5)
    pesanan = Pesanan.objects.create(
        nomor="MK-LAMA-1",
        user=pembeli,
        status=Pesanan.Status.MENUNGGU,
        subtotal=365_000,
        ongkir=0,
        total=365_000,
        batas_bayar=timezone.now() + timedelta(hours=1),
    )
    ItemPesanan.objects.create(
        pesanan=pesanan,
        varian=varian,
        nama=varian.produk.nama,
        slug=varian.produk.slug,
        motif="parang",
        bentuk="kemeja",
        warna=varian.warna,
        ukuran=varian.ukuran,
        sku=varian.sku,
        harga=365_000,
        jumlah=1,
    )
    consume_direct(
        [(varian.pk, 1)],
        ref_type="order",
        ref_id=pesanan.nomor,
        movement_type=StockMovement.Type.ONLINE_OUT,
    )
    assert Stock.objects.get(variant=varian).qty_on_hand == 4

    pesanan.status = Pesanan.Status.BATAL
    pesanan.save(update_fields=["status"])
    services._lepas_stok(pesanan)

    assert Stock.objects.get(variant=varian).qty_on_hand == 5
    assert (
        StockMovement.objects.filter(
            ref_id=pesanan.nomor, type=StockMovement.Type.RETURN_IN
        ).count()
        == 1
    )
