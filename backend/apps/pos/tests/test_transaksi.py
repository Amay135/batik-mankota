"""Transaksi POS: pembayaran, stok, idempotensi, riwayat, shift, struk, izin."""

import threading
import time
from concurrent.futures import ThreadPoolExecutor

import pytest
from django.db import IntegrityError, close_old_connections, connection, transaction
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.accounts.permissions import ADMIN_2FA_AT_SESSION_KEY, ADMIN_2FA_SESSION_KEY
from apps.audit.models import AuditLog
from apps.catalog.models import Kategori, Motif, Produk, Varian
from apps.inventory.models import Stock, StockMovement
from apps.inventory.services import add_stock
from apps.orders.models import ItemPesanan, Pesanan
from apps.pos import services as pos_services
from apps.pos.models import Employee
from apps.store.models import StoreSettings

URL = "/api/v1/kasir/transaksi/"
SHIFT_URL = "/api/v1/kasir/shift/"
PASSWORD = "rahasia-kuat-1"


@pytest.fixture
def kasir_user(db):
    return User.objects.create_user(
        email="kasir@mankota.test",
        password=PASSWORD,
        nama_lengkap="Sari",
        role=User.Role.KASIR,
    )


@pytest.fixture
def karyawan(db, kasir_user):
    return Employee.objects.create(name="Sari", user=kasir_user)


@pytest.fixture
def shift(db, karyawan, kasir_user):
    return pos_services.open_shift(karyawan, 500_000, kasir_user)


@pytest.fixture
def kasir(shift, kasir_user):
    client = APIClient()
    client.force_login(kasir_user)
    return client


@pytest.fixture
def produk(db):
    kategori = Kategori.objects.create(
        nama="Batik Pria", slug="batik-pria", label_pendek="Pria"
    )
    motif = Motif.objects.create(nama="Parang", slug="parang")
    return Produk.objects.create(
        nama="Kemeja Parang Indigo",
        slug="kemeja-parang-indigo",
        kategori=kategori,
        teknik="cap",
        motif=motif,
        bentuk="kemeja",
        warna_utama="indigo",
        harga=365_000,
    )


@pytest.fixture
def varian(db, produk):
    varian = Varian.objects.create(
        produk=produk,
        warna="indigo",
        ukuran="L",
        sku="KM-001-ID-L",
        harga_beli=200_000,
    )
    add_stock(varian.pk, 10)
    return varian


@pytest.fixture
def varian_b(db, produk):
    varian = Varian.objects.create(
        produk=produk, warna="soga", ukuran="M", sku="KM-001-SG-M", harga_beli=150_000
    )
    add_stock(varian.pk, 5)
    return varian


def _post(client, data, key="kunci-1"):
    headers = {"Idempotency-Key": key} if key is not None else {}
    return client.post(URL, data, format="json", headers=headers)


def _tunai(varian, jumlah=1, uang=400_000):
    return {
        "item": [{"varian_id": varian.pk, "jumlah": jumlah}],
        "metode_bayar": "tunai",
        "uang_diterima": uang,
    }


def _verified_admin(user):
    client = APIClient()
    client.force_login(user)
    session = client.session
    session[ADMIN_2FA_SESSION_KEY] = user.pk
    session[ADMIN_2FA_AT_SESSION_KEY] = int(time.time())
    session.save()
    return client


# ---------- pembayaran & snapshot ----------


def test_transaksi_tunai_berhasil(kasir, varian, kasir_user, shift):
    r = _post(kasir, _tunai(varian, 2, 800_000))
    assert r.status_code == 201, r.content
    data = r.json()
    assert data["channel"] == "POS"
    assert data["status"] == "dibayar"
    assert data["total"] == 730_000
    assert data["metode_bayar"] == "tunai"
    assert data["uang_diterima"] == 800_000
    assert data["kembalian"] == 70_000
    assert data["kasir"]["id"] == kasir_user.pk
    assert data["shift"]["id"] == shift.pk
    assert data["item"][0]["harga"] == 365_000
    assert data["item"][0]["jumlah"] == 2
    assert data["item"][0]["subtotal"] == 730_000
    assert "unit_cost" not in r.content.decode()

    pesanan = Pesanan.objects.get(nomor=data["nomor"])
    assert pesanan.channel == Pesanan.Channel.POS
    assert pesanan.kasir_id == kasir_user.pk
    assert pesanan.shift_id == shift.pk
    assert pesanan.idempotency_key == "kunci-1"
    assert Stock.objects.get(variant=varian).qty_on_hand == 8
    gerak = StockMovement.objects.get(variant=varian, type=StockMovement.Type.POS_OUT)
    assert gerak.qty_delta == -2
    assert gerak.ref_id == data["nomor"]
    item = ItemPesanan.objects.get(pesanan=pesanan)
    assert item.unit_cost == 200_000
    log = AuditLog.objects.get(action=AuditLog.Action.POS_TRANSACTION)
    assert log.actor_id == kasir_user.pk
    assert log.entity_id == data["nomor"]


