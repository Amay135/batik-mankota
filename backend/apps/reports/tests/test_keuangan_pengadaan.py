import time
from datetime import date, datetime, time as jam

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.accounts.permissions import ADMIN_2FA_AT_SESSION_KEY, ADMIN_2FA_SESSION_KEY
from apps.catalog.models import Kategori, Motif, Produk, Varian
from apps.finance.models import Expense
from apps.orders.models import Pesanan
from apps.procurement.models import PurchaseOrder, PurchaseOrderItem, Supplier
from apps.procurement.selectors import nilai_pesanan

from apps.reports import selectors

PASSWORD = "rahasia-kuat-1"
KEUANGAN = "/api/v1/laporan/keuangan/"
PENGADAAN = "/api/v1/laporan/pengadaan/"
SUPPLIER = "/api/v1/laporan/supplier/"
PENGELUARAN = "/api/v1/laporan/pengeluaran/"
DARI = "2026-12-01"
SAMPAI = "2026-12-31"
_nomor = 0


@pytest.fixture
def admin(db):
    return User.objects.create_user(
        email="admin-lap7@mankota.test",
        password=PASSWORD,
        nama_lengkap="Admin",
        role=User.Role.ADMIN,
        otp_enabled=True,
        otp_secret="JBSWY3DPEHPK3PXP",
    )


@pytest.fixture
def verified(admin):
    client = APIClient()
    client.force_login(admin)
    session = client.session
    session[ADMIN_2FA_SESSION_KEY] = admin.pk
    session[ADMIN_2FA_AT_SESSION_KEY] = int(time.time())
    session.save()
    return client


@pytest.fixture
def kasir(db):
    return User.objects.create_user(
        email="kasir-lap7@mankota.test",
        password=PASSWORD,
        nama_lengkap="Kasir",
        role=User.Role.KASIR,
    )


@pytest.fixture
def pelanggan(db):
    return User.objects.create_user(
        email="pembeli-lap7@mankota.test",
        password=PASSWORD,
        nama_lengkap="Pembeli",
    )


@pytest.fixture
def bahan(db):
    kategori = Kategori.objects.create(nama="Pria", slug="pria", label_pendek="Pria")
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
    return Varian.objects.create(
        produk=produk, warna="indigo", ukuran="L", sku="LAP7-A", harga_beli=50_000
    )


def _lokal(tanggal, pukul=10):
    return timezone.make_aware(
        datetime.combine(tanggal, jam(pukul)), timezone.get_current_timezone()
    )


def _pesanan(user, status, total, dibuat):
    global _nomor
    _nomor += 1
    pesanan = Pesanan.objects.create(
        nomor=f"MK-LAP7-{_nomor:04d}",
        user=user,
        status=status,
        nama_lengkap="Pembeli",
        whatsapp="081234567890",
        email=user.email,
        alamat="Jl. Uji 1",
        provinsi="Jawa Tengah",
        kota="Surakarta",
        kecamatan="Laweyan",
        kode_pos="57148",
        subtotal=total,
        ongkir=0,
        total=total,
        metode_bayar=Pesanan.Metode.TRANSFER,
        batas_bayar=timezone.now(),
    )
    Pesanan.objects.filter(pk=pesanan.pk).update(dibuat=dibuat)
    return pesanan


def _po(
    admin,
    supplier,
    total,
    status,
    tanggal,
    qty=1,
    diterima=0,
    varian=None,
    unit_cost=10_000,
):
    po = PurchaseOrder.objects.create(
        supplier=supplier,
        total=total,
        status=status,
        tanggal=tanggal,
        dibuat_oleh=admin,
    )
    if varian is not None:
        PurchaseOrderItem.objects.create(
            pesanan=po,
            varian=varian,
            qty=qty,
            qty_diterima=diterima,
            unit_cost=unit_cost,
        )
    return po


def _pengeluaran(admin, nominal, status, tanggal):
    return Expense.objects.create(
        tanggal=tanggal,
        kategori=Expense.Kategori.OPERASIONAL,
        deskripsi="Operasional",
        nominal=nominal,
        metode=Expense.Metode.TUNAI,
        status=status,
        dibuat_oleh=admin,
    )


