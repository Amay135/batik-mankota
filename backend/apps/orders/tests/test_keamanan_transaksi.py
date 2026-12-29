"""Keamanan transaksi online: idempotensi checkout, pembayaran, reservasi, pengiriman.

Semua tes konkurensi wajib PostgreSQL (constraint unik + select_for_update).
"""

import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest
from django.core.cache import cache
from django.db import close_old_connections, connection
from django.db.models import Sum
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.catalog.models import Kategori, Motif, Produk, Varian
from apps.inventory.exceptions import InsufficientStock
from apps.inventory.models import Stock, StockMovement, StockReservation
from apps.inventory.services import add_stock
from apps.notifications.models import Notification
from apps.orders import biteship, midtrans, services
from apps.orders.models import ItemKeranjang, ItemPesanan, Pesanan, RiwayatStatusPesanan
from apps.orders.services import buat_pesanan, keranjang_user
from apps.pos import services as pos_services
from apps.pos.models import Employee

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
def _wajib_postgresql():
    if connection.vendor != "postgresql":
        pytest.skip("Tes transaksi online wajib PostgreSQL")


@pytest.fixture(autouse=True)
def _cache():
    cache.clear()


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
        produk=produk, warna="indigo", ukuran="L", sku="KM-SEC-ID-L", harga_beli=200_000
    )


@pytest.fixture
def pembeli(db):
    return User.objects.create_user(
        email="pembeli-aman@mankota.test",
        password="rahasia-kuat-1",
        nama_lengkap="Pembeli",
    )


@pytest.fixture
def pembeli_factory(db):
    def _buat(i):
        return User.objects.create_user(
            email=f"pembeli-aman{i}@mankota.test",
            password="rahasia-kuat-1",
            nama_lengkap=f"Pembeli {i}",
        )

    return _buat


def _keranjang(user, varian, jumlah=2):
    ItemKeranjang.objects.create(
        keranjang=keranjang_user(user), varian=varian, jumlah=jumlah
    )


def _checkout(user, varian, jumlah=2, *, key=None):
    _keranjang(user, varian, jumlah)
    return buat_pesanan(user, ALAMAT, idempotency_key=key or f"kunci-{user.pk}")


def _status(pesanan, ts="settlement", **extra):
    return {
        "order_id": pesanan.nomor,
        "status_code": "200",
        "gross_amount": f"{pesanan.total}.00",
        "transaction_status": ts,
        "transaction_id": "trx-aman-1",
        "payment_type": "qris",
        "fraud_status": "accept",
        **extra,
    }


def _stok(varian):
    return Stock.objects.get(variant=varian)


def _assert_stok_konsisten(varian):
    """Rekonsiliasi: tidak negatif, reserved <= on_hand, ledger = qty_on_hand."""
    stok = _stok(varian)
    assert stok.qty_on_hand >= 0
    assert stok.qty_reserved >= 0
    assert stok.qty_reserved <= stok.qty_on_hand
    total = (
        StockMovement.objects.filter(variant=varian).aggregate(s=Sum("qty_delta"))["s"]
        or 0
    )
    assert total == stok.qty_on_hand
    return stok


def _paralel(jumlah, fn):
    barrier = threading.Barrier(jumlah)

    def jalankan(i):
        close_old_connections()
        try:
            barrier.wait(timeout=30)
            return fn(i)
        finally:
            connection.close()

    with ThreadPoolExecutor(max_workers=jumlah) as ex:
        return list(ex.map(jalankan, range(jumlah)))


# ---------- checkout: idempotensi ----------


def test_checkout_key_sama_payload_sama_mengembalikan_pesanan_sama(
    varian, pembeli, biteship_palsu
):
    add_stock(varian.pk, 5)
    _keranjang(pembeli, varian, 2)
    client = APIClient()
    client.force_login(pembeli)
    headers = {"Idempotency-Key": "checkout-sama"}

    r1 = client.post("/api/v1/pesanan/", ALAMAT, format="json", headers=headers)
    r2 = client.post("/api/v1/pesanan/", ALAMAT, format="json", headers=headers)
    assert r1.status_code == 201, r1.content
    assert r2.status_code == 200, r2.content
    assert r1.json()["nomor"] == r2.json()["nomor"]

    assert Pesanan.objects.count() == 1
    assert StockReservation.objects.filter(status="ACTIVE").count() == 1
    stok = _assert_stok_konsisten(varian)
    assert stok.qty_on_hand == 5 and stok.qty_reserved == 2
    assert len([c for c in biteship_palsu.calls if c[1] == "/orders"]) == 0