def test_transaksi_qris_berhasil(kasir, varian):
    r = _post(
        kasir,
        {
            "item": [{"varian_id": varian.pk, "jumlah": 1}],
            "metode_bayar": "qris",
        },
    )
    assert r.status_code == 201, r.content
    data = r.json()
    assert data["metode_bayar"] == "qris"
    assert data["uang_diterima"] is None
    assert data["kembalian"] is None


def test_transaksi_transfer_debit_berhasil(kasir, varian):
    r = _post(
        kasir,
        {
            "item": [{"varian_id": varian.pk, "jumlah": 1}],
            "metode_bayar": "transfer_bank",
        },
    )
    assert r.status_code == 201, r.content
    assert r.json()["metode_label"] == "Transfer/Debit"


def test_transaksi_beberapa_produk_dan_harga_dari_database(kasir, varian, varian_b):
    r = _post(
        kasir,
        {
            "item": [
                {"varian_id": varian.pk, "jumlah": 2, "harga": 1},
                {"varian_id": varian_b.pk, "jumlah": 1, "harga": 1},
            ],
            "metode_bayar": "qris",
            "total": 1,
        },
    )
    assert r.status_code == 201, r.content
    data = r.json()
    assert data["total"] == 2 * 365_000 + 365_000
    assert len(data["item"]) == 2
    assert all(i["harga"] == 365_000 for i in data["item"])
    assert Stock.objects.get(variant=varian).qty_on_hand == 8
    assert Stock.objects.get(variant=varian_b).qty_on_hand == 4


def test_tunai_kurang_ditolak_tanpa_perubahan(kasir, varian):
    r = _post(kasir, _tunai(varian, 1, 100_000))
    assert r.status_code == 400
    assert r.json()["code"] == "UANG_DITERIMA_KURANG"
    assert Pesanan.objects.count() == 0
    assert Stock.objects.get(variant=varian).qty_on_hand == 10
    assert StockMovement.objects.filter(type=StockMovement.Type.POS_OUT).count() == 0


def test_tunai_tanpa_uang_diterima_ditolak(kasir, varian):
    r = _post(
        kasir,
        {
            "item": [{"varian_id": varian.pk, "jumlah": 1}],
            "metode_bayar": "tunai",
        },
    )
    assert r.status_code == 400
    assert Pesanan.objects.count() == 0


# ---------- validasi produk, stok, kuantitas ----------


def test_produk_nonaktif_ditolak(kasir, varian):
    varian.produk.aktif = False
    varian.produk.save(update_fields=["aktif"])
    r = _post(kasir, _tunai(varian))
    assert r.status_code == 409
    assert r.json()["code"] == "VARIAN_NONAKTIF"
    assert Pesanan.objects.count() == 0
    assert StockMovement.objects.filter(type=StockMovement.Type.POS_OUT).count() == 0


def test_varian_nonaktif_ditolak(kasir, varian):
    varian.aktif = False
    varian.save(update_fields=["aktif"])
    r = _post(kasir, _tunai(varian))
    assert r.status_code == 409
    assert r.json()["code"] == "VARIAN_NONAKTIF"
    assert Stock.objects.get(variant=varian).qty_on_hand == 10


def test_stok_tidak_cukup_ditolak_tanpa_transaksi_parsial(kasir, varian):
    r = _post(kasir, _tunai(varian, 11, 5_000_000))
    assert r.status_code == 409
    assert r.json()["code"] == "INSUFFICIENT_STOCK"
    assert Pesanan.objects.count() == 0
    assert ItemPesanan.objects.count() == 0
    assert AuditLog.objects.filter(action=AuditLog.Action.POS_TRANSACTION).count() == 0
    assert Stock.objects.get(variant=varian).qty_on_hand == 10
    assert StockMovement.objects.filter(type=StockMovement.Type.POS_OUT).count() == 0


