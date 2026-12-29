import threading
import time
from concurrent.futures import ThreadPoolExecutor

import pytest
from django.db import close_old_connections, connection
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.accounts.permissions import ADMIN_2FA_AT_SESSION_KEY, ADMIN_2FA_SESSION_KEY
from apps.catalog.models import Kategori, Motif, Produk, Varian
from apps.inventory.services import add_stock
from apps.orders.models import Pesanan
from apps.pos import services
from apps.pos.models import CashExpense, CashShift, Employee

SHIFT = "/api/v1/kasir/shift/"
PASSWORD = "rahasia-kuat-1"


def _klien(role):
    user = User.objects.create_user(
        email=f"{role}@mankota.test", password="rahasia-kuat-1", role=role
    )
    client = APIClient()
    client.force_login(user)
    return client


@pytest.fixture
def kasir(db):
    return _klien("kasir")


@pytest.fixture
def karyawan(db):
    return Employee.objects.create(name="Sari")


def _buka(client, karyawan, saldo=500_000):
    return client.post(
        SHIFT, {"karyawan_id": karyawan.pk, "saldo_awal": saldo}, format="json"
    )


def test_user_dan_tamu_ditolak(db):
    assert _klien("user").get(SHIFT).status_code == 403
    assert APIClient().get(SHIFT).status_code == 401


def test_izin_shift_untuk_setiap_role(kasir, karyawan):
    shift_id = _buka(kasir, karyawan).json()["id"]
    url = f"{SHIFT}{shift_id}/tutup/"
    tamu = APIClient()
    assert tamu.post(url, {"uang_aktual": 500_000}, format="json").status_code == 401

    pelanggan = User.objects.create_user(
        email="user-shift@mankota.test", password=PASSWORD, role=User.Role.USER
    )
    klien_user = APIClient()
    klien_user.force_login(pelanggan)
    assert (
        klien_user.post(url, {"uang_aktual": 500_000}, format="json").status_code == 403
    )
    assert klien_user.get(SHIFT).status_code == 403

    admin = User.objects.create_user(
        email="admin-shift-2fa@mankota.test",
        password=PASSWORD,
        role=User.Role.ADMIN,
        otp_enabled=True,
    )
    tanpa_2fa = APIClient()
    tanpa_2fa.force_login(admin)
    assert (
        tanpa_2fa.post(url, {"uang_aktual": 500_000}, format="json").status_code == 403
    )
    assert tanpa_2fa.get(SHIFT).status_code == 403


def test_alur_buka_ubah_pengeluaran_tutup(kasir, karyawan):
    response = _buka(kasir, karyawan)
    assert response.status_code == 201
    assert response.json()["pemegang"] == "Sari"
    url = f"{SHIFT}{response.json()['id']}/"

    ubah = kasir.patch(url, {"saldo_awal": 750_000}, format="json")
    assert ubah.json()["saldo_awal"] == 750_000

    keluar = kasir.post(
        f"{url}pengeluaran/", {"jumlah": 35_000, "keterangan": "plastik"}, format="json"
    )
    assert keluar.status_code == 201
    assert keluar.json()["pengeluaran"][0]["jumlah"] == 35_000

    tutup = kasir.post(f"{url}tutup/", {"uang_aktual": 715_000}, format="json")
    assert tutup.status_code == 200
    assert tutup.json()["uang_aktual"] == 715_000
    assert tutup.json()["ditutup"] is not None
    assert _buka(kasir, karyawan).status_code == 201


def test_hanya_satu_shift_aktif(kasir, karyawan):
    _buka(kasir, karyawan)
    response = _buka(kasir, karyawan)
    assert response.status_code == 409
    assert response.json()["code"] == "SHIFT_MASIH_AKTIF"
    assert CashShift.objects.count() == 1