def test_checkout_key_sama_payload_berbeda_ditolak_409(varian, pembeli, biteship_palsu):
    add_stock(varian.pk, 5)
    _keranjang(pembeli, varian, 2)
    client = APIClient()
    client.force_login(pembeli)
    headers = {"Idempotency-Key": "checkout-konflik"}

    assert (
        client.post(
            "/api/v1/pesanan/", ALAMAT, format="json", headers=headers
        ).status_code
        == 201
    )
    r = client.post(
        "/api/v1/pesanan/",
        {**ALAMAT, "alamat": "Jl. Lain No. 1"},
        format="json",
        headers=headers,
    )
    assert r.status_code == 409
    assert r.json()["code"] == "IDEMPOTENCY_KEY_KONFLIK"
    assert r.json()["message"]
    assert r.json()["details"] == {}
    assert Pesanan.objects.count() == 1
    assert StockReservation.objects.filter(status="ACTIVE").count() == 1
    stok = _assert_stok_konsisten(varian)
    assert stok.qty_on_hand == 5 and stok.qty_reserved == 2


def test_checkout_key_wajib(varian, pembeli):
    add_stock(varian.pk, 5)
    _keranjang(pembeli, varian, 2)
    client = APIClient()
    client.force_login(pembeli)

    for headers in ({}, {"Idempotency-Key": "x" * 65}):
        r = client.post("/api/v1/pesanan/", ALAMAT, format="json", headers=headers)
        assert r.status_code == 400
        assert r.json()["code"] == "IDEMPOTENCY_KEY_TIDAK_VALID"
    assert Pesanan.objects.count() == 0
    assert _stok(varian).qty_reserved == 0


def test_checkout_key_milik_pembeli_lain_ditolak_409(varian, pembeli, pembeli_factory):
    add_stock(varian.pk, 5)
    _keranjang(pembeli, varian, 2)
    buat_pesanan(pembeli, ALAMAT, idempotency_key="kunci-pemilik")

    lain = pembeli_factory(1)
    _keranjang(lain, varian, 1)
    with pytest.raises(services.PesananError) as exc:
        buat_pesanan(lain, ALAMAT, idempotency_key="kunci-pemilik")
    assert exc.value.status_code == 409
    assert exc.value.code == "IDEMPOTENCY_KEY_KONFLIK"
    assert Pesanan.objects.count() == 1
    stok = _assert_stok_konsisten(varian)
    assert stok.qty_on_hand == 5 and stok.qty_reserved == 2


def test_checkout_key_sama_dengan_pos_ditolak_409(varian, pembeli):
    add_stock(varian.pk, 5)
    kasir = User.objects.create_user(
        email="kasir-kunci@mankota.test",
        password="rahasia-kuat-1",
        nama_lengkap="Kasir",
        role=User.Role.KASIR,
    )
    karyawan = Employee.objects.create(name="Kasir", user=kasir)
    pos_services.open_shift(karyawan, 0, kasir)
    pos_services.buat_transaksi_pos(
        kasir,
        items=[(varian.pk, 1)],
        metode_bayar="qris",
        idempotency_key="kunci-campur",
    )
    _keranjang(pembeli, varian, 1)
    with pytest.raises(services.PesananError) as exc:
        buat_pesanan(pembeli, ALAMAT, idempotency_key="kunci-campur")
    assert exc.value.status_code == 409
    assert Pesanan.objects.filter(channel=Pesanan.Channel.POS).exists()
    assert Pesanan.objects.count() == 1
    assert not Pesanan.objects.filter(channel=Pesanan.Channel.ONLINE).exists()
    assert not StockReservation.objects.exists()


@pytest.mark.django_db(transaction=True)
def test_checkout_bersamaan_key_sama_satu_pesanan_satu_reservasi(
    varian, pembeli, biteship_palsu
):
    add_stock(varian.pk, 5)
    _keranjang(pembeli, varian, 2)

    def jalan(_):
        try:
            pesanan, dibuat = buat_pesanan(
                pembeli, ALAMAT, idempotency_key="kunci-bersamaan"
            )
            return (pesanan.nomor, dibuat)
        except services.PesananError as exc:
            return ("konflik", exc.code)

    hasil = _paralel(4, jalan)

    nomor = {h[0] for h in hasil}
    assert len(nomor) == 1 and "konflik" not in nomor
    assert sum(1 for h in hasil if h[1] is True) == 1
    assert Pesanan.objects.count() == 1
    assert StockReservation.objects.filter(status="ACTIVE").count() == 1
    stok = _assert_stok_konsisten(varian)
    assert stok.qty_on_hand == 5 and stok.qty_reserved == 2


@pytest.mark.django_db(transaction=True)
def test_checkout_bersamaan_key_sama_payload_berbeda_satu_menang(
    varian, pembeli, biteship_palsu
):
    add_stock(varian.pk, 5)
    _keranjang(pembeli, varian, 2)
    data = [ALAMAT, {**ALAMAT, "nama_lengkap": "Nama Lain"}]

    def jalan(i):
        try:
            _, dibuat = buat_pesanan(
                pembeli, data[i], idempotency_key="kunci-beda-payload"
            )
            return ("dibuat", dibuat) if dibuat else ("ulang", False)
        except services.PesananError as exc:
            return ("konflik", exc.code)

    hasil = _paralel(2, jalan)

    assert sum(1 for h in hasil if h[0] == "dibuat") == 1
    assert sum(1 for h in hasil if h[0] == "konflik") == 1
    assert Pesanan.objects.count() == 1
    assert StockReservation.objects.filter(status="ACTIVE").count() == 1
    stok = _assert_stok_konsisten(varian)
    assert stok.qty_on_hand == 5 and stok.qty_reserved == 2