def test_ringkasan_keuangan_hanya_sumber_aktual(verified, admin, pelanggan, bahan):
    _pesanan(pelanggan, Pesanan.Status.DIBAYAR, 100_000, _lokal(date(2026, 12, 5)))
    _pesanan(pelanggan, Pesanan.Status.SELESAI, 50_000, _lokal(date(2026, 12, 6)))
    _pesanan(pelanggan, Pesanan.Status.MENUNGGU, 75_000, _lokal(date(2026, 12, 7)))
    _pesanan(pelanggan, Pesanan.Status.BATAL, 30_000, _lokal(date(2026, 12, 8)))

    supplier = Supplier.objects.create(nama="Sumber")
    # PO 100.000 diterima 50.000; PO 100.000 diterima penuh.
    _po(
        admin,
        supplier,
        100_000,
        PurchaseOrder.Status.SUBMITTED,
        date(2026, 12, 5),
        2,
        1,
        bahan,
        unit_cost=50_000,
    )
    _po(
        admin,
        supplier,
        100_000,
        PurchaseOrder.Status.COMPLETED,
        date(2026, 12, 6),
        1,
        1,
        bahan,
        unit_cost=100_000,
    )
    _po(admin, supplier, 999_000, PurchaseOrder.Status.DRAFT, date(2026, 12, 7))
    _po(admin, supplier, 999_000, PurchaseOrder.Status.CANCELLED, date(2026, 12, 8))

    _pengeluaran(admin, 30_000, Expense.Status.CONFIRMED, date(2026, 12, 9))
    _pengeluaran(admin, 999_000, Expense.Status.DRAFT, date(2026, 12, 10))

    data = verified.get(
        f"{KEUANGAN}?periode=custom&dari={DARI}&sampai={SAMPAI}&pecahan=harian"
    ).json()

    assert data["penjualan"] == 150_000
    assert data["nilai_po"] == 200_000
    assert data["pembelian_diterima"] == 150_000
    assert data["pembelian_belum_diterima"] == 50_000
    assert data["pembelian_dibatalkan"] == 0
    assert data["pengeluaran_operasional"] == 30_000
    assert data["pemasukan_tercatat"] == 150_000
    assert data["pengeluaran_tercatat"] == 30_000
    # Contoh ini tidak membuat ItemPesanan, sehingga omzet produk dan HPP 0.
    assert data["omzet_produk"] == 0
    assert data["total_hpp"] == 0
    assert data["laba_kotor"] == 0
    assert data["margin_persen"] is None
    assert data["hpp_lengkap"] is True
    assert data["arus_kas"] is None
    assert any("Laba kotor" in c for c in data["catatan"])
    assert sum(b["penjualan"] for b in data["grafik"]) == 150_000
    assert sum(b["nilai_po"] for b in data["grafik"]) == 200_000
    assert sum(b["pembelian_diterima"] for b in data["grafik"]) == 150_000
    assert sum(b["pembelian_belum_diterima"] for b in data["grafik"]) == 50_000
    assert sum(b["pengeluaran"] for b in data["grafik"]) == 30_000
    # Draf dan batal tidak ikut terhitung di mana pun.
    assert all(b["nilai_po"] != 999_000 for b in data["grafik"])
    assert all(b["pengeluaran"] != 999_000 for b in data["grafik"])


def test_ringkasan_keuangan_periode_dan_pecahan(verified, admin, pelanggan, bahan):
    _pesanan(pelanggan, Pesanan.Status.DIBAYAR, 10_000, _lokal(date(2026, 11, 30)))
    _pesanan(pelanggan, Pesanan.Status.DIBAYAR, 20_000, _lokal(date(2026, 12, 2)))
    supplier = Supplier.objects.create(nama="Sumber")
    _po(
        admin,
        supplier,
        5_000,
        PurchaseOrder.Status.COMPLETED,
        date(2026, 12, 20),
        1,
        1,
        bahan,
        unit_cost=5_000,
    )
    _pengeluaran(admin, 7_000, Expense.Status.CONFIRMED, date(2026, 11, 30))

    custom = verified.get(
        f"{KEUANGAN}?periode=custom&dari={DARI}&sampai={SAMPAI}&pecahan=bulanan"
    ).json()
    assert custom["penjualan"] == 20_000
    assert custom["nilai_po"] == 5_000
    assert custom["pembelian_diterima"] == 5_000
    assert custom["pembelian_belum_diterima"] == 0
    assert custom["pengeluaran_operasional"] == 0
    assert [b["tanggal"] for b in custom["grafik"]] == ["2026-12-01"]

    mingguan = verified.get(
        f"{KEUANGAN}?periode=custom&dari={DARI}&sampai={SAMPAI}&pecahan=mingguan"
    ).json()
    # 1 Desember 2026 jatuh pada Selasa -> bucket Senin 30 November?
    # Rentang dimulai 1 Desember, jadi bucket pertama tetap 30 November.
    assert mingguan["grafik"][0]["tanggal"] == "2026-11-30"

    tahunan = verified.get(
        f"{KEUANGAN}?periode=custom&dari={DARI}&sampai={SAMPAI}&pecahan=tahunan"
    ).json()
    assert [b["tanggal"] for b in tahunan["grafik"]] == ["2026-01-01"]
    assert tahunan["penjualan"] == 20_000

    assert (
        verified.get(
            f"{KEUANGAN}?periode=custom&dari={SAMPAI}&sampai={DARI}"
        ).status_code
        == 400
    )
    assert verified.get(f"{KEUANGAN}?pecahan=tidak-ada").status_code == 400