def test_shift_tertutup_tidak_bisa_diubah(kasir, karyawan):
    url = f"{SHIFT}{_buka(kasir, karyawan).json()['id']}/"
    kasir.post(f"{url}tutup/", {"uang_aktual": 500_000}, format="json")

    assert kasir.patch(url, {"saldo_awal": 1}, format="json").status_code == 409
    keluar = kasir.post(
        f"{url}pengeluaran/", {"jumlah": 1000, "keterangan": "x"}, format="json"
    )
    assert keluar.status_code == 409
    assert (
        kasir.post(f"{url}tutup/", {"uang_aktual": 1}, format="json").status_code == 409
    )
    assert CashExpense.objects.count() == 0


@pytest.mark.parametrize("saldo", [-1, "abc"])
def test_nominal_tidak_valid(kasir, karyawan, saldo):
    assert _buka(kasir, karyawan, saldo).status_code == 400


# ---------- rekap shift & keamanan penutupan ----------


@pytest.fixture
def varian(db):
    kategori = Kategori.objects.create(
        nama="Batik Pria", slug="batik-pria", label_pendek="Pria"
    )
    motif = Motif.objects.create(nama="Parang", slug="parang")
    produk = Produk.objects.create(
        nama="Kemeja Parang",
        slug="kemeja-parang",
        kategori=kategori,
        teknik="cap",
        motif=motif,
        bentuk="kemeja",
        warna_utama="indigo",
        harga=100_000,
    )
    varian = Varian.objects.create(
        produk=produk, warna="indigo", ukuran="L", sku="SHIFT-1", harga_beli=50_000
    )
    add_stock(varian.pk, 100)
    varian_b = Varian.objects.create(
        produk=produk, warna="soga", ukuran="M", sku="SHIFT-2", harga_beli=50_000
    )
    add_stock(varian_b.pk, 100)
    return varian, varian_b


def _admin_terverifikasi():
    admin = User.objects.create_user(
        email="admin-shift@mankota.test",
        password=PASSWORD,
        role=User.Role.ADMIN,
        otp_enabled=True,
    )
    client = APIClient()
    client.force_login(admin)
    session = client.session
    session[ADMIN_2FA_SESSION_KEY] = admin.pk
    session[ADMIN_2FA_AT_SESSION_KEY] = int(time.time())
    session.save()
    return client


def _pos_belum_bayar(shift, kasir_user, *, status, total):
    return Pesanan.objects.create(
        nomor=f"POS-{status[:3].upper()}-{total}",
        channel=Pesanan.Channel.POS,
        kasir=kasir_user,
        shift=shift,
        status=status,
        metode_bayar=Pesanan.Metode.QRIS,
        subtotal=total,
        total=total,
    )