def test_checkout_gagal_setelah_reservasi_rollback_lalu_retry_key_sama_berhasil(
    varian, pembeli, biteship_palsu, monkeypatch
):
    add_stock(varian.pk, 5)
    _keranjang(pembeli, varian, 2)
    asli = ItemPesanan.objects.create
    panggilan = {"n": 0}

    def gagal_sekali(*args, **kwargs):
        if panggilan["n"] == 0:
            panggilan["n"] += 1
            raise RuntimeError("gagal menyimpan item")
        return asli(*args, **kwargs)

    monkeypatch.setattr(ItemPesanan.objects, "create", gagal_sekali)
    with pytest.raises(RuntimeError):
        buat_pesanan(pembeli, ALAMAT, idempotency_key="kunci-retry")

    assert Pesanan.objects.count() == 0
    assert StockReservation.objects.count() == 0
    stok = _assert_stok_konsisten(varian)
    assert stok.qty_on_hand == 5 and stok.qty_reserved == 0
    assert ItemKeranjang.objects.filter(keranjang__user=pembeli).count() == 1

    pesanan, dibuat = buat_pesanan(pembeli, ALAMAT, idempotency_key="kunci-retry")
    assert dibuat is True
    assert Pesanan.objects.count() == 1
    assert StockReservation.objects.filter(order_ref=pesanan.nomor).count() == 1
    stok = _assert_stok_konsisten(varian)
    assert stok.qty_on_hand == 5 and stok.qty_reserved == 2


def test_checkout_retry_setelah_timeout_tidak_mereservasi_dua_kali(
    varian, pembeli, biteship_palsu
):
    add_stock(varian.pk, 5)
    _keranjang(pembeli, varian, 2)
    pesanan, dibuat = buat_pesanan(pembeli, ALAMAT, idempotency_key="kunci-timeout")
    assert dibuat is True
    panggilan_awal = len(biteship_palsu.calls)

    # Klien timeout lalu mengulang request yang sama (keranjang sudah dikosongkan server).
    ulang, dibuat2 = buat_pesanan(pembeli, ALAMAT, idempotency_key="kunci-timeout")
    assert dibuat2 is False and ulang.nomor == pesanan.nomor
    assert len(biteship_palsu.calls) == panggilan_awal
    assert Pesanan.objects.count() == 1
    assert StockReservation.objects.filter(order_ref=pesanan.nomor).count() == 1
    stok = _assert_stok_konsisten(varian)
    assert stok.qty_on_hand == 5 and stok.qty_reserved == 2


# ---------- pembayaran Midtrans ----------


@pytest.mark.django_db(transaction=True)
def test_pembayaran_settlement_berulang_bersamaan_mengonsumsi_sekali(
    varian, pembeli, biteship_palsu
):
    add_stock(varian.pk, 5)
    pesanan, _ = _checkout(pembeli, varian, 2)
    data = _status(pesanan)

    _paralel(
        4,
        lambda _: services.terapkan_status_gateway(pesanan.nomor, data),
    )

    assert Pesanan.objects.get(pk=pesanan.pk).status == Pesanan.Status.DIBAYAR
    stok = _assert_stok_konsisten(varian)
    assert stok.qty_on_hand == 3 and stok.qty_reserved == 0
    assert (
        StockReservation.objects.get(order_ref=pesanan.nomor).status
        == StockReservation.Status.CONSUMED
    )
    gerak = StockMovement.objects.filter(
        variant=varian, type=StockMovement.Type.ONLINE_OUT
    )
    assert gerak.count() == 1 and gerak.get().qty_delta == -2


@pytest.mark.django_db(transaction=True)
def test_settlement_dan_expire_bersamaan_konsisten(
    varian, pembeli, pembeli_factory, biteship_palsu
):
    add_stock(varian.pk, 20)
    for i in range(4):
        user = pembeli if i == 0 else pembeli_factory(i)
        pesanan, _ = _checkout(user, varian, 2, key=f"bayar-bersamaan-{i}")
        data = [_status(pesanan), _status(pesanan, "expire")]

        _paralel(2, lambda j: services.terapkan_status_gateway(pesanan.nomor, data[j]))

        akhir = Pesanan.objects.get(pk=pesanan.pk)
        reservasi = StockReservation.objects.get(order_ref=pesanan.nomor)
        gerak = StockMovement.objects.filter(ref_id=pesanan.nomor)
        assert not gerak.filter(type=StockMovement.Type.RETURN_IN).exists()
        if akhir.status == Pesanan.Status.DIBAYAR:
            assert reservasi.status == StockReservation.Status.CONSUMED
            assert gerak.filter(type=StockMovement.Type.ONLINE_OUT).count() == 1
        else:
            assert akhir.status == Pesanan.Status.BATAL
            assert reservasi.status in (
                StockReservation.Status.RELEASED,
                StockReservation.Status.EXPIRED,
            )
            assert gerak.filter(type=StockMovement.Type.ONLINE_OUT).count() == 0
        _assert_stok_konsisten(varian)
    assert _assert_stok_konsisten(varian).qty_reserved == 0