def test_transaksi_parsial_gagal_tidak_mengurangi_stok_varian_lain(
    kasir, varian, varian_b
):
    r = _post(
        kasir,
        {
            "item": [
                {"varian_id": varian.pk, "jumlah": 1},
                {"varian_id": varian_b.pk, "jumlah": 99},
            ],
            "metode_bayar": "qris",
        },
    )
    assert r.status_code == 409
    assert Stock.objects.get(variant=varian).qty_on_hand == 10
    assert Stock.objects.get(variant=varian_b).qty_on_hand == 5
    assert Pesanan.objects.count() == 0
    assert StockMovement.objects.filter(type=StockMovement.Type.POS_OUT).count() == 0


@pytest.mark.parametrize("jumlah", [0, -1, "abc", 1.5])
def test_kuantitas_tidak_valid_ditolak(kasir, varian, jumlah):
    r = _post(
        kasir,
        {
            "item": [{"varian_id": varian.pk, "jumlah": jumlah}],
            "metode_bayar": "qris",
        },
    )
    assert r.status_code == 400
    assert Pesanan.objects.count() == 0


def test_item_kosong_ditolak(kasir):
    r = _post(kasir, {"item": [], "metode_bayar": "qris"})
    assert r.status_code == 400


def test_varian_tidak_ditemukan_ditolak(kasir):
    r = _post(
        kasir,
        {"item": [{"varian_id": 99999, "jumlah": 1}], "metode_bayar": "qris"},
    )
    assert r.status_code == 404
    assert r.json()["code"] == "VARIAN_TIDAK_DITEMUKAN"


# ---------- shift ----------


def test_tanpa_shift_aktif_ditolak(kasir_user, varian):
    client = APIClient()
    client.force_login(kasir_user)
    r = _post(client, _tunai(varian))
    assert r.status_code == 409
    assert r.json()["code"] == "SHIFT_TIDAK_AKTIF"
    assert Pesanan.objects.count() == 0


def test_shift_sudah_ditutup_tidak_bisa_dipakai(kasir, shift, varian, kasir_user):
    pos_services.close_shift(shift.pk, 500_000, kasir_user)
    r = _post(kasir, _tunai(varian))
    assert r.status_code == 409
    assert r.json()["code"] == "SHIFT_TIDAK_AKTIF"
    assert Pesanan.objects.count() == 0


def test_shift_milik_kasir_lain_ditolak(kasir, shift, kasir_user, varian):
    pos_services.close_shift(shift.pk, 500_000, kasir_user)
    lain = User.objects.create_user(
        email="kasir2@mankota.test",
        password=PASSWORD,
        role=User.Role.KASIR,
        nama_lengkap="Budi",
    )
    karyawan_lain = Employee.objects.create(name="Budi", user=lain)
    pos_services.open_shift(karyawan_lain, 100_000, lain)
    r = _post(kasir, _tunai(varian))
    assert r.status_code == 409
    assert r.json()["code"] == "SHIFT_TIDAK_AKTIF"
    assert Pesanan.objects.count() == 0


# ---------- idempotency ----------


def test_idempotency_key_sama_payload_sama_tidak_membuat_transaksi_ganda(kasir, varian):
    r1 = _post(kasir, _tunai(varian, 1, 400_000), key="kunci-tunai")
    r2 = _post(kasir, _tunai(varian, 1, 400_000), key="kunci-tunai")
    assert r1.status_code == 201, r1.content
    assert r2.status_code == 200, r2.content
    assert r1.json()["nomor"] == r2.json()["nomor"]
    assert Pesanan.objects.filter(channel="POS").count() == 1
    assert Stock.objects.get(variant=varian).qty_on_hand == 9
    assert StockMovement.objects.filter(type=StockMovement.Type.POS_OUT).count() == 1
    assert AuditLog.objects.filter(action=AuditLog.Action.POS_TRANSACTION).count() == 1


