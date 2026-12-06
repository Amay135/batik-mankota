import pytest
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.pos.models import CashExpense, CashShift, Employee

SHIFT = "/api/v1/kasir/shift/"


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