@pytest.mark.django_db(transaction=True)
def test_pembayaran_dan_job_kedaluwarsa_bersamaan_konsisten(
    varian, pembeli, biteship_palsu, monkeypatch
):
    add_stock(varian.pk, 5)
    pesanan, _ = _checkout(pembeli, varian, 2)
    Pesanan.objects.filter(pk=pesanan.pk).update(
        batas_bayar=timezone.now() - timedelta(minutes=1),
        snap_token="snap-1",
    )
    monkeypatch.setattr(midtrans, "status_transaksi", lambda _nomor: None)
    data = _status(pesanan)

    _paralel(
        2,
        lambda i: (
            services.terapkan_status_gateway(pesanan.nomor, data)
            if i == 0
            else services.kedaluwarsakan_pesanan()
        ),
    )

    akhir = Pesanan.objects.get(pk=pesanan.pk)
    reservasi = StockReservation.objects.get(order_ref=pesanan.nomor)
    gerak = StockMovement.objects.filter(ref_id=pesanan.nomor)
    if akhir.status == Pesanan.Status.DIBAYAR:
        assert reservasi.status == StockReservation.Status.CONSUMED
        assert gerak.filter(type=StockMovement.Type.ONLINE_OUT).count() == 1
        assert _assert_stok_konsisten(varian).qty_on_hand == 3
    else:
        assert akhir.status == Pesanan.Status.BATAL
        assert reservasi.status in (
            StockReservation.Status.RELEASED,
            StockReservation.Status.EXPIRED,
        )
        assert gerak.filter(type=StockMovement.Type.ONLINE_OUT).count() == 0
        assert _assert_stok_konsisten(varian).qty_on_hand == 5
    assert _assert_stok_konsisten(varian).qty_reserved == 0


def test_pembayaran_datang_setelah_pembatalan_tidak_mengubah_status_atau_stok(
    varian, pembeli, biteship_palsu, monkeypatch
):
    add_stock(varian.pk, 5)
    pesanan, _ = _checkout(pembeli, varian, 2)
    monkeypatch.setattr(midtrans, "status_transaksi", lambda _nomor: None)
    services.batalkan_pesanan(pesanan)

    hasil = services.terapkan_status_gateway(pesanan.nomor, _status(pesanan))

    assert hasil.status == Pesanan.Status.BATAL
    assert hasil.dibayar_pada is None
    assert hasil.status_gateway == ""
    assert hasil.perlu_refund is True
    stok = _assert_stok_konsisten(varian)
    assert stok.qty_on_hand == 5 and stok.qty_reserved == 0
    assert (
        StockReservation.objects.get(order_ref=pesanan.nomor).status
        == StockReservation.Status.RELEASED
    )
    assert not StockMovement.objects.filter(
        ref_id=pesanan.nomor, type=StockMovement.Type.ONLINE_OUT
    ).exists()


def test_consume_reserved_gagal_status_tetap_menunggu_lalu_retry_berhasil(
    varian, pembeli, biteship_palsu, monkeypatch
):
    add_stock(varian.pk, 5)
    pesanan, _ = _checkout(pembeli, varian, 2)
    asli = services.consume_reserved
    panggilan = {"n": 0}

    def gagal_sekali(*args, **kwargs):
        if panggilan["n"] == 0:
            panggilan["n"] += 1
            raise InsufficientStock(varian.pk)
        return asli(*args, **kwargs)

    monkeypatch.setattr(services, "consume_reserved", gagal_sekali)
    with pytest.raises(InsufficientStock):
        services.terapkan_status_gateway(pesanan.nomor, _status(pesanan))

    tengah = Pesanan.objects.get(pk=pesanan.pk)
    assert tengah.status == Pesanan.Status.MENUNGGU
    assert tengah.dibayar_pada is None and tengah.status_gateway == ""
    assert (
        StockReservation.objects.get(order_ref=pesanan.nomor).status
        == StockReservation.Status.ACTIVE
    )
    stok = _assert_stok_konsisten(varian)
    assert stok.qty_on_hand == 5 and stok.qty_reserved == 2
    assert not StockMovement.objects.filter(
        ref_id=pesanan.nomor, type=StockMovement.Type.ONLINE_OUT
    ).exists()

    # Retry webhook setelah kegagalan sementara: pembayaran diterapkan sekali.
    hasil = services.terapkan_status_gateway(pesanan.nomor, _status(pesanan))
    assert hasil.status == Pesanan.Status.DIBAYAR
    stok = _assert_stok_konsisten(varian)
    assert stok.qty_on_hand == 3 and stok.qty_reserved == 0
    assert (
        StockMovement.objects.filter(
            ref_id=pesanan.nomor, type=StockMovement.Type.ONLINE_OUT
        ).count()
        == 1
    )