def test_laporan_pengadaan_dan_supplier(verified, admin, bahan):
    supplier_a = Supplier.objects.create(nama="Alpha", kontak="Ani")
    supplier_b = Supplier.objects.create(nama="Beta")
    _po(
        admin,
        supplier_a,
        30_000,
        PurchaseOrder.Status.COMPLETED,
        date(2026, 12, 2),
        3,
        3,
        bahan,
        unit_cost=10_000,
    )
    _po(
        admin,
        supplier_a,
        20_000,
        PurchaseOrder.Status.SUBMITTED,
        date(2026, 12, 5),
        2,
        0,
        bahan,
        unit_cost=10_000,
    )
    _po(admin, supplier_b, 999_000, PurchaseOrder.Status.DRAFT, date(2026, 12, 6))
    _po(admin, supplier_b, 999_000, PurchaseOrder.Status.CANCELLED, date(2026, 12, 7))

    pengadaan = verified.get(
        f"{PENGADAAN}?periode=custom&dari={DARI}&sampai={SAMPAI}"
    ).json()
    assert pengadaan["count"] == 4
    baris = {
        b["supplier_nama"]: b for b in pengadaan["results"] if b["total"] == 30_000
    }
    assert baris["Alpha"]["jumlah_item"] == 3
    assert baris["Alpha"]["jumlah_diterima"] == 3
    assert baris["Alpha"]["nilai_diterima"] == 30_000
    assert baris["Alpha"]["nilai_belum_diterima"] == 0

    sebagian = next(b for b in pengadaan["results"] if b["status"] == "diajukan")
    assert sebagian["nilai_diterima"] == 0
    assert sebagian["nilai_belum_diterima"] == 20_000

    hanya_selesai = verified.get(
        f"{PENGADAAN}?periode=custom&dari={DARI}&sampai={SAMPAI}&status=selesai"
    ).json()
    assert hanya_selesai["count"] == 1
    assert hanya_selesai["results"][0]["total"] == 30_000

    supplier = verified.get(
        f"{SUPPLIER}?periode=custom&dari={DARI}&sampai={SAMPAI}"
    ).json()
    per_nama = {s["nama"]: s for s in supplier["results"]}
    assert per_nama["Alpha"]["jumlah_transaksi"] == 2
    assert per_nama["Alpha"]["total_pembelian"] == 50_000
    assert per_nama["Alpha"]["terakhir_pembelian"] == "2026-12-05"
    # Draf dan batal tidak dihitung sebagai pembelian.
    assert per_nama["Beta"]["jumlah_transaksi"] == 0
    assert per_nama["Beta"]["total_pembelian"] == 0

    cari = verified.get(
        f"{SUPPLIER}?periode=custom&dari={DARI}&sampai={SAMPAI}&q=alpha"
    ).json()
    assert [s["nama"] for s in cari["results"]] == ["Alpha"]


def test_laporan_pengeluaran_hanya_terkonfirmasi(verified, admin):
    _pengeluaran(admin, 30_000, Expense.Status.CONFIRMED, date(2026, 12, 9))
    _pengeluaran(admin, 999_000, Expense.Status.DRAFT, date(2026, 12, 10))

    data = verified.get(
        f"{PENGELUARAN}?periode=custom&dari={DARI}&sampai={SAMPAI}"
    ).json()
    assert data["count"] == 1
    assert data["ringkasan"]["total_nominal"] == 30_000
    assert data["results"][0]["nominal"] == 30_000

    kategori = verified.get(
        f"{PENGELUARAN}?periode=custom&dari={DARI}&sampai={SAMPAI}&kategori=internet"
    ).json()
    assert kategori["count"] == 0


