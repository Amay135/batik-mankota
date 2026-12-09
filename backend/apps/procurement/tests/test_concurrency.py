import threading
from concurrent.futures import ThreadPoolExecutor

import pytest
from django.db import close_old_connections, connection

from apps.inventory.models import Stock, StockMovement
from apps.procurement.models import GoodsReceipt, GoodsReceiptItem, PurchaseOrder
from apps.procurement.services import (
    PengadaanError,
    ajukan_pesanan,
    buat_pesanan,
    terima_barang,
)


@pytest.fixture(autouse=True)
def _wajib_postgresql():
    if connection.vendor != "postgresql":
        pytest.skip("Tes konkurensi wajib PostgreSQL")


def _siapkan(admin, pemasok, varian, qty=10):
    pesanan = buat_pesanan(
        supplier=pemasok,
        tanggal=None,
        items=[(varian.pk, qty, 50_000)],
        catatan="",
        actor=admin,
    )
    ajukan_pesanan(pesanan.pk, actor=admin)
    return pesanan, pesanan.items.get()


@pytest.mark.django_db(transaction=True)
def test_dua_penerimaan_bersamaan_tidak_melebihi_sisa(admin, pemasok, varian):
    pesanan, item = _siapkan(admin, pemasok, varian, qty=10)
    barrier = threading.Barrier(2)

    def terima(_):
        close_old_connections()
        try:
            barrier.wait(timeout=30)
            terima_barang(pesanan.pk, [(item.pk, 6)], actor=admin)
            return True
        except PengadaanError:
            return False
        finally:
            connection.close()

    with ThreadPoolExecutor(max_workers=2) as executor:
        hasil = list(executor.map(terima, range(2)))

    assert sum(hasil) == 1
    pesanan.refresh_from_db()
    item.refresh_from_db()
    assert item.qty_diterima == 6
    assert pesanan.status == PurchaseOrder.Status.PARTIAL
    assert GoodsReceipt.objects.filter(pesanan=pesanan).count() == 1
    assert GoodsReceiptItem.objects.filter(item=item).count() == 1
    assert Stock.objects.get(variant=varian).qty_on_hand == 6

    gerak = StockMovement.objects.filter(
        ref_type="purchase_order", ref_id=str(pesanan.pk)
    )
    assert gerak.count() == 1
    assert sum(m.qty_delta for m in gerak) == 6


@pytest.mark.django_db(transaction=True)
def test_dua_penerimaan_bersamaan_masing_masing_lima(admin, pemasok, varian):
    pesanan, item = _siapkan(admin, pemasok, varian, qty=10)
    barrier = threading.Barrier(2)

    def terima(_):
        close_old_connections()
        try:
            barrier.wait(timeout=30)
            terima_barang(pesanan.pk, [(item.pk, 5)], actor=admin)
            return True
        except PengadaanError:
            return False
        finally:
            connection.close()

    with ThreadPoolExecutor(max_workers=2) as executor:
        hasil = list(executor.map(terima, range(2)))

    assert sum(hasil) == 2
    pesanan.refresh_from_db()
    item.refresh_from_db()
    assert item.qty_diterima == 10
    assert pesanan.status == PurchaseOrder.Status.COMPLETED
    assert GoodsReceipt.objects.filter(pesanan=pesanan).count() == 2
    assert GoodsReceiptItem.objects.filter(item=item).count() == 2
    assert Stock.objects.get(variant=varian).qty_on_hand == 10

    gerak = StockMovement.objects.filter(
        ref_type="purchase_order", ref_id=str(pesanan.pk)
    )
    assert gerak.count() == 2
    assert sum(m.qty_delta for m in gerak) == 10