def test_retry_webhook_setelah_cek_status_midtrans_gagal(
    varian, pembeli, biteship_palsu, monkeypatch
):
    add_stock(varian.pk, 5)
    pesanan, _ = _checkout(pembeli, varian, 2)
    resmi = _status(pesanan)
    panggilan = {"n": 0}

    def status_transaksi(_nomor):
        panggilan["n"] += 1
        if panggilan["n"] == 1:
            raise midtrans.GatewayError()
        return resmi

    monkeypatch.setattr(midtrans, "status_transaksi", status_transaksi)
    with pytest.raises(midtrans.GatewayError):
        services.proses_webhook({"order_id": pesanan.nomor})
    assert Pesanan.objects.get(pk=pesanan.pk).status == Pesanan.Status.MENUNGGU

    hasil = services.proses_webhook({"order_id": pesanan.nomor})
    assert hasil.status == Pesanan.Status.DIBAYAR
    stok = _assert_stok_konsisten(varian)
    assert stok.qty_on_hand == 3 and stok.qty_reserved == 0
    assert (
        StockMovement.objects.filter(
            ref_id=pesanan.nomor, type=StockMovement.Type.ONLINE_OUT
        ).count()
        == 1
    )


def test_status_lunas_tidak_turun_oleh_status_gateway_terlambat(
    varian, pembeli, biteship_palsu
):
    add_stock(varian.pk, 5)
    pesanan, _ = _checkout(pembeli, varian, 2)
    dibayar = services.terapkan_status_gateway(pesanan.nomor, _status(pesanan))
    waktu_bayar = dibayar.dibayar_pada

    for ts in ("pending", "deny", "expire", "cancel", "failure"):
        hasil = services.terapkan_status_gateway(pesanan.nomor, _status(pesanan, ts))
        assert hasil.status == Pesanan.Status.DIBAYAR
        assert hasil.status_gateway == "settlement"
        assert hasil.dibayar_pada == waktu_bayar

    stok = _assert_stok_konsisten(varian)
    assert stok.qty_on_hand == 3 and stok.qty_reserved == 0
    assert (
        StockMovement.objects.filter(
            ref_id=pesanan.nomor, type=StockMovement.Type.ONLINE_OUT
        ).count()
        == 1
    )


@pytest.mark.django_db(transaction=True)
def test_snap_bersamaan_hanya_satu_transaksi_ke_midtrans(varian, pembeli, monkeypatch):
    pesanan = Pesanan.objects.create(
        nomor="MK-SNAP-1",
        user=pembeli,
        status=Pesanan.Status.MENUNGGU,
        subtotal=365_000,
        total=365_000,
        batas_bayar=timezone.now() + timedelta(hours=1),
    )
    kunci = threading.Lock()
    panggilan = {"n": 0}
    tokens = iter(["snap-1", "snap-2", "snap-3", "snap-4"])

    def buat_snap_token(_pesanan):
        with kunci:
            panggilan["n"] += 1
        time.sleep(0.15)
        return next(tokens)

    monkeypatch.setattr(midtrans, "buat_snap_token", buat_snap_token)
    hasil = _paralel(
        4,
        lambda _: services.snap_token(Pesanan.objects.get(pk=pesanan.pk)),
    )

    assert panggilan["n"] == 1
    assert set(hasil) == {"snap-1"}
    assert Pesanan.objects.get(pk=pesanan.pk).snap_token == "snap-1"


# ---------- kebijakan stok POS vs reservasi online ----------


def test_pos_tidak_bisa_menjual_stok_yang_direservasi_online(varian, pembeli):
    add_stock(varian.pk, 1)
    pesanan_online, _ = _checkout(pembeli, varian, 1)

    kasir = User.objects.create_user(
        email="kasir-aman@mankota.test",
        password="rahasia-kuat-1",
        nama_lengkap="Kasir",
        role=User.Role.KASIR,
    )
    karyawan = Employee.objects.create(name="Kasir", user=kasir)
    pos_services.open_shift(karyawan, 0, kasir)

    with pytest.raises(pos_services.PosError) as exc:
        pos_services.buat_transaksi_pos(
            kasir,
            items=[(varian.pk, 1)],
            metode_bayar="qris",
            idempotency_key="pos-stok-terkunci",
        )
    assert exc.value.code == "INSUFFICIENT_STOCK"
    assert not Pesanan.objects.filter(channel=Pesanan.Channel.POS).exists()
    assert (
        StockReservation.objects.get(order_ref=pesanan_online.nomor).status
        == StockReservation.Status.ACTIVE
    )
    stok = _assert_stok_konsisten(varian)
    assert stok.qty_on_hand == 1 and stok.qty_reserved == 1

    # Stok baru yang tidak direservasi tetap bisa dijual kasir.
    add_stock(varian.pk, 1)
    pos, dibuat = pos_services.buat_transaksi_pos(
        kasir,
        items=[(varian.pk, 1)],
        metode_bayar="qris",
        idempotency_key="pos-stok-bebas",
    )
    assert dibuat is True and pos.channel == Pesanan.Channel.POS
    stok = _assert_stok_konsisten(varian)
    assert stok.qty_on_hand == 1 and stok.qty_reserved == 1


