"""Ekspor laporan CSV/Excel/PDF: format valid, filter, konsistensi angka, izin, data kosong."""

import io
import time
import zipfile
from datetime import datetime, timezone as dt_timezone
from xml.etree import ElementTree

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.accounts.permissions import ADMIN_2FA_AT_SESSION_KEY, ADMIN_2FA_SESSION_KEY
from apps.catalog.models import Kategori, Produk, Varian
from apps.inventory.services import add_stock
from apps.orders.models import ItemPesanan, Pesanan
from apps.pos.models import CashShift, Employee

PASSWORD = "rahasia-kuat-1"
BASE = "/api/v1/laporan/"


@pytest.fixture
def admin(db):
    return User.objects.create_user(
        email="admin-ekspor@mankota.test",
        password=PASSWORD,
        nama_lengkap="Admin",
        role=User.Role.ADMIN,
        otp_enabled=True,
        otp_secret="JBSWY3DPEHPK3PXP",
    )


@pytest.fixture
def kasir_user(db):
    return User.objects.create_user(
        email="kasir-ekspor@mankota.test", password=PASSWORD, role=User.Role.KASIR
    )


@pytest.fixture
def user(db):
    return User.objects.create_user(
        email="user-ekspor@mankota.test", password=PASSWORD, role=User.Role.USER
    )


@pytest.fixture
def verified(admin):
    client = APIClient()
    client.force_login(admin)
    sesi = client.session
    sesi[ADMIN_2FA_SESSION_KEY] = admin.pk
    sesi[ADMIN_2FA_AT_SESSION_KEY] = int(time.time())
    sesi.save()
    return client


@pytest.fixture
def varian(db):
    kategori = Kategori.objects.create(nama="Pria", slug="pria", label_pendek="Pria")
    produk = Produk.objects.create(
        nama="Kemeja Parang",
        slug="kemeja-parang",
        kategori=kategori,
        bentuk="kemeja",
        warna_utama="indigo",
        harga=50_000,
    )
    v = Varian.objects.create(
        produk=produk, warna="indigo", ukuran="L", sku="EKSPOR-L", harga_beli=20_000
    )
    add_stock(v.pk, 20)
    return v


def _item(pesanan, varian, harga, unit_cost, jumlah):
    ItemPesanan.objects.create(
        pesanan=pesanan,
        varian=varian,
        nama=varian.produk.nama,
        slug=varian.produk.slug,
        motif="",
        bentuk=varian.produk.bentuk,
        warna=varian.warna,
        ukuran=varian.ukuran,
        sku=varian.sku,
        harga=harga,
        unit_cost=unit_cost,
        jumlah=jumlah,
    )


@pytest.fixture
def data_penjualan(db, user, kasir_user, varian, admin):
    online = Pesanan.objects.create(
        nomor="MK-EKSPOR-ONLINE",
        channel=Pesanan.Channel.ONLINE,
        user=user,
        nama_lengkap="Rina",
        status=Pesanan.Status.DIBAYAR,
        metode_bayar=Pesanan.Metode.QRIS,
        subtotal=100_000,
        total=100_000,
        dibayar_pada=timezone.now(),
    )
    _item(online, varian, 50_000, 20_000, 2)

    karyawan = Employee.objects.create(name="Dewi")
    shift = CashShift.objects.create(
        employee=karyawan,
        holder_name="Dewi",
        opening_cash=200_000,
        counted_cash=260_000,
        is_open=False,
        opened_at=timezone.now(),
        closed_at=timezone.now(),
        opened_by=admin,
        closed_by=admin,
    )
    pos = Pesanan.objects.create(
        nomor="POS-EKSPOR-TUNAI",
        channel=Pesanan.Channel.POS,
        kasir=kasir_user,
        shift=shift,
        status=Pesanan.Status.DIBAYAR,
        metode_bayar=Pesanan.Metode.TUNAI,
        cash_received=70_000,
        subtotal=60_000,
        total=60_000,
        dibayar_pada=timezone.now(),
    )
    _item(pos, varian, 30_000, 10_000, 2)
    return {"online": online, "pos": pos, "shift": shift}