def test_idempotency_key_sama_payload_berbeda_ditolak(kasir, varian):
    assert _post(kasir, _tunai(varian, 1, 400_000), key="kunci-sama").status_code == 201
    r = _post(kasir, _tunai(varian, 2, 800_000), key="kunci-sama")
    assert r.status_code == 409
    assert r.json()["code"] == "IDEMPOTENCY_KEY_KONFLIK"
    assert Pesanan.objects.filter(channel="POS").count() == 1
    assert Stock.objects.get(variant=varian).qty_on_hand == 9


def test_idempotency_key_wajib(kasir, varian):
    r = _post(kasir, _tunai(varian), key=None)
    assert r.status_code == 400
    assert r.json()["code"] == "IDEMPOTENCY_KEY_TIDAK_VALID"
    assert Pesanan.objects.count() == 0


@pytest.mark.django_db(transaction=True)
def test_idempotency_bersamaan_tidak_membuat_transaksi_ganda(
    kasir_user, karyawan, shift, varian
):
    if connection.vendor != "postgresql":
        pytest.skip("Tes konkurensi wajib PostgreSQL")
    barrier = threading.Barrier(4)

    def jalankan(_):
        close_old_connections()
        try:
            barrier.wait(timeout=30)
            pesanan, _dibuat = pos_services.buat_transaksi_pos(
                kasir_user,
                items=[(varian.pk, 1)],
                metode_bayar="qris",
                idempotency_key="kunci-bersamaan",
            )
            return pesanan.nomor
        finally:
            connection.close()

    with ThreadPoolExecutor(max_workers=4) as executor:
        nomor = list(executor.map(jalankan, range(4)))

    assert len(set(nomor)) == 1
    assert Pesanan.objects.filter(channel="POS").count() == 1
    assert Stock.objects.get(variant=varian).qty_on_hand == 9
    assert StockMovement.objects.filter(type=StockMovement.Type.POS_OUT).count() == 1


# ---------- konkurensi stok & locking ----------


@pytest.mark.django_db(transaction=True)
def test_transaksi_bersamaan_tidak_overselling(kasir_user, karyawan, shift, varian):
    if connection.vendor != "postgresql":
        pytest.skip("Tes konkurensi wajib PostgreSQL")
    stok_awal = 10  # stok fixture
    jumlah_pembeli = 20
    barrier = threading.Barrier(jumlah_pembeli)

    def beli(i):
        close_old_connections()
        try:
            barrier.wait(timeout=30)
            pos_services.buat_transaksi_pos(
                kasir_user,
                items=[(varian.pk, 1)],
                metode_bayar="qris",
                idempotency_key=f"bersamaan-{i}",
            )
            return True
        except pos_services.PosError as exc:
            assert exc.code == "INSUFFICIENT_STOCK"
            return False
        finally:
            connection.close()

    with ThreadPoolExecutor(max_workers=jumlah_pembeli) as executor:
        hasil = list(executor.map(beli, range(jumlah_pembeli)))

    assert sum(hasil) == stok_awal
    assert Stock.objects.get(variant=varian).qty_on_hand == 0
    assert (
        StockMovement.objects.filter(
            variant=varian, type=StockMovement.Type.POS_OUT
        ).count()
        == stok_awal
    )
    assert Pesanan.objects.filter(channel="POS").count() == stok_awal


@pytest.mark.django_db(transaction=True)
def test_dua_varian_urutan_terbalik_tanpa_deadlock(
    kasir_user, karyawan, shift, varian, varian_b
):
    if connection.vendor != "postgresql":
        pytest.skip("Tes konkurensi wajib PostgreSQL")
    add_stock(varian_b.pk, 5)  # genapkan stok kedua varian menjadi 10
    for i in range(5):
        barrier = threading.Barrier(2)

        def beli(urutan, kunci):
            close_old_connections()
            try:
                barrier.wait(timeout=30)
                pos_services.buat_transaksi_pos(
                    kasir_user,
                    items=[(v.pk, 1) for v in urutan],
                    metode_bayar="qris",
                    idempotency_key=kunci,
                )
                return True
            finally:
                connection.close()

        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = [
                executor.submit(beli, [varian, varian_b], f"AB-{i}"),
                executor.submit(beli, [varian_b, varian], f"BA-{i}"),
            ]
            assert all(f.result(timeout=30) for f in futures)
    assert Stock.objects.get(variant=varian).qty_on_hand == 0
    assert Stock.objects.get(variant=varian_b).qty_on_hand == 0
    assert StockMovement.objects.filter(type=StockMovement.Type.POS_OUT).count() == 20


