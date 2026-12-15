from apps.audit.models import AuditLog
from apps.finance.models import Expense

PENGELUARAN = "/api/v1/keuangan/pengeluaran/"


def _body(**ubah):
    data = {
        "tanggal": "2026-12-01",
        "kategori": "operasional",
        "deskripsi": "Beli ATK",
        "nominal": 75_000,
        "metode": "tunai",
        "catatan": "",
    }
    data.update(ubah)
    return data


def test_tambah_ubah_konfirmasi_dan_hapus(verified):
    resp = verified.post(PENGELUARAN, _body(), format="json")
    assert resp.status_code == 201, resp.content
    data = resp.json()
    assert data["nomor"].startswith("PGL-20261201-")
    assert data["status"] == "draft"
    assert data["dibuat_oleh"] == "admin-keuangan@mankota.test"

    ubah = verified.patch(
        f"{PENGELUARAN}{data['id']}/",
        {"nominal": 80_000, "deskripsi": "Beli ATK dan tinta"},
        format="json",
    )
    assert ubah.status_code == 200, ubah.content
    assert ubah.json()["nominal"] == 80_000

    konfirmasi = verified.post(f"{PENGELUARAN}{data['id']}/konfirmasi/")
    assert konfirmasi.status_code == 200
    assert konfirmasi.json()["status"] == "dikonfirmasi"

    assert (
        verified.patch(
            f"{PENGELUARAN}{data['id']}/", {"nominal": 1}, format="json"
        ).status_code
        == 409
    )
    assert verified.delete(f"{PENGELUARAN}{data['id']}/").status_code == 409
    assert verified.post(f"{PENGELUARAN}{data['id']}/konfirmasi/").status_code == 409

    assert AuditLog.objects.filter(action=AuditLog.Action.EXPENSE_CHANGE).count() >= 3


def test_hapus_draft(verified):
    data = verified.post(PENGELUARAN, _body(), format="json").json()
    assert verified.delete(f"{PENGELUARAN}{data['id']}/").status_code == 204
    assert Expense.objects.count() == 0


def test_validasi_nominal_kategori_dan_deskripsi(verified):
    for nominal in (0, -1):
        assert (
            verified.post(
                PENGELUARAN, _body(nominal=nominal), format="json"
            ).status_code
            == 400
        )
    assert (
        verified.post(PENGELUARAN, _body(kategori=""), format="json").status_code == 400
    )
    assert (
        verified.post(
            PENGELUARAN, _body(kategori="tidak-ada"), format="json"
        ).status_code
        == 400
    )
    assert (
        verified.post(PENGELUARAN, _body(deskripsi="  "), format="json").status_code
        == 400
    )
    assert (
        verified.post(PENGELUARAN, _body(metode=""), format="json").status_code == 400
    )


def test_filter_tanggal_kategori_status_dan_paginasi(verified):
    a = verified.post(PENGELUARAN, _body(), format="json").json()
    b = verified.post(
        PENGELUARAN,
        _body(tanggal="2026-11-15", kategori="internet", deskripsi="WiFi"),
        format="json",
    ).json()
    verified.post(PENGELUARAN, _body(kategori="listrik_air"), format="json")
    verified.post(f"{PENGELUARAN}{b['id']}/konfirmasi/")

    semua = verified.get(PENGELUARAN).json()
    assert semua["count"] == 3
    assert semua["ringkasan"]["total_nominal"] == 225_000

    per_kategori = verified.get(f"{PENGELUARAN}?kategori=internet").json()
    assert [e["nomor"] for e in per_kategori["results"]] == [b["nomor"]]

    per_status = verified.get(f"{PENGELUARAN}?status=dikonfirmasi").json()
    assert [e["nomor"] for e in per_status["results"]] == [b["nomor"]]

    per_tanggal = verified.get(
        f"{PENGELUARAN}?dari=2026-11-01&sampai=2026-11-30"
    ).json()
    assert [e["nomor"] for e in per_tanggal["results"]] == [b["nomor"]]
    assert (
        verified.get(f"{PENGELUARAN}?dari=2026-12-02&sampai=2026-12-01").status_code
        == 400
    )

    cari = verified.get(f"{PENGELUARAN}?q=wifi").json()
    assert cari["count"] == 1

    halaman = verified.get(f"{PENGELUARAN}?per_halaman=1&page=2").json()
    assert halaman["count"] == 3
    assert len(halaman["results"]) == 1
    assert a["id"] != 0


def test_pengeluaran_hanya_admin_2fa(verified, unverified, kasir_client, user_client):
    from rest_framework.test import APIClient

    assert verified.get(PENGELUARAN).status_code == 200
    assert unverified.get(PENGELUARAN).status_code == 403
    assert kasir_client.get(PENGELUARAN).status_code == 403
    assert user_client.get(PENGELUARAN).status_code == 403
    assert APIClient().get(PENGELUARAN).status_code == 401