def _xlsx_sheet(content: bytes) -> str:
    with zipfile.ZipFile(io.BytesIO(content)) as z:
        nama = set(z.namelist())
        assert {
            "[Content_Types].xml",
            "_rels/.rels",
            "xl/workbook.xml",
            "xl/_rels/workbook.xml.rels",
            "xl/worksheets/sheet1.xml",
        } <= nama
        xml = z.read("xl/worksheets/sheet1.xml")
        # XML harus well-formed.
        ElementTree.fromstring(xml)
        return xml.decode("utf-8")


def test_ekspor_xlsx_pdf_dan_csv_penjualan_gabungan(verified, data_penjualan):
    url = f"{BASE}penjualan-gabungan/ekspor/?periode=30-hari"
    xlsx = verified.get(f"{url}&format=xlsx")
    assert xlsx.status_code == 200
    assert (
        xlsx["Content-Type"]
        == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    assert "laporan-penjualan-gabungan-" in xlsx["Content-Disposition"]
    assert ".xlsx" in xlsx["Content-Disposition"]
    sheet = _xlsx_sheet(xlsx.content)
    assert "Toko" in sheet and "Batik Mankota" in sheet
    assert "Periode" in sheet and "Dibuat" in sheet
    assert "MK-EKSPOR-ONLINE" in sheet and "POS-EKSPOR-TUNAI" in sheet
    assert "Total HPP" in sheet and "Laba kotor" in sheet

    pdf = verified.get(f"{url}&format=pdf")
    assert pdf.status_code == 200
    assert pdf["Content-Type"] == "application/pdf"
    assert pdf.content.startswith(b"%PDF-")
    assert ".pdf" in pdf["Content-Disposition"]
    assert len(pdf.content) > 1000

    csv_resp = verified.get(url)
    assert csv_resp.status_code == 200
    assert csv_resp["Content-Type"].startswith("text/csv")
    isi = csv_resp.content.decode("utf-8-sig")
    assert "Toko,Batik Mankota" in isi
    assert "MK-EKSPOR-ONLINE" in isi and "POS-EKSPOR-TUNAI" in isi

    assert verified.get(f"{url}&format=excel").status_code == 200
    assert verified.get(f"{url}&format=xml").status_code == 400


def test_penjualan_gabungan_hpp_laba_dan_metode_konsisten(verified, data_penjualan):
    resp = verified.get(f"{BASE}penjualan-gabungan/ekspor/?periode=30-hari&format=csv")
    isi = resp.content.decode("utf-8-sig")
    # Omzet produk 100.000 + 60.000; HPP 40.000 + 20.000; laba kotor 100.000.
    assert "Omzet produk,Rp160.000" in isi
    assert "Total HPP,Rp60.000" in isi
    assert "Laba kotor,Rp100.000" in isi
    assert "Metode Tunai POS (1 trx berhasil),Rp60.000" in isi
    assert "Metode Online (Midtrans) (1 trx berhasil),Rp100.000" in isi
    # Kanal tidak tertukar: baris online berlabel Online, baris POS berlabel Kasir.
    baris_online = next(b for b in isi.splitlines() if b.startswith("MK-EKSPOR-ONLINE"))
    baris_pos = next(b for b in isi.splitlines() if b.startswith("POS-EKSPOR-TUNAI"))
    assert "Online" in baris_online and "POS" not in baris_online
    assert "Kasir" in baris_pos and "Online" not in baris_pos


def test_filter_periode_diterapkan_pada_ekspor(verified, data_penjualan):
    lama = Pesanan.objects.create(
        nomor="MK-LAMA-SEKALI",
        channel=Pesanan.Channel.ONLINE,
        user=data_penjualan["online"].user,
        status=Pesanan.Status.DIBAYAR,
        subtotal=10_000,
        total=10_000,
        dibayar_pada=timezone.now(),
    )
    Pesanan.objects.filter(pk=lama.pk).update(
        dibuat=datetime(2025, 1, 5, 3, 0, tzinfo=dt_timezone.utc)
    )
    default = verified.get(
        f"{BASE}penjualan-gabungan/ekspor/?periode=30-hari&format=csv"
    ).content.decode("utf-8-sig")
    assert "MK-LAMA-SEKALI" not in default
    assert "MK-EKSPOR-ONLINE" in default

    custom = verified.get(
        f"{BASE}penjualan-gabungan/ekspor/?periode=custom&dari=2025-01-01&sampai=2025-01-31&format=csv"
    ).content.decode("utf-8-sig")
    assert "MK-LAMA-SEKALI" in custom
    assert "MK-EKSPOR-ONLINE" not in custom
    assert "01-01-2025 s.d. 31-01-2025" in custom


def test_rekonsiliasi_shift_konsisten_dan_online_tidak_masuk(verified, data_penjualan):
    resp = verified.get(f"{BASE}shift/ekspor/?periode=30-hari&format=csv")
    assert resp.status_code == 200
    isi = resp.content.decode("utf-8-sig")
    assert "Dewi" in isi
    assert (
        "POS-EKSPOR-TUNAI" not in isi
    )  # ekspor shift hanya rekap kas, bukan daftar transaksi
    assert "MK-EKSPOR-ONLINE" not in isi
    # Kas seharusnya = 200.000 + 60.000 - 0 = 260.000; aktual 260.000; selisih 0.
    assert "Penjualan tunai,Rp60.000" in isi
    assert "Total penjualan POS,Rp60.000" in isi
    assert "Kas Seharusnya" in isi and "260000" in isi


def test_ekspor_semua_laporan_menghasilkan_format_valid(verified, data_penjualan):
    urls = {
        "penjualan": "periode=30-hari",
        "penjualan-gabungan": "periode=30-hari",
        "produk-terlaris": "periode=30-hari",
        "nilai-stok": "",
        "stok-menipis": "",
        "pengadaan": "periode=30-hari",
        "supplier": "periode=30-hari",
        "pengeluaran": "periode=30-hari",
        "keuangan": "periode=30-hari",
        "shift": "periode=30-hari",
        "absensi": "dari=2026-01-01&sampai=2026-01-31",
    }
    for nama, q in urls.items():
        for fmt, tipe, awalan in (
            ("csv", "text/csv", b""),
            ("xlsx", "application/vnd.openxml", b"PK"),
            ("pdf", "application/pdf", b"%PDF-"),
        ):
            url = f"{BASE}{nama}/ekspor/?{q}&format={fmt}"
            r = verified.get(url)
            assert r.status_code == 200, (nama, fmt, r.content[:200])
            assert tipe in r["Content-Type"], (nama, fmt)
            if awalan:
                assert r.content.startswith(awalan), (nama, fmt)


def test_dataset_kosong_tetap_menghasilkan_berkas_valid(verified):
    for fmt in ("csv", "xlsx", "pdf"):
        r = verified.get(
            f"{BASE}penjualan-gabungan/ekspor/?periode=30-hari&format={fmt}"
        )
        assert r.status_code == 200
        assert len(r.content) > 0
    pdf = verified.get(f"{BASE}penjualan-gabungan/ekspor/?periode=30-hari&format=pdf")
    assert pdf.content.startswith(b"%PDF-")
    _xlsx_sheet(
        verified.get(
            f"{BASE}penjualan-gabungan/ekspor/?periode=30-hari&format=xlsx"
        ).content
    )


def test_izin_ekspor_admin_2fa_dan_format_tidak_dikenal(admin, kasir_user, user):
    url = f"{BASE}penjualan-gabungan/ekspor/?periode=30-hari"
    assert APIClient().get(url).status_code == 401

    tanpa_2fa = APIClient()
    tanpa_2fa.force_login(admin)
    assert tanpa_2fa.get(url).status_code == 403
    for akun in (kasir_user, user):
        klien = APIClient()
        klien.force_login(akun)
        assert klien.get(url).status_code == 403

    verified = APIClient()
    verified.force_login(admin)
    sesi = verified.session
    sesi[ADMIN_2FA_SESSION_KEY] = admin.pk
    sesi[ADMIN_2FA_AT_SESSION_KEY] = int(time.time())
    sesi.save()
    assert verified.get(f"{BASE}tidak-ada/ekspor/").status_code == 404
    assert verified.get(f"{url}&format=docx").status_code == 400