def test_rekap_shift_dari_backend_sebelum_dan_setelah_tutup(kasir, karyawan, varian):
    varian_a, varian_b = varian
    kasir_user = User.objects.get(email="kasir@mankota.test")
    buka = _buka(kasir, karyawan, 500_000).json()
    shift = CashShift.objects.get(pk=buka["id"])

    services.buat_transaksi_pos(
        kasir_user,
        items=[(varian_a.pk, 1)],
        metode_bayar=Pesanan.Metode.TUNAI,
        uang_diterima=150_000,
        idempotency_key="rekap-tunai",
    )
    services.buat_transaksi_pos(
        kasir_user,
        items=[(varian_a.pk, 2)],
        metode_bayar=Pesanan.Metode.QRIS,
        idempotency_key="rekap-qris",
    )
    services.buat_transaksi_pos(
        kasir_user,
        items=[(varian_b.pk, 1)],
        metode_bayar=Pesanan.Metode.TRANSFER,
        idempotency_key="rekap-transfer",
    )
    # Satu transaksi berisi dua item tidak boleh dihitung dua kali.
    services.buat_transaksi_pos(
        kasir_user,
        items=[(varian_a.pk, 1), (varian_b.pk, 1)],
        metode_bayar=Pesanan.Metode.TUNAI,
        uang_diterima=200_000,
        idempotency_key="rekap-dua-item",
    )

    pembeli = User.objects.create_user(
        email="pembeli-shift@mankota.test", password=PASSWORD
    )
    Pesanan.objects.create(
        nomor="MK-ONLINE-SHIFT",
        channel=Pesanan.Channel.ONLINE,
        user=pembeli,
        status=Pesanan.Status.DIBAYAR,
        subtotal=9_000_000,
        total=9_000_000,
        metode_bayar=Pesanan.Metode.QRIS,
    )
    _pos_belum_bayar(shift, kasir_user, status=Pesanan.Status.MENUNGGU, total=7_000_000)
    _pos_belum_bayar(shift, kasir_user, status=Pesanan.Status.BATAL, total=8_000_000)

    url = f"{SHIFT}{shift.pk}/"
    assert (
        kasir.post(
            f"{url}pengeluaran/",
            {"jumlah": 30_000, "keterangan": "plastik"},
            format="json",
        ).status_code
        == 201
    )
    assert (
        kasir.post(
            f"{url}pengeluaran/",
            {"jumlah": 20_000, "keterangan": "parkir"},
            format="json",
        ).status_code
        == 201
    )

    # Rekap sebelum ditutup: tunai 100k + 200k = 300k, QRIS 200k, transfer 100k.
    sebelum = kasir.get(SHIFT).json()[0]
    assert sebelum["saldo_awal"] == 500_000
    assert sebelum["jumlah_transaksi"] == 4
    assert sebelum["penjualan_tunai"] == 300_000
    assert sebelum["penjualan_qris"] == 200_000
    assert sebelum["penjualan_transfer"] == 100_000
    assert sebelum["total_penjualan"] == 600_000
    assert sebelum["pengeluaran_kas"] == 50_000
    assert sebelum["kas_seharusnya"] == 500_000 + 300_000 - 50_000
    assert sebelum["uang_aktual"] is None
    assert sebelum["selisih"] is None

    # Field rekap tambahan dari frontend diabaikan; backend tetap menghitung sendiri.
    tutup = kasir.post(
        f"{url}tutup/",
        {
            "uang_aktual": 740_000,
            "total_tunai": 9_999_999,
            "total_qris": 9_999_999,
            "total_transfer": 9_999_999,
            "kas_seharusnya": 1,
            "selisih": 1,
        },
        format="json",
    )
    assert tutup.status_code == 200, tutup.content
    data = tutup.json()
    assert data["kas_seharusnya"] == 750_000
    assert data["uang_aktual"] == 740_000
    assert data["selisih"] == -10_000
    assert data["pengeluaran_kas"] == 50_000
    assert data["ditutup"] is not None

    # Setelah ditutup: data tersimpan konsisten dan sama dengan laporan admin.
    sesudah = kasir.get(SHIFT).json()[0]
    for kunci in (
        "saldo_awal",
        "jumlah_transaksi",
        "penjualan_tunai",
        "penjualan_qris",
        "penjualan_transfer",
        "total_penjualan",
        "pengeluaran_kas",
        "kas_seharusnya",
        "uang_aktual",
        "selisih",
    ):
        assert sesudah[kunci] == data[kunci]

    admin_client = _admin_terverifikasi()
    laporan = admin_client.get(f"/api/v1/laporan/shift/{shift.pk}/").json()
    assert laporan["total_tunai"] == 300_000
    assert laporan["total_qris"] == 200_000
    assert laporan["total_transfer"] == 100_000
    assert laporan["total_penjualan"] == 600_000
    assert laporan["pengeluaran_kas"] == 50_000
    assert laporan["kas_seharusnya"] == 750_000
    assert laporan["kas_aktual"] == 740_000
    assert laporan["selisih"] == -10_000


