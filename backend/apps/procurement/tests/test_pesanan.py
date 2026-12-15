from apps.audit.models import AuditLog
from apps.procurement.models import PurchaseOrderItem

PESANAN = "/api/v1/pengadaan/pesanan/"


def _body(pemasok, *items):
    return {
        "supplier": pemasok.pk,
        "tanggal": "2026-12-01",
        "catatan": "Restock akhir tahun",
        "items": [
            {"varian": varian.pk, "qty": qty, "unit_cost": cost}
            for varian, qty, cost in items
        ],
    }


def _buat(verified, pemasok, varian, varian_b):
    resp = verified.post(
        PESANAN,
        _body(pemasok, (varian, 2, 50_000), (varian_b, 3, 40_000)),
        format="json",
    )
    assert resp.status_code == 201, resp.content
    return resp.json()


def test_buat_pesanan_menghitung_total_dan_snapshot(
    verified, pemasok, varian, varian_b
):
    data = _buat(verified, pemasok, varian, varian_b)

    assert data["nomor"].startswith("PO-20261201-")
    assert data["status"] == "draft"
    assert data["total"] == 220_000
    assert data["jumlah_item"] == 5
    assert {item["sku"]: item["unit_cost"] for item in data["items"]} == {
        "PND-A": 50_000,
        "PND-B": 40_000,
    }
    assert {item["sku"]: item["subtotal"] for item in data["items"]} == {
        "PND-A": 100_000,
        "PND-B": 120_000,
    }

    # Snapshot tidak ikut berubah saat harga beli varian diubah.
    varian.harga_beli = 99_000
    varian.save(update_fields=["harga_beli"])
    detail = verified.get(f"{PESANAN}{data['id']}/").json()
    assert {item["sku"]: item["unit_cost"] for item in detail["items"]}[
        "PND-A"
    ] == 50_000

    assert AuditLog.objects.filter(
        action=AuditLog.Action.PURCHASE_ORDER_CHANGE
    ).exists()


def test_validasi_item_dan_pemasok(verified, pemasok, varian, varian_b):
    tanpa_item = _body(pemasok)
    assert verified.post(PESANAN, tanpa_item, format="json").status_code == 400

    duplikat = _body(pemasok, (varian, 1, 10_000), (varian, 2, 10_000))
    assert verified.post(PESANAN, duplikat, format="json").status_code == 400

    for qty, cost in (
        (0, 10_000),
        (1, 0),
        (-1, 10_000),
        (1_000_001, 10_000),
        (1, 1_000_000_000_001),
    ):
        body = _body(pemasok, (varian, qty, cost))
        assert verified.post(PESANAN, body, format="json").status_code == 400

    tanpa_supplier = _body(pemasok, (varian, 1, 10_000))
    tanpa_supplier.pop("supplier")
    assert verified.post(PESANAN, tanpa_supplier, format="json").status_code == 400

    pemasok.aktif = False
    pemasok.save(update_fields=["aktif"])
    assert (
        verified.post(
            PESANAN, _body(pemasok, (varian, 1, 10_000)), format="json"
        ).status_code
        == 400
    )


def test_ubah_hanya_draf_dan_total_dihitung_ulang(verified, pemasok, varian, varian_b):
    data = _buat(verified, pemasok, varian, varian_b)

    ubah = verified.patch(
        f"{PESANAN}{data['id']}/",
        {
            "catatan": "Diubah",
            "items": [{"varian": varian.pk, "qty": 1, "unit_cost": 75_000}],
        },
        format="json",
    )
    assert ubah.status_code == 200, ubah.content
    assert ubah.json()["total"] == 75_000
    assert ubah.json()["catatan"] == "Diubah"
    assert PurchaseOrderItem.objects.filter(pesanan_id=data["id"]).count() == 1

    assert (
        verified.post(f"{PESANAN}{data['id']}/ajukan/").json()["status"] == "diajukan"
    )
    ditolak = verified.patch(
        f"{PESANAN}{data['id']}/", {"catatan": "Tidak boleh"}, format="json"
    )
    assert ditolak.status_code == 409
    assert ditolak.json()["code"] == "PESANAN_TIDAK_DAPAT_DIEDIT"

    assert (
        verified.post(f"{PESANAN}{data['id']}/batal/").json()["status"] == "dibatalkan"
    )
    assert verified.post(f"{PESANAN}{data['id']}/batal/").status_code == 409


def test_daftar_filter_dan_paginasi(verified, pemasok, varian, varian_b):
    _buat(verified, pemasok, varian, varian_b)

    semua = verified.get(PESANAN).json()
    assert semua["count"] == 1
    assert semua["results"][0]["supplier_nama"] == pemasok.nama

    filter_status = verified.get(f"{PESANAN}?status=draft").json()
    assert filter_status["count"] == 1
    assert verified.get(f"{PESANAN}?status=selesai").json()["count"] == 0

    cari = verified.get(f"{PESANAN}?q=sumber").json()
    assert cari["count"] == 1
    assert verified.get(f"{PESANAN}?q=tidak-ada").json()["count"] == 0

    halaman = verified.get(f"{PESANAN}?per_halaman=1&page=1").json()
    assert halaman["count"] == 1
