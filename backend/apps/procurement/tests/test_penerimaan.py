from apps.audit.models import AuditLog
from apps.inventory.models import Stock, StockMovement
from apps.procurement.models import GoodsReceipt

PESANAN = "/api/v1/pengadaan/pesanan/"


def _siapkan(verified, pemasok, varian, varian_b):
    resp = verified.post(
        PESANAN,
        {
            "supplier": pemasok.pk,
            "items": [
                {"varian": varian.pk, "qty": 2, "unit_cost": 50_000},
                {"varian": varian_b.pk, "qty": 3, "unit_cost": 40_000},
            ],
        },
        format="json",
    )
    assert resp.status_code == 201, resp.content
    data = resp.json()
    assert verified.post(f"{PESANAN}{data['id']}/ajukan/").status_code == 200
    item = {i["sku"]: i for i in data["items"]}
    return data, item


def _stok(varian) -> int:
    return Stock.objects.get(variant=varian).qty_on_hand


def test_penerimaan_penuh_menambah_stok_dan_ledger(verified, pemasok, varian, varian_b):
    data, item = _siapkan(verified, pemasok, varian, varian_b)

    resp = verified.post(
        f"{PESANAN}{data['id']}/terima/",
        {
            "catatan": "Barang lengkap",
            "items": [
                {"item": item["PND-A"]["id"], "qty": 2},
                {"item": item["PND-B"]["id"], "qty": 3},
            ],
        },
        format="json",
    )
    assert resp.status_code == 201, resp.content
    assert resp.json()["nomor"].startswith("GR-")

    detail = verified.get(f"{PESANAN}{data['id']}/").json()
    assert detail["status"] == "selesai"
    assert detail["jumlah_diterima"] == 5
    assert detail["nilai_diterima"] == 220_000
    assert detail["nilai_belum_diterima"] == 0
    assert detail["nilai_dibatalkan"] == 0

    assert _stok(varian) == 2
    assert _stok(varian_b) == 3
    movements = StockMovement.objects.filter(
        type=StockMovement.Type.PURCHASE_IN, ref_id=str(data["id"])
    )
    assert movements.count() == 2
    assert sum(m.qty_delta for m in movements) == 5
    assert AuditLog.objects.filter(action=AuditLog.Action.GOODS_RECEIVED).exists()


def test_penerimaan_sebagian_lalu_lengkap(verified, pemasok, varian, varian_b):
    data, item = _siapkan(verified, pemasok, varian, varian_b)

    pertama = verified.post(
        f"{PESANAN}{data['id']}/terima/",
        {"items": [{"item": item["PND-A"]["id"], "qty": 1}]},
        format="json",
    )
    assert pertama.status_code == 201
    detail = verified.get(f"{PESANAN}{data['id']}/").json()
    assert detail["status"] == "diterima_sebagian"
    assert detail["nilai_diterima"] == 50_000
    assert detail["nilai_belum_diterima"] == 170_000
    assert _stok(varian) == 1
    assert _stok(varian_b) == 0

    kedua = verified.post(
        f"{PESANAN}{data['id']}/terima/",
        {
            "items": [
                {"item": item["PND-A"]["id"], "qty": 1},
                {"item": item["PND-B"]["id"], "qty": 3},
            ]
        },
        format="json",
    )
    assert kedua.status_code == 201
    detail = verified.get(f"{PESANAN}{data['id']}/").json()
    assert detail["status"] == "selesai"
    assert detail["nilai_diterima"] == 220_000
    assert detail["nilai_belum_diterima"] == 0
    assert _stok(varian) == 2
    assert _stok(varian_b) == 3

    riwayat = verified.get(f"{PESANAN}{data['id']}/penerimaan/").json()
    assert riwayat["count"] == 2


def test_tidak_boleh_melebihi_sisa(verified, pemasok, varian, varian_b):
    data, item = _siapkan(verified, pemasok, varian, varian_b)
    sebelum = StockMovement.objects.count()

    resp = verified.post(
        f"{PESANAN}{data['id']}/terima/",
        {"items": [{"item": item["PND-A"]["id"], "qty": 3}]},
        format="json",
    )
    assert resp.status_code == 409
    assert resp.json()["code"] == "QTY_MELEBIHI_SISA"
    assert _stok(varian) == 0
    assert StockMovement.objects.count() == sebelum