def test_kasir_tidak_bisa_mengelola_shift_kasir_lain(kasir, karyawan):
    shift_id = _buka(kasir, karyawan).json()["id"]
    lain_user = User.objects.create_user(
        email="kasir-lain@mankota.test", password=PASSWORD, role=User.Role.KASIR
    )
    klien_lain = APIClient()
    klien_lain.force_login(lain_user)

    url = f"{SHIFT}{shift_id}/"
    r = klien_lain.post(f"{url}tutup/", {"uang_aktual": 500_000}, format="json")
    assert r.status_code == 403
    assert r.json()["code"] == "SHIFT_BUKAN_MILIK_ANDA"
    assert klien_lain.patch(url, {"saldo_awal": 1}, format="json").status_code == 403
    r = klien_lain.post(
        f"{url}pengeluaran/",
        {"jumlah": 1000, "keterangan": "x"},
        format="json",
    )
    assert r.status_code == 403
    assert CashShift.objects.get(pk=shift_id).is_open is True
    assert CashExpense.objects.count() == 0


def test_admin_terverifikasi_dapat_menutup_shift(db, karyawan, kasir):
    shift_id = _buka(kasir, karyawan).json()["id"]
    admin_client = _admin_terverifikasi()

    r = admin_client.post(
        f"{SHIFT}{shift_id}/tutup/", {"uang_aktual": 500_000}, format="json"
    )
    assert r.status_code == 200
    assert r.json()["selisih"] == 0


@pytest.mark.parametrize("aktual", [-1, "abc"])
def test_uang_aktual_tidak_valid_ditolak(kasir, karyawan, aktual):
    shift_id = _buka(kasir, karyawan).json()["id"]
    r = kasir.post(f"{SHIFT}{shift_id}/tutup/", {"uang_aktual": aktual}, format="json")
    assert r.status_code == 400
    assert CashShift.objects.get(pk=shift_id).is_open is True


@pytest.mark.django_db(transaction=True)
def test_dua_penutupan_bersamaan_hanya_satu_yang_berhasil(db):
    if connection.vendor != "postgresql":
        pytest.skip("Tes konkurensi wajib PostgreSQL")
    user = User.objects.create_user(
        email="kasir-bersamaan@mankota.test", password=PASSWORD, role=User.Role.KASIR
    )
    karyawan = Employee.objects.create(name="Sari", user=user)
    shift = services.open_shift(karyawan, 500_000, user)
    barrier = threading.Barrier(2)

    def tutup(_):
        close_old_connections()
        try:
            barrier.wait(timeout=30)
            services.close_shift(shift.pk, 500_000, user)
            return "berhasil"
        except services.PosError as exc:
            return exc.code
        finally:
            connection.close()

    with ThreadPoolExecutor(max_workers=2) as executor:
        hasil = list(executor.map(tutup, range(2)))

    assert sorted(hasil) == ["SHIFT_SUDAH_DITUTUP", "berhasil"]
    shift.refresh_from_db()
    assert shift.is_open is False
    assert shift.closed_at is not None
    assert shift.closed_by_id == user.pk


def test_daftar_shift_kasir_hanya_miliknya(kasir, karyawan):
    shift_id = _buka(kasir, karyawan).json()["id"]
    lain = User.objects.create_user(
        email="kasir-daftar-lain@mankota.test", password=PASSWORD, role=User.Role.KASIR
    )
    klien_lain = APIClient()
    klien_lain.force_login(lain)

    assert klien_lain.get(SHIFT).json() == []
    assert [s["id"] for s in _admin_terverifikasi().get(SHIFT).json()] == [shift_id]


def test_serializer_shift_menghitung_rekap_sekali(kasir, karyawan, monkeypatch):
    from apps.pos import selectors as pos_selectors
    from apps.pos.serializers import ShiftSerializer

    shift_id = _buka(kasir, karyawan).json()["id"]
    shift = CashShift.objects.get(pk=shift_id)
    panggilan = []
    asli = pos_selectors.rekap_shift

    def hitung(s):
        panggilan.append(s.pk)
        return asli(s)

    monkeypatch.setattr(pos_selectors, "rekap_shift", hitung)
    data = ShiftSerializer(shift).data

    assert len(panggilan) == 1
    assert data["kas_seharusnya"] == 500_000