# ---------- riwayat, detail, shift, struk ----------


def test_riwayat_tersimpan_di_backend_dan_bisa_dicari_difilter(
    kasir, varian, varian_b, shift
):
    tunai = _post(kasir, _tunai(varian, 1, 400_000), key="r-tunai").json()
    qris = _post(
        kasir,
        {
            "item": [{"varian_id": varian_b.pk, "jumlah": 1}],
            "metode_bayar": "qris",
        },
        key="r-qris",
    ).json()
    transfer = _post(
        kasir,
        {
            "item": [{"varian_id": varian.pk, "jumlah": 1}],
            "metode_bayar": "transfer_bank",
        },
        key="r-transfer",
    ).json()

    # Transaksi online tidak pernah muncul di riwayat POS.
    pembeli = User.objects.create_user(
        email="pembeli-riwayat@mankota.test", password=PASSWORD
    )
    Pesanan.objects.create(
        nomor="MK-RIWAYAT-1",
        channel=Pesanan.Channel.ONLINE,
        user=pembeli,
        status=Pesanan.Status.DIBAYAR,
        subtotal=100_000,
        total=100_000,
    )

    semua = kasir.get(URL).json()
    assert semua["count"] == 3

    cari = kasir.get(f"{URL}?q={qris['nomor']}").json()
    assert [t["nomor"] for t in cari["results"]] == [qris["nomor"]]

    qris_only = kasir.get(f"{URL}?metode_bayar=qris").json()
    assert [t["nomor"] for t in qris_only["results"]] == [qris["nomor"]]

    hari = timezone.localdate()
    rentang = kasir.get(f"{URL}?dari={hari}&sampai={hari}").json()
    assert rentang["count"] == 3

    detail = kasir.get(f"{URL}{tunai['nomor']}/")
    assert detail.status_code == 200
    assert detail.json()["nomor"] == tunai["nomor"]
    assert detail.json()["shift"]["id"] == shift.pk
    assert transfer["nomor"] != qris["nomor"]


def test_detail_memakai_snapshot_harga(kasir, varian, produk):
    nomor = _post(kasir, _tunai(varian, 1, 400_000)).json()["nomor"]
    produk.harga = 999_000
    produk.save(update_fields=["harga"])
    detail = kasir.get(f"{URL}{nomor}/").json()
    assert detail["total"] == 365_000
    assert detail["item"][0]["harga"] == 365_000
    assert detail["item"][0]["nama"] == "Kemeja Parang Indigo"


def test_kasir_tidak_melihat_transaksi_kasir_lain(kasir_user, karyawan, shift, varian):
    lain = User.objects.create_user(
        email="kasir2@mankota.test",
        password=PASSWORD,
        role=User.Role.KASIR,
        nama_lengkap="Budi",
    )
    klien_lain = APIClient()
    klien_lain.force_login(lain)
    # Shift terbuka milik kasir pertama; transaksi lewat service atas nama kasir pertama.
    pesanan, _ = pos_services.buat_transaksi_pos(
        kasir_user,
        items=[(varian.pk, 1)],
        metode_bayar="qris",
        idempotency_key="milik-kasir-1",
    )
    assert klien_lain.get(URL).json()["count"] == 0
    assert klien_lain.get(f"{URL}{pesanan.nomor}/").status_code == 404
    assert klien_lain.get(f"{URL}{pesanan.nomor}/struk/").status_code == 404


def test_total_shift_hanya_transaksi_pos_dan_per_metode(kasir, varian, varian_b):
    _post(kasir, _tunai(varian, 1, 400_000), key="s-tunai")
    _post(
        kasir,
        {
            "item": [{"varian_id": varian_b.pk, "jumlah": 1}],
            "metode_bayar": "qris",
        },
        key="s-qris",
    )
    _post(
        kasir,
        {
            "item": [{"varian_id": varian_b.pk, "jumlah": 1}],
            "metode_bayar": "transfer_bank",
        },
        key="s-transfer",
    )
    # Transaksi online tidak boleh masuk penjualan shift.
    pembeli = User.objects.create_user(email="pembeli@mankota.test", password=PASSWORD)
    Pesanan.objects.create(
        nomor="MK-ONLINE-1",
        channel=Pesanan.Channel.ONLINE,
        user=pembeli,
        status=Pesanan.Status.DIBAYAR,
        subtotal=5_000_000,
        ongkir=0,
        total=5_000_000,
        metode_bayar=Pesanan.Metode.QRIS,
    )

    shifts = kasir.get(SHIFT_URL).json()
    assert len(shifts) == 1
    s = shifts[0]
    assert s["jumlah_transaksi"] == 3
    assert s["penjualan_tunai"] == 365_000
    assert s["penjualan_qris"] == 365_000
    assert s["penjualan_transfer"] == 365_000
    assert s["total_penjualan"] == 365_000 * 3