# ---------- pengiriman Biteship ----------


def _pesanan_siap_kirim(pembeli, varian, nomor="MK-KIRIM-1"):
    pesanan = Pesanan.objects.create(
        nomor=nomor,
        user=pembeli,
        status=Pesanan.Status.DIBAYAR,
        nama_lengkap="Rina Wulandari",
        whatsapp="0812 8690 1234",
        email="rina@email.com",
        alamat="Jl. Slamet Riyadi No. 18",
        provinsi="Jawa Tengah",
        kota="Kota Surakarta",
        kecamatan="Laweyan",
        kode_pos="57148",
        kurir="JNE Reguler",
        kurir_kode="jne",
        layanan_kode="reg",
        subtotal=365_000,
        ongkir=10_000,
        total=375_000,
        metode_bayar=Pesanan.Metode.QRIS,
        dibayar_pada=timezone.now(),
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
        unit_cost=200_000,
        jumlah=1,
    )
    return pesanan


@pytest.mark.django_db(transaction=True)
def test_pengiriman_bersamaan_hanya_satu_shipment(
    varian, pembeli, biteship_palsu, monkeypatch
):
    pesanan = _pesanan_siap_kirim(pembeli, varian)
    asli = biteship.buat_order

    def buat_order_lambat(*args, **kwargs):
        time.sleep(0.2)
        return asli(*args, **kwargs)

    monkeypatch.setattr(biteship, "buat_order", buat_order_lambat)

    def kirim(_):
        try:
            hasil = services.buat_pengiriman(pesanan.nomor)
            return hasil.pk
        except ValidationError:
            return None

    hasil = _paralel(4, kirim)

    assert sum(1 for h in hasil if h is not None) == 1
    assert len([c for c in biteship_palsu.calls if c[1] == "/orders"]) == 1
    akhir = Pesanan.objects.get(pk=pesanan.pk)
    assert akhir.status == Pesanan.Status.DIKIRIM
    assert akhir.biteship_order_id == "bsid-1" and akhir.resi == "RESI123"
    assert RiwayatStatusPesanan.objects.filter(pesanan=akhir).count() == 1


def test_pengiriman_timeout_tidak_membuat_shipment_ganda_saat_retry(
    varian, pembeli, biteship_palsu
):
    pesanan = _pesanan_siap_kirim(pembeli, varian)
    biteship_palsu.gagal = biteship.PengirimanError()
    with pytest.raises(biteship.PengirimanError):
        services.buat_pengiriman(pesanan.nomor)
    assert (
        Pesanan.objects.get(pk=pesanan.pk).biteship_order_id
        == services.PENANDA_PENGIRIMAN
    )
    assert len([c for c in biteship_palsu.calls if c[1] == "/orders"]) == 1

    # Timeout/5xx ambigu: retry tidak boleh memanggil Biteship lagi.
    biteship_palsu.gagal = None
    with pytest.raises(ValidationError):
        services.buat_pengiriman(pesanan.nomor)
    assert len([c for c in biteship_palsu.calls if c[1] == "/orders"]) == 1
    akhir = Pesanan.objects.get(pk=pesanan.pk)
    assert akhir.status == Pesanan.Status.DIBAYAR
    assert akhir.biteship_order_id == services.PENANDA_PENGIRIMAN


def test_pengiriman_respons_tidak_lengkap_penanda_dipertahankan(
    varian, pembeli, biteship_palsu, monkeypatch
):
    pesanan = _pesanan_siap_kirim(pembeli, varian)
    monkeypatch.setattr(biteship, "_request", lambda *a, **k: {"success": True})
    with pytest.raises(biteship.PengirimanError):
        services.buat_pengiriman(pesanan.nomor)
    akhir = Pesanan.objects.get(pk=pesanan.pk)
    assert akhir.status == Pesanan.Status.DIBAYAR
    assert akhir.biteship_order_id == services.PENANDA_PENGIRIMAN
    assert akhir.resi == "" and akhir.biteship_tracking_id == ""


def test_pengiriman_ditolak_biteship_penanda_dilepas_dan_bisa_dicoba_lagi(
    varian, pembeli, biteship_palsu
):
    pesanan = _pesanan_siap_kirim(pembeli, varian)
    biteship_palsu.gagal = biteship.PengirimanDitolak()
    with pytest.raises(biteship.PengirimanDitolak):
        services.buat_pengiriman(pesanan.nomor)
    assert Pesanan.objects.get(pk=pesanan.pk).biteship_order_id == ""

    biteship_palsu.gagal = None
    hasil = services.buat_pengiriman(pesanan.nomor)
    assert hasil.status == Pesanan.Status.DIKIRIM
    assert hasil.biteship_order_id == "bsid-1"
    assert len([c for c in biteship_palsu.calls if c[1] == "/orders"]) == 2


