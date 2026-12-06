import pytest
from rest_framework.test import APIClient

from apps.accounts.models import AlamatTersimpan, User

PASSWORD = "rahasia-kuat-1"
URL = "/api/v1/auth/alamat/"


def _data(**ubah):
    d = {
        "label": "Rumah",
        "nama_penerima": "Rina",
        "whatsapp": "0812 8690 1234",
        "alamat": "Jl. Slamet Riyadi No. 1",
        "provinsi": "Jawa Tengah",
        "kota": "Kota Surakarta",
        "kecamatan": "Laweyan",
        "kode_pos": "57148",
    }
    d.update(ubah)
    return d


def _klien(email="a@mankota.test"):
    User.objects.create_user(email=email, password=PASSWORD, nama_lengkap="A")
    c = APIClient()
    assert c.login(username=email, password=PASSWORD)
    return c


@pytest.mark.django_db
def test_alamat_pertama_otomatis_utama_dan_utama_baru_menggantikan():
    c = _klien()
    a = c.post(URL, _data(), format="json")
    assert a.status_code == 201 and a.json()["utama"] is True
    b = c.post(URL, _data(label="Kantor"), format="json").json()
    assert b["utama"] is False
    r = c.patch(f"{URL}{b['id']}/", {"utama": True}, format="json")
    assert r.status_code == 200 and r.json()["utama"] is True
    daftar = c.get(URL).json()
    assert [x["label"] for x in daftar] == ["Kantor", "Rumah"]
    assert [x["utama"] for x in daftar] == [True, False]


@pytest.mark.django_db
def test_utama_baru_saat_membuat_menurunkan_yang_lama():
    c = _klien()
    c.post(URL, _data(), format="json")
    r = c.post(URL, _data(label="Kantor", utama=True), format="json").json()
    assert r["utama"] is True
    assert AlamatTersimpan.objects.filter(utama=True).count() == 1


@pytest.mark.django_db
def test_tidak_bisa_melepas_utama_tanpa_pengganti():
    c = _klien()
    a = c.post(URL, _data(), format="json").json()
    r = c.patch(f"{URL}{a['id']}/", {"utama": False}, format="json").json()
    assert r["utama"] is True


@pytest.mark.django_db
def test_hapus_alamat_utama_menaikkan_berikutnya():
    c = _klien()
    a = c.post(URL, _data(), format="json").json()
    b = c.post(URL, _data(label="Kantor"), format="json").json()
    assert c.delete(f"{URL}{a['id']}/").status_code == 204
    sisa = c.get(URL).json()
    assert [x["id"] for x in sisa] == [b["id"]] and sisa[0]["utama"] is True
    assert c.delete(f"{URL}{b['id']}/").status_code == 204
    assert c.get(URL).json() == []


@pytest.mark.django_db
def test_batas_sepuluh_alamat():
    c = _klien()
    for i in range(10):
        assert c.post(URL, _data(label=f"A{i}"), format="json").status_code == 201
    assert c.post(URL, _data(label="Lebih"), format="json").status_code == 400


@pytest.mark.django_db
def test_alamat_orang_lain_tidak_terlihat_dan_tidak_bisa_diubah():
    c1, c2 = _klien("a@mankota.test"), _klien("b@mankota.test")
    a = c1.post(URL, _data(), format="json").json()
    assert c2.get(URL).json() == []
    assert (
        c2.patch(f"{URL}{a['id']}/", {"label": "x"}, format="json").status_code == 404
    )
    assert c2.delete(f"{URL}{a['id']}/").status_code == 404
    assert AlamatTersimpan.objects.get(pk=a["id"]).label == "Rumah"


@pytest.mark.django_db
def test_validasi_kode_pos_dan_whatsapp():
    c = _klien()
    r = c.post(URL, _data(kode_pos="12", whatsapp="abc"), format="json")
    assert r.status_code == 400
    assert set(r.json()) == {"kode_pos", "whatsapp"}


@pytest.mark.django_db
def test_tamu_ditolak():
    assert APIClient().get(URL).status_code == 401


@pytest.mark.django_db
def test_profil_ubah_dan_validasi_email():
    c = _klien("a@mankota.test")
    User.objects.create_user(email="lain@mankota.test", password=PASSWORD)
    r = c.patch(
        "/api/v1/auth/profil/",
        {
            "nama_lengkap": "Rina W",
            "whatsapp": "0812 1111 2222",
            "email": "Baru@Mankota.test",
        },
        format="json",
    )
    assert r.status_code == 200 and r.json()["email"] == "baru@mankota.test"
    assert (
        c.patch(
            "/api/v1/auth/profil/", {"email": "lain@mankota.test"}, format="json"
        ).status_code
        == 400
    )
    assert (
        c.patch("/api/v1/auth/profil/", {"whatsapp": "xx"}, format="json").status_code
        == 400
    )
    # Role tidak bisa diubah lewat profil.
    c.patch("/api/v1/auth/profil/", {"role": "admin"}, format="json")
    assert User.objects.get(email="baru@mankota.test").role == "user"


@pytest.mark.django_db(transaction=True)
def test_dua_utama_bersamaan_tetap_satu():
    import threading
    from concurrent.futures import ThreadPoolExecutor

    from django.db import close_old_connections, connection

    from apps.accounts import services

    if connection.vendor != "postgresql":
        pytest.skip("Tes konkurensi wajib PostgreSQL")
    user = User.objects.create_user(email="c@mankota.test", password=PASSWORD)
    services.simpan_alamat(user, _data(label="Awal"))
    barrier = threading.Barrier(2)

    def tambah(i):
        close_old_connections()
        try:
            barrier.wait(timeout=30)
            services.simpan_alamat(user, _data(label=f"B{i}", utama=True))
        finally:
            connection.close()

    with ThreadPoolExecutor(max_workers=2) as ex:
        list(ex.map(tambah, range(2)))
    assert AlamatTersimpan.objects.filter(user=user, utama=True).count() == 1
    assert AlamatTersimpan.objects.filter(user=user).count() == 3