def test_struk_tunai_dan_non_tunai(kasir, varian, kasir_user):
    StoreSettings.objects.create(
        nama_toko="Batik Mankota Surakarta",
        alamat="Jl. Slamet Riyadi 1",
        kota="Surakarta",
        provinsi="Jawa Tengah",
        telepon="0271123456",
        email="toko@mankota.test",
    )
    tunai = _post(kasir, _tunai(varian, 2, 800_000), key="struk-tunai").json()
    r = kasir.get(f"{URL}{tunai['nomor']}/struk/")
    assert r.status_code == 200, r.content
    data = r.json()
    assert data["nomor"] == tunai["nomor"]
    assert data["waktu"].endswith("+07:00")
    assert data["toko"]["nama_toko"] == "Batik Mankota Surakarta"
    assert data["toko"]["alamat"] == "Jl. Slamet Riyadi 1"
    assert data["kasir"] == "Sari"
    assert data["item"][0]["nama"] == "Kemeja Parang Indigo"
    assert data["item"][0]["jumlah"] == 2
    assert data["item"][0]["harga"] == 365_000
    assert data["item"][0]["subtotal"] == 730_000
    assert data["total"] == 730_000
    assert data["metode_bayar"] == "tunai"
    assert data["metode_label"] == "Tunai"
    assert data["uang_diterima"] == 800_000
    assert data["kembalian"] == 70_000
    assert "unit_cost" not in r.content.decode()

    qris = _post(
        kasir,
        {
            "item": [{"varian_id": varian.pk, "jumlah": 1}],
            "metode_bayar": "qris",
        },
        key="struk-qris",
    ).json()
    data_qris = kasir.get(f"{URL}{qris['nomor']}/struk/").json()
    assert data_qris["uang_diterima"] is None
    assert data_qris["kembalian"] is None


# ---------- izin ----------


def test_izin_transaksi_pos(kasir, varian, db):
    tamu = APIClient()
    assert tamu.get(URL).status_code == 401
    assert tamu.post(URL, _tunai(varian), format="json").status_code == 401

    pelanggan = User.objects.create_user(
        email="user@mankota.test", password=PASSWORD, role=User.Role.USER
    )
    klien_user = APIClient()
    klien_user.force_login(pelanggan)
    assert klien_user.get(URL).status_code == 403
    assert klien_user.post(URL, _tunai(varian), format="json").status_code == 403

    admin = User.objects.create_user(
        email="admin@mankota.test",
        password=PASSWORD,
        role=User.Role.ADMIN,
        nama_lengkap="Admin",
        otp_enabled=True,
    )
    tanpa_2fa = APIClient()
    tanpa_2fa.force_login(admin)
    assert tanpa_2fa.get(URL).status_code == 403

    terverifikasi = _verified_admin(admin)
    assert terverifikasi.get(URL).status_code == 200
    # Izin lolos; admin belum punya shift aktif sendiri sehingga ditolak 409, bukan 403.
    r = terverifikasi.post(
        URL, _tunai(varian), format="json", headers={"Idempotency-Key": "admin-1"}
    )
    assert r.status_code == 409
    assert r.json()["code"] == "SHIFT_TIDAK_AKTIF"


def test_constraint_channel_menolak_kombinasi_tidak_konsisten(kasir_user, shift):
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            Pesanan.objects.create(
                nomor="POS-SALAH-CHANNEL",
                channel=Pesanan.Channel.POS,
                user=kasir_user,
                kasir=kasir_user,
                shift=shift,
                status=Pesanan.Status.DIBAYAR,
                metode_bayar=Pesanan.Metode.QRIS,
                subtotal=1,
                total=1,
            )
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            Pesanan.objects.create(
                nomor="MK-SALAH-CHANNEL",
                channel=Pesanan.Channel.ONLINE,
                kasir=kasir_user,
                shift=shift,
                status=Pesanan.Status.DIBAYAR,
                subtotal=1,
                total=1,
            )