@pytest.mark.django_db(transaction=True)
def test_webhook_pengiriman_berulang_bersamaan_hanya_satu_riwayat(
    varian, pembeli, biteship_palsu
):
    pesanan = _pesanan_siap_kirim(pembeli, varian)
    services.buat_pengiriman(pesanan.nomor)
    payload = {"order_id": "bsid-1", "status": "picked"}

    _paralel(4, lambda _: services.proses_notifikasi_pengiriman(payload))

    akhir = Pesanan.objects.get(pk=pesanan.pk)
    assert akhir.status_kirim == "picked"
    assert (
        RiwayatStatusPesanan.objects.filter(
            pesanan=akhir, status_kirim="picked"
        ).count()
        == 1
    )


def _admin_kirim():
    return User.objects.create_user(
        email="admin-kirim-aman@mankota.test",
        password="rahasia-kuat-1",
        role=User.Role.ADMIN,
        is_active=True,
    )


def _tracking_delivered_barrier(monkeypatch, jumlah, status="delivered"):
    barrier = threading.Barrier(jumlah)

    def ambil(_tracking_id):
        barrier.wait(timeout=30)
        return {"status": status, "waybill_id": "RESI123", "history": []}

    monkeypatch.setattr(biteship, "ambil_tracking", ambil)


@pytest.mark.django_db(transaction=True)
def test_webhook_pengiriman_bersamaan_notifikasi_tidak_ganda(
    varian, pembeli, biteship_palsu
):
    admin = _admin_kirim()
    pesanan = _pesanan_siap_kirim(pembeli, varian)
    services.buat_pengiriman(pesanan.nomor)
    payload = {"order_id": "bsid-1", "status": "allocated"}

    _paralel(4, lambda _: services.proses_notifikasi_pengiriman(payload))

    akhir = Pesanan.objects.get(pk=pesanan.pk)
    assert akhir.status_kirim == "allocated"
    assert (
        RiwayatStatusPesanan.objects.filter(
            pesanan=akhir, status_kirim="allocated"
        ).count()
        == 1
    )
    assert (
        Notification.objects.filter(
            user=admin, key=f"order-ship-{pesanan.nomor}-allocated"
        ).count()
        == 1
    )
    assert (
        Notification.objects.filter(
            key__startswith=f"order-ship-{pesanan.nomor}-"
        ).count()
        == 1
    )


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize("jumlah_worker", [2, 4])
def test_delivered_bersamaan_hanya_satu_penutupan(
    jumlah_worker, varian, pembeli, biteship_palsu, monkeypatch
):
    admin = _admin_kirim()
    pesanan = _pesanan_siap_kirim(pembeli, varian)
    services.buat_pengiriman(pesanan.nomor)
    _tracking_delivered_barrier(monkeypatch, jumlah_worker)
    payload = {"order_id": "bsid-1", "status": "delivered"}

    _paralel(jumlah_worker, lambda _: services.proses_notifikasi_pengiriman(payload))

    akhir = Pesanan.objects.get(pk=pesanan.pk)
    assert akhir.status == Pesanan.Status.SELESAI
    assert akhir.status_kirim == "delivered"
    assert (
        RiwayatStatusPesanan.objects.filter(
            pesanan=akhir, status_kirim="delivered"
        ).count()
        == 1
    )
    assert (
        RiwayatStatusPesanan.objects.filter(
            pesanan=akhir, status_sesudah="selesai"
        ).count()
        == 1
    )
    assert (
        Notification.objects.filter(
            user=pembeli, key=f"order-completed-{pesanan.nomor}"
        ).count()
        == 1
    )
    assert (
        Notification.objects.filter(
            user=admin, key=f"order-ship-{pesanan.nomor}-delivered"
        ).count()
        == 1
    )


@pytest.mark.django_db(transaction=True)
def test_delivered_bersamaan_dengan_status_lebih_lama(varian, pembeli, biteship_palsu):
    _admin_kirim()
    pesanan = _pesanan_siap_kirim(pembeli, varian)
    services.buat_pengiriman(pesanan.nomor)
    biteship_palsu.tracking = {
        "status": "delivered",
        "waybill_id": "RESI123",
        "history": [],
    }

    def kirim(i):
        status = "delivered" if i == 0 else "in_transit"
        return services.proses_notifikasi_pengiriman(
            {"order_id": "bsid-1", "status": status}
        )

    _paralel(3, kirim)

    akhir = Pesanan.objects.get(pk=pesanan.pk)
    assert akhir.status == Pesanan.Status.SELESAI
    assert akhir.status_kirim == "delivered"
    assert (
        RiwayatStatusPesanan.objects.filter(
            pesanan=akhir, status_kirim="delivered"
        ).count()
        == 1
    )
    assert (
        RiwayatStatusPesanan.objects.filter(
            pesanan=akhir, status_sesudah="selesai"
        ).count()
        == 1
    )
    assert (
        RiwayatStatusPesanan.objects.filter(
            pesanan=akhir, status_kirim="in_transit"
        ).count()
        <= 1
    )
    assert (
        Notification.objects.filter(
            key=f"order-ship-{pesanan.nomor}-in_transit"
        ).count()
        <= 1
    )


