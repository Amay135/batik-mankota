import pytest
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.pos.models import Attendance, Employee

KARYAWAN = "/api/v1/kasir/karyawan/"
ABSENSI = "/api/v1/kasir/absensi/"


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
    return Employee.objects.create(name="Sari", phone="0812000")


def test_kasir_melihat_nama_tanpa_nomor_hp(kasir, karyawan):
    Employee.objects.create(name="Nonaktif", is_active=False)
    response = kasir.get(KARYAWAN)
    assert response.status_code == 200
    assert response.json() == [{"id": karyawan.pk, "nama": "Sari"}]


def test_kasir_tidak_boleh_menambah_atau_mengubah(kasir, karyawan):
    assert kasir.post(KARYAWAN, {"nama": "Budi"}, format="json").status_code == 403
    url = f"{KARYAWAN}{karyawan.pk}/"
    assert kasir.patch(url, {"aktif": False}, format="json").status_code == 403


@pytest.mark.parametrize("url", [KARYAWAN, ABSENSI])
def test_user_dan_tamu_ditolak(db, url):
    assert _klien("user").get(url).status_code == 403
    assert APIClient().get(url).status_code == 401


def test_admin_tanpa_2fa_ditolak(db):
    assert _klien("admin").get(KARYAWAN).status_code == 403


def test_masuk_lalu_pulang(kasir, karyawan):
    body = {"karyawan_id": karyawan.pk}
    assert kasir.post(f"{ABSENSI}masuk/", body, format="json").status_code == 200
    pulang = kasir.post(f"{ABSENSI}pulang/", body, format="json")
    assert pulang.status_code == 200
    assert pulang.json()["pulang"] is not None
    assert len(kasir.get(ABSENSI).json()) == 1


def test_masuk_dua_kali_ditolak(kasir, karyawan):
    body = {"karyawan_id": karyawan.pk}
    kasir.post(f"{ABSENSI}masuk/", body, format="json")
    response = kasir.post(f"{ABSENSI}masuk/", body, format="json")
    assert response.status_code == 409
    assert response.json()["code"] == "SUDAH_ABSEN_MASUK"
    assert Attendance.objects.count() == 1


def test_pulang_tanpa_masuk_ditolak(kasir, karyawan):
    response = kasir.post(
        f"{ABSENSI}pulang/", {"karyawan_id": karyawan.pk}, format="json"
    )
    assert response.status_code == 409
    assert response.json()["code"] == "BELUM_ABSEN_MASUK"


def test_karyawan_nonaktif_tidak_bisa_absen(kasir, karyawan):
    karyawan.is_active = False
    karyawan.save(update_fields=["is_active"])
    response = kasir.post(
        f"{ABSENSI}masuk/", {"karyawan_id": karyawan.pk}, format="json"
    )
    assert response.status_code == 404


def test_tanggal_tidak_valid(kasir):
    assert kasir.get(f"{ABSENSI}?tanggal=2026-13-40").status_code == 400