def test_constraint_tunai_menolak_uang_kurang(kasir_user, shift):
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            Pesanan.objects.create(
                nomor="POS-SALAH-TUNAI",
                channel=Pesanan.Channel.POS,
                kasir=kasir_user,
                shift=shift,
                status=Pesanan.Status.DIBAYAR,
                metode_bayar=Pesanan.Metode.TUNAI,
                cash_received=1,
                subtotal=100,
                total=100,
            )


# ---------- pelanggan pada transaksi POS (tahap 6.2) ----------


@pytest.fixture
def pelanggan_crm(db):
    from apps.crm.models import Pelanggan

    return Pelanggan.objects.create(
        nama="Rina Wulandari", telepon="081286901234", email="rina@example.test"
    )


def test_transaksi_pos_tertaut_pelanggan(kasir, varian, pelanggan_crm, kasir_user, shift):
    r = _post(kasir, {**_tunai(varian, 1, 400_000), "pelanggan_id": pelanggan_crm.pk})
    assert r.status_code == 201, r.content
    data = r.json()
    assert data["pelanggan"] == {
        "id": pelanggan_crm.pk,
        "nama": "Rina Wulandari",
        "telepon": "081286901234",
    }
    pesanan = Pesanan.objects.get(nomor=data["nomor"])
    assert pesanan.pelanggan_id == pelanggan_crm.pk
    assert pesanan.kasir_id == kasir_user.pk
    assert pesanan.shift_id == shift.pk

    riwayat = kasir.get(URL).json()["results"]
    assert riwayat[0]["pelanggan"]["id"] == pelanggan_crm.pk


def test_transaksi_pos_tanpa_pelanggan_tetap_didukung(kasir, varian):
    r = _post(kasir, _tunai(varian, 1, 400_000))
    assert r.status_code == 201, r.content
    assert r.json()["pelanggan"] is None
    assert Pesanan.objects.get(nomor=r.json()["nomor"]).pelanggan_id is None


def test_pelanggan_tidak_ditemukan_ditolak_tanpa_mengurangi_stok(kasir, varian):
    r = _post(kasir, {**_tunai(varian, 1, 400_000), "pelanggan_id": 999_999})
    assert r.status_code == 404
    assert r.json()["code"] == "PELANGGAN_TIDAK_DITEMUKAN"
    assert not Pesanan.objects.filter(channel=Pesanan.Channel.POS).exists()
    assert Stock.objects.get(variant=varian).qty_on_hand == 10


def test_idempotensi_membedakan_pelanggan(kasir, varian, pelanggan_crm):
    pertama = _post(
        kasir,
        {**_tunai(varian, 1, 400_000), "pelanggan_id": pelanggan_crm.pk},
        key="kunci-pelanggan",
    )
    assert pertama.status_code == 201
    ulang = _post(
        kasir,
        {**_tunai(varian, 1, 400_000), "pelanggan_id": pelanggan_crm.pk},
        key="kunci-pelanggan",
    )
    assert ulang.status_code == 200
    assert ulang.json()["nomor"] == pertama.json()["nomor"]

    beda = _post(kasir, _tunai(varian, 1, 400_000), key="kunci-pelanggan")
    assert beda.status_code == 409
    assert beda.json()["code"] == "IDEMPOTENCY_KEY_KONFLIK"


def test_idempotency_key_milik_kasir_lain_ditolak(kasir, varian):
    assert _post(kasir, _tunai(varian, 1, 400_000), key="kunci-bagi").status_code == 201
    lain = User.objects.create_user(
        email="kasir-idem-lain@mankota.test", password=PASSWORD, role=User.Role.KASIR
    )
    klien_lain = APIClient()
    klien_lain.force_login(lain)

    r = _post(klien_lain, _tunai(varian, 1, 400_000), key="kunci-bagi")
    assert r.status_code == 409
    assert r.json()["code"] == "IDEMPOTENCY_KEY_KONFLIK"
    assert Pesanan.objects.filter(channel="POS").count() == 1
    assert Stock.objects.get(variant=varian).qty_on_hand == 9