@pytest.mark.django_db(transaction=True)
def test_delivered_tidak_terkonfirmasi_bersamaan_tidak_selesai(
    varian, pembeli, biteship_palsu, monkeypatch
):
    _admin_kirim()
    pesanan = _pesanan_siap_kirim(pembeli, varian)
    services.buat_pengiriman(pesanan.nomor)
    riwayat_awal = RiwayatStatusPesanan.objects.filter(pesanan=pesanan).count()
    _tracking_delivered_barrier(monkeypatch, 3, status="dropping_off")

    _paralel(
        3,
        lambda _: services.proses_notifikasi_pengiriman(
            {"order_id": "bsid-1", "status": "delivered"}
        ),
    )

    akhir = Pesanan.objects.get(pk=pesanan.pk)
    assert akhir.status == Pesanan.Status.DIKIRIM
    assert akhir.status_kirim == "confirmed"
    assert RiwayatStatusPesanan.objects.filter(pesanan=akhir).count() == riwayat_awal
    assert not RiwayatStatusPesanan.objects.filter(
        pesanan=akhir, status_kirim="delivered"
    ).exists()
    assert not Notification.objects.filter(
        user=pembeli, key=f"order-completed-{pesanan.nomor}"
    ).exists()


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize("mode", ["galat", "rusak", "id_lain"])
def test_delivered_tracking_gagal_bersamaan_tidak_selesai(
    mode, varian, pembeli, biteship_palsu
):
    _admin_kirim()
    pesanan = _pesanan_siap_kirim(pembeli, varian)
    services.buat_pengiriman(pesanan.nomor)
    if mode == "galat":
        biteship_palsu.gagal = biteship.PengirimanError()
    elif mode == "rusak":
        biteship_palsu.tracking = {"success": False, "status": "delivered"}
    else:
        biteship_palsu.tracking = {"id": "trk-lain", "status": "delivered"}

    def kirim(_):
        try:
            services.proses_notifikasi_pengiriman(
                {"order_id": "bsid-1", "status": "delivered"}
            )
            return None
        except Exception as exc:  # dikembalikan agar tidak tertelan
            return exc

    hasil = _paralel(3, kirim)
    assert all(isinstance(h, biteship.PengirimanError) for h in hasil)

    akhir = Pesanan.objects.get(pk=pesanan.pk)
    assert akhir.status == Pesanan.Status.DIKIRIM
    assert akhir.status_kirim == "confirmed"
    assert not RiwayatStatusPesanan.objects.filter(
        pesanan=akhir, status_kirim="delivered"
    ).exists()
    assert not Notification.objects.filter(
        user=pembeli, key=f"order-completed-{pesanan.nomor}"
    ).exists()


@pytest.mark.django_db(transaction=True)
def test_terminal_bersamaan_dengan_delivered_tidak_tercampur(
    varian, pembeli, biteship_palsu
):
    _admin_kirim()
    pesanan = _pesanan_siap_kirim(pembeli, varian)
    services.buat_pengiriman(pesanan.nomor)
    biteship_palsu.tracking = {
        "status": "delivered",
        "waybill_id": "RESI123",
        "history": [],
    }

    def kirim(i):
        status = "cancelled" if i == 0 else "delivered"
        return services.proses_notifikasi_pengiriman(
            {"order_id": "bsid-1", "status": status}
        )

    _paralel(2, kirim)

    akhir = Pesanan.objects.get(pk=pesanan.pk)
    assert (akhir.status_kirim, akhir.status) in {
        ("cancelled", Pesanan.Status.DIKIRIM),
        ("delivered", Pesanan.Status.SELESAI),
    }
    cancelled = RiwayatStatusPesanan.objects.filter(
        pesanan=akhir, status_kirim="cancelled"
    ).count()
    delivered = RiwayatStatusPesanan.objects.filter(
        pesanan=akhir, status_kirim="delivered"
    ).count()
    selesai = RiwayatStatusPesanan.objects.filter(
        pesanan=akhir, status_sesudah="selesai"
    ).count()
    if akhir.status_kirim == "cancelled":
        assert akhir.status == Pesanan.Status.DIKIRIM
        assert cancelled == 1 and delivered == 0 and selesai == 0
        assert not Notification.objects.filter(
            user=pembeli, key=f"order-completed-{pesanan.nomor}"
        ).exists()
    else:
        assert akhir.status == Pesanan.Status.SELESAI
        assert cancelled == 0 and delivered == 1 and selesai == 1
        assert (
            Notification.objects.filter(
                user=pembeli, key=f"order-completed-{pesanan.nomor}"
            ).count()
            == 1
        )