def test_ekspor_csv_tahap_tujuh(verified, admin, pelanggan, bahan):
    supplier = Supplier.objects.create(nama="Sumber")
    _po(
        admin,
        supplier,
        10_000,
        PurchaseOrder.Status.COMPLETED,
        date(2026, 12, 2),
        1,
        1,
        bahan,
        unit_cost=10_000,
    )
    _pesanan(pelanggan, Pesanan.Status.DIBAYAR, 20_000, _lokal(date(2026, 12, 3)))
    _pengeluaran(admin, 7_000, Expense.Status.CONFIRMED, date(2026, 12, 4))
    q = f"periode=custom&dari={DARI}&sampai={SAMPAI}"

    for nama, isi in (
        ("pengadaan", "Nilai Diterima"),
        ("supplier", "Sumber"),
        ("pengeluaran", "Operasional"),
        ("keuangan", "Nilai PO"),
    ):
        resp = verified.get(f"/api/v1/laporan/{nama}/ekspor/?{q}")
        assert resp.status_code == 200, nama
        assert resp["Content-Type"].startswith("text/csv")
        assert isi in resp.content.decode("utf-8-sig"), nama


def test_laporan_keuangan_tidak_menghitung_ganda(admin, pelanggan, bahan):
    """Fungsi selector langsung: pemasukan dan pengeluaran tetap terpisah."""
    supplier = Supplier.objects.create(nama="Sumber")
    _po(
        admin,
        supplier,
        40_000,
        PurchaseOrder.Status.SUBMITTED,
        date(2026, 12, 5),
        1,
        0,
        bahan,
        unit_cost=40_000,
    )
    _pengeluaran(admin, 10_000, Expense.Status.CONFIRMED, date(2026, 12, 5))
    _pesanan(pelanggan, Pesanan.Status.DIBAYAR, 25_000, _lokal(date(2026, 12, 5)))

    data = selectors.ringkasan_keuangan(
        periode="custom", dari=date(2026, 12, 1), sampai=date(2026, 12, 31)
    )
    assert data["penjualan"] == 25_000
    assert data["nilai_po"] == 40_000
    assert data["pembelian_diterima"] == 0
    assert data["pembelian_belum_diterima"] == 40_000
    assert data["pengeluaran_operasional"] == 10_000
    assert data["pengeluaran_tercatat"] == 10_000
    assert data["penjualan"] != data["nilai_po"] + data["pengeluaran_operasional"]


def test_nilai_po_diterima_dan_sisa_dibatalkan(admin, bahan):
    """Contoh audit: 10 x 50.000, diterima 7, sisa 3 ditutup."""
    supplier = Supplier.objects.create(nama="Sumber")
    po = _po(
        admin,
        supplier,
        500_000,
        PurchaseOrder.Status.PARTIAL,
        date(2026, 12, 5),
        10,
        7,
        bahan,
        unit_cost=50_000,
    )

    data = selectors.ringkasan_keuangan(
        periode="custom", dari=date(2026, 12, 1), sampai=date(2026, 12, 31)
    )
    assert data["nilai_po"] == 500_000
    assert data["pembelian_diterima"] == 350_000
    assert data["pembelian_belum_diterima"] == 150_000
    assert data["pembelian_dibatalkan"] == 0

    po.status = PurchaseOrder.Status.CLOSED
    po.save(update_fields=["status"])

    ditutup = selectors.ringkasan_keuangan(
        periode="custom", dari=date(2026, 12, 1), sampai=date(2026, 12, 31)
    )
    assert ditutup["nilai_po"] == 500_000
    assert ditutup["pembelian_diterima"] == 350_000
    assert ditutup["pembelian_belum_diterima"] == 0
    assert ditutup["pembelian_dibatalkan"] == 150_000


def test_po_dibatalkan_tidak_menjadi_pembelian(admin, bahan):
    supplier = Supplier.objects.create(nama="Sumber")
    po = _po(
        admin,
        supplier,
        100_000,
        PurchaseOrder.Status.CANCELLED,
        date(2026, 12, 5),
        10,
        0,
        bahan,
        unit_cost=10_000,
    )

    assert nilai_pesanan(po) == {
        "nilai_po": 100_000,
        "nilai_diterima": 0,
        "nilai_belum_diterima": 0,
        "nilai_dibatalkan": 100_000,
    }
    data = selectors.ringkasan_keuangan(
        periode="custom", dari=date(2026, 12, 1), sampai=date(2026, 12, 31)
    )
    assert data["nilai_po"] == 0
    assert data["pembelian_diterima"] == 0
    assert data["pembelian_dibatalkan"] == 0


def test_laporan_tahap_tujuh_hanya_admin(verified, kasir):
    assert verified.get(KEUANGAN).status_code == 200
    lain = APIClient()
    lain.force_login(kasir)
    for url in (KEUANGAN, PENGADAAN, SUPPLIER, PENGELUARAN):
        assert lain.get(url).status_code == 403, url
        assert APIClient().get(url).status_code == 401, url