def test_item_duplikat_dan_bukan_milik_pesanan(verified, pemasok, varian, varian_b):
    data, item = _siapkan(verified, pemasok, varian, varian_b)

    duplikat = verified.post(
        f"{PESANAN}{data['id']}/terima/",
        {
            "items": [
                {"item": item["PND-A"]["id"], "qty": 1},
                {"item": item["PND-A"]["id"], "qty": 1},
            ]
        },
        format="json",
    )
    assert duplikat.status_code == 400

    asing = verified.post(
        f"{PESANAN}{data['id']}/terima/",
        {"items": [{"item": 999_999, "qty": 1}]},
        format="json",
    )
    assert asing.status_code == 409
    assert asing.json()["code"] == "ITEM_TIDAK_DITEMUKAN"
    assert _stok(varian) == 0


def test_penerimaan_ditolak_sebelum_diajukan(verified, pemasok, varian):
    resp = verified.post(
        PESANAN,
        {
            "supplier": pemasok.pk,
            "items": [{"varian": varian.pk, "qty": 1, "unit_cost": 10_000}],
        },
        format="json",
    )
    data = resp.json()
    item_id = data["items"][0]["id"]

    terima = verified.post(
        f"{PESANAN}{data['id']}/terima/",
        {"items": [{"item": item_id, "qty": 1}]},
        format="json",
    )
    assert terima.status_code == 409
    assert terima.json()["code"] == "PESANAN_BELUM_DIAJUKAN"
    assert _stok(varian) == 0


def test_gagal_sebagian_tidak_menyisakan_stok_parsial(
    verified, pemasok, varian, varian_b
):
    data, item = _siapkan(verified, pemasok, varian, varian_b)

    resp = verified.post(
        f"{PESANAN}{data['id']}/terima/",
        {
            "items": [
                {"item": item["PND-A"]["id"], "qty": 2},
                {"item": item["PND-B"]["id"], "qty": 99},
            ]
        },
        format="json",
    )
    assert resp.status_code == 409
    assert _stok(varian) == 0
    assert _stok(varian_b) == 0
    assert StockMovement.objects.count() == 0
    detail = verified.get(f"{PESANAN}{data['id']}/").json()
    assert detail["status"] == "diajukan"
    assert detail["jumlah_diterima"] == 0


def _po_satu_item(verified, pemasok, varian, qty=5, unit_cost=10_000):
    resp = verified.post(
        PESANAN,
        {
            "supplier": pemasok.pk,
            "items": [{"varian": varian.pk, "qty": qty, "unit_cost": unit_cost}],
        },
        format="json",
    )
    assert resp.status_code == 201, resp.content
    data = resp.json()
    assert verified.post(f"{PESANAN}{data['id']}/ajukan/").status_code == 200
    return data, data["items"][0]


def test_tutup_sisa_po_sebagian_tanpa_ubah_histori(verified, pemasok, varian):
    data, item = _po_satu_item(verified, pemasok, varian)
    assert (
        verified.post(
            f"{PESANAN}{data['id']}/terima/",
            {"items": [{"item": item["id"], "qty": 2}]},
            format="json",
        ).status_code
        == 201
    )

    detail = verified.get(f"{PESANAN}{data['id']}/").json()
    assert detail["nilai_diterima"] == 20_000
    assert detail["nilai_belum_diterima"] == 30_000

    tutup = verified.post(f"{PESANAN}{data['id']}/tutup/")
    assert tutup.status_code == 200, tutup.content
    ditutup = tutup.json()
    assert ditutup["status"] == "ditutup"
    assert ditutup["nilai_diterima"] == 20_000
    assert ditutup["nilai_belum_diterima"] == 0
    assert ditutup["nilai_dibatalkan"] == 30_000

    # Sisa yang ditutup tidak bisa diterima lagi; histori tetap utuh.
    assert (
        verified.post(
            f"{PESANAN}{data['id']}/terima/",
            {"items": [{"item": item["id"], "qty": 1}]},
            format="json",
        ).status_code
        == 409
    )
    assert _stok(varian) == 2
    assert GoodsReceipt.objects.filter(pesanan_id=data["id"]).count() == 1
    assert (
        StockMovement.objects.filter(
            ref_type="purchase_order", ref_id=str(data["id"])
        ).count()
        == 1
    )
    assert verified.post(f"{PESANAN}{data['id']}/tutup/").status_code == 409


def test_tutup_hanya_setelah_penerimaan_sebagian(verified, pemasok, varian):
    data, item = _po_satu_item(verified, pemasok, varian, qty=1)

    # Masih draf? Di helper sudah diajukan, jadi tutup harus ditolak.
    assert verified.post(f"{PESANAN}{data['id']}/tutup/").status_code == 409

    assert (
        verified.post(
            f"{PESANAN}{data['id']}/terima/",
            {"items": [{"item": item["id"], "qty": 1}]},
            format="json",
        ).status_code
        == 201
    )
    # Sudah selesai penuh, bukan sebagian.
    assert verified.post(f"{PESANAN}{data['id']}/tutup/").status_code == 409
