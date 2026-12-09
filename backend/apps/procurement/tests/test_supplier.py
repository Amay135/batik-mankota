from apps.procurement.models import Supplier

PEMASOK = "/api/v1/pengadaan/pemasok/"


def test_tambah_dan_ubah_pemasok(verified):
    resp = verified.post(
        PEMASOK,
        {
            "nama": "  CV Kain Nusantara  ",
            "kontak": "Budi",
            "telepon": "0812-3456-7890",
            "email": "KAIN@MANKOTA.TEST",
            "alamat": "Jl. Malioboro 2",
            "catatan": "Termin 14 hari",
        },
        format="json",
    )
    assert resp.status_code == 201, resp.content
    data = resp.json()
    assert data["nama"] == "CV Kain Nusantara"
    assert data["email"] == "kain@mankota.test"
    assert data["aktif"] is True

    ubah = verified.patch(
        f"{PEMASOK}{data['id']}/", {"aktif": False, "catatan": "Pensiun"}, format="json"
    )
    assert ubah.status_code == 200, ubah.content
    assert ubah.json()["aktif"] is False
    assert Supplier.objects.get(pk=data["id"]).catatan == "Pensiun"


def test_validasi_pemasok(verified, db):
    assert verified.post(PEMASOK, {}, format="json").status_code == 400
    assert verified.post(PEMASOK, {"nama": "   "}, format="json").status_code == 400
    assert (
        verified.post(
            PEMASOK, {"nama": "Toko A", "telepon": "abc"}, format="json"
        ).status_code
        == 400
    )
    assert (
        verified.post(
            PEMASOK, {"nama": "Toko A", "email": "bukan-email"}, format="json"
        ).status_code
        == 400
    )


def test_daftar_cari_filter_dan_paginasi(verified, db):
    Supplier.objects.create(nama="Alpha", telepon="0811000001")
    Supplier.objects.create(nama="Beta", aktif=False)
    Supplier.objects.create(nama="Gamma", telepon="0811000003")

    semua = verified.get(PEMASOK).json()
    assert semua["count"] == 3

    nonaktif = verified.get(f"{PEMASOK}?aktif=false").json()
    assert [s["nama"] for s in nonaktif["results"]] == ["Beta"]

    cari = verified.get(f"{PEMASOK}?q=gamma").json()
    assert [s["nama"] for s in cari["results"]] == ["Gamma"]

    halaman = verified.get(f"{PEMASOK}?per_halaman=1&page=2").json()
    assert halaman["count"] == 3
    assert len(halaman["results"]) == 1


def test_pemasok_hanya_admin_2fa(verified, unverified, kasir_client, user_client):
    from rest_framework.test import APIClient

    assert verified.get(PEMASOK).status_code == 200
    assert unverified.get(PEMASOK).status_code == 403
    assert kasir_client.get(PEMASOK).status_code == 403
    assert user_client.get(PEMASOK).status_code == 403
    assert APIClient().get(PEMASOK).status_code == 401
