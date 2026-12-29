"""Laporan gabungan POS + online, HPP/laba kotor, metode pembayaran, rekonsiliasi shift."""

import time
from datetime import datetime, time as jam, timedelta
from decimal import Decimal

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.accounts.permissions import ADMIN_2FA_AT_SESSION_KEY, ADMIN_2FA_SESSION_KEY
from apps.catalog.models import Kategori, Motif, Produk, Varian
from apps.orders.models import ItemPesanan, Pesanan
from apps.pos.models import CashExpense, CashShift, Employee

PASSWORD = "rahasia-kuat-1"
GABUNGAN = "/api/v1/laporan/penjualan-gabungan/"
SHIFT = "/api/v1/laporan/shift/"
KEUANGAN = "/api/v1/laporan/keuangan/"
HARI = timezone.localdate()
DARI = (HARI - timedelta(days=2)).isoformat()
SAMPAI = HARI.isoformat()
Q = f"periode=custom&dari={DARI}&sampai={SAMPAI}"
_nomor = 0


@pytest.fixture
def admin(db):
    return User.objects.create_user(
        email="admin-t4@mankota.test",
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
        email="kasir-t4@mankota.test",
        password=PASSWORD,
        nama_lengkap="Sari",
        role=User.Role.KASIR,
    )


@pytest.fixture
def pelanggan(db):
    return User.objects.create_user(
        email="pembeli-t4@mankota.test", password=PASSWORD, nama_lengkap="Pembeli"
    )


@pytest.fixture
def varian(db):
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
        harga=50_000,
    )
    return Varian.objects.create(
        produk=produk, warna="indigo", ukuran="L", sku="T4-A", harga_beli=20_000
    )


@pytest.fixture
def karyawan(db):
    return Employee.objects.create(name="Sari")


@pytest.fixture
def shift(db, karyawan, kasir):
    return CashShift.objects.create(
        employee=karyawan, holder_name="Sari", opening_cash=500_000, opened_by=kasir
    )


def _lokal(hari, pukul=10, menit=0):
    return timezone.make_aware(
        datetime.combine(hari, jam(pukul, menit)), timezone.get_current_timezone()
    )


def _items(pesanan, items):
    for varian, jumlah, harga, unit_cost in items:
        ItemPesanan.objects.create(
            pesanan=pesanan,
            varian=varian,
            nama=varian.produk.nama,
            slug=varian.produk.slug,
            motif=varian.produk.motif.slug if varian.produk.motif else "",
            bentuk=varian.produk.bentuk,
            warna=varian.warna,
            ukuran=varian.ukuran,
            sku=varian.sku,
            harga=harga,
            unit_cost=unit_cost,
            jumlah=jumlah,
        )


def _online(
    pelanggan,
    *,
    status,
    items=(),
    ongkir=0,
    promo_ongkir=0,
    diskon=0,
    metode=Pesanan.Metode.QRIS,
    dibuat=None,
    nomor=None,
):
    global _nomor
    _nomor += 1
    subtotal = sum(harga * jumlah for _, jumlah, harga, _ in items)
    total = subtotal + ongkir - promo_ongkir - diskon
    pesanan = Pesanan.objects.create(
        nomor=nomor or f"MK-T4-{_nomor:04d}",
        channel=Pesanan.Channel.ONLINE,
        user=pelanggan,
        status=status,
        nama_lengkap="Pembeli",
        whatsapp="081234567890",
        email=pelanggan.email,
        subtotal=subtotal,
        ongkir=ongkir,
        promo_ongkir=promo_ongkir,
        diskon=diskon,
        total=total,
        metode_bayar=metode,
        batas_bayar=timezone.now(),
        dibayar_pada=timezone.now() if status in (Pesanan.Status.DIBAYAR,) else None,
    )
    _items(pesanan, items)
    if dibuat is not None:
        Pesanan.objects.filter(pk=pesanan.pk).update(dibuat=dibuat)
    return pesanan


def _pos(
    kasir,
    shift,
    *,
    status=Pesanan.Status.DIBAYAR,
    items=(),
    metode=Pesanan.Metode.TUNAI,
    cash_received=None,
    dibuat=None,
    nomor=None,
):
    global _nomor
    _nomor += 1
    subtotal = sum(harga * jumlah for _, jumlah, harga, _ in items)
    if metode == Pesanan.Metode.TUNAI and cash_received is None:
        cash_received = subtotal
    pesanan = Pesanan.objects.create(
        nomor=nomor or f"POS-T4-{_nomor:04d}",
        channel=Pesanan.Channel.POS,
        kasir=kasir,
        shift=shift,
        status=status,
        metode_bayar=metode,
        cash_received=cash_received,
        subtotal=subtotal,
        ongkir=0,
        diskon=0,
        total=subtotal,
        dibayar_pada=timezone.now() if status == Pesanan.Status.DIBAYAR else None,
    )
    _items(pesanan, items)
    if dibuat is not None:
        Pesanan.objects.filter(pk=pesanan.pk).update(dibuat=dibuat)
    return pesanan


def test_gabungan_pos_online_omzet_filter_dan_paginasi(
    verified, kasir, pelanggan, shift, varian
):
    waktu = _lokal(HARI - timedelta(days=1), 10)
    _pos(
        kasir,
        shift,
        items=[(varian, 2, 50_000, 20_000)],
        dibuat=waktu,
        nomor="POS-TUNAI",
    )
    _pos(
        kasir,
        shift,
        metode=Pesanan.Metode.QRIS,
        items=[(varian, 1, 60_000, 30_000)],
        dibuat=waktu,
        nomor="POS-QRIS",
    )
    _online(
        pelanggan,
        status=Pesanan.Status.DIBAYAR,
        items=[(varian, 1, 80_000, 40_000)],
        ongkir=10_000,
        diskon=5_000,
        dibuat=waktu,
        nomor="MK-LUNAS",
    )
    _online(
        pelanggan,
        status=Pesanan.Status.MENUNGGU,
        items=[(varian, 1, 90_000, 0)],
        dibuat=waktu,
        nomor="MK-MENUNGGU",
    )
    _online(
        pelanggan,
        status=Pesanan.Status.BATAL,
        items=[(varian, 1, 70_000, 10_000)],
        dibuat=waktu,
        nomor="MK-BATAL",
    )
    _online(
        pelanggan,
        status=Pesanan.Status.DIBAYAR,
        items=[(varian, 1, 55_000, 5_000)],
        dibuat=_lokal(HARI - timedelta(days=5), 10),
        nomor="MK-LUAR",
    )

    data = verified.get(f"{GABUNGAN}?{Q}").json()
    r = data["ringkasan"]
    assert r["total_transaksi"] == 5
    assert r["jumlah_transaksi_pos"] == 2
    assert r["jumlah_transaksi_online"] == 3
    assert r["omzet"] == 245_000
    assert r["omzet_pos"] == 160_000
    assert r["omzet_online"] == 85_000
    assert r["jumlah_belum_dibayar"] == 1
    assert r["jumlah_dibatalkan"] == 1
    assert r["total_item"] == 4
    assert r["omzet_produk"] == 240_000
    assert r["total_diskon"] == 5_000
    assert r["total_ongkir"] == 10_000
    assert r["total_promo_ongkir"] == 0
    assert r["ongkir_bersih"] == 10_000
    # Omzet transaksi = omzet produk + ongkir - promo - diskon (tidak dihitung ganda).
    assert r["omzet"] == r["omzet_produk"] + r["ongkir_bersih"] - r["total_diskon"]
    assert r["total_hpp"] == 110_000
    assert r["laba_kotor"] == 130_000
    assert r["margin_persen"] == "54.17"
    assert r["hpp_lengkap"] is True
    assert r["item_tanpa_hpp"] == 0
    assert r["transaksi_tanpa_hpp"] == 0

    grafik = data["grafik"]
    assert sum(b["omzet_pos"] for b in grafik) == 160_000
    assert sum(b["omzet_online"] for b in grafik) == 85_000
    assert sum(b["jumlah_transaksi_pos"] for b in grafik) == 2
    assert sum(b["jumlah_transaksi_online"] for b in grafik) == 1

    pos_only = verified.get(f"{GABUNGAN}?{Q}&channel=POS").json()["ringkasan"]
    assert pos_only["total_transaksi"] == 2
    assert pos_only["jumlah_transaksi_online"] == 0
    assert pos_only["omzet"] == 160_000

    online_only = verified.get(f"{GABUNGAN}?{Q}&channel=ONLINE").json()["ringkasan"]
    assert online_only["total_transaksi"] == 3
    assert online_only["jumlah_transaksi_pos"] == 0
    assert online_only["omzet"] == 85_000
    assert online_only["total_hpp"] == 40_000
    assert online_only["laba_kotor"] == 40_000
    assert online_only["margin_persen"] == "50.00"

    qris = verified.get(f"{GABUNGAN}?{Q}&metode_bayar=qris").json()["ringkasan"]
    assert qris["jumlah_transaksi_pos"] == 1
    assert qris["omzet"] == 60_000

    midtrans = verified.get(f"{GABUNGAN}?{Q}&metode_bayar=midtrans").json()["ringkasan"]
    assert midtrans["jumlah_transaksi_online"] == 3
    assert midtrans["jumlah_transaksi_pos"] == 0

    lunas = verified.get(f"{GABUNGAN}?{Q}&status_bayar=lunas").json()["ringkasan"]
    assert lunas["total_transaksi"] == 3
    assert lunas["jumlah_belum_dibayar"] == 0
    assert lunas["jumlah_dibatalkan"] == 0

    cari = verified.get(f"{GABUNGAN}?{Q}&q=POS-TUNAI").json()
    assert cari["count"] == 1
    assert cari["results"][0]["nomor"] == "POS-TUNAI"
    # Data pribadi pembeli tidak dikirim ke laporan.
    assert "nama_lengkap" not in cari["results"][0]
    assert "email" not in cari["results"][0]
    assert "whatsapp" not in cari["results"][0]

    halaman = verified.get(f"{GABUNGAN}?{Q}&per_halaman=2&page=2").json()
    assert halaman["count"] == 5
    assert len(halaman["results"]) == 2
    assert halaman["ringkasan"]["total_transaksi"] == 5

    for salah in (
        f"{GABUNGAN}?{Q}&channel=LAIN",
        f"{GABUNGAN}?{Q}&metode_bayar=dompet",
        f"{GABUNGAN}?{Q}&status_bayar=entah",
        f"{GABUNGAN}?periode=custom&dari={SAMPAI}&sampai={DARI}",
    ):
        assert verified.get(salah).status_code == 400, salah


def test_hpp_snapshot_dan_snapshot_kosong_historis(
    verified, kasir, pelanggan, shift, varian
):
    waktu = _lokal(HARI, 9)
    pos = _pos(
        kasir,
        shift,
        items=[(varian, 2, 100_000, 30_000)],
        dibuat=waktu,
        nomor="POS-SNAPSHOT",
    )
    # Perubahan harga beli varian saat ini tidak boleh mengubah HPP historis.
    varian.harga_beli = 999_000
    varian.save(update_fields=["harga_beli"])
    _online(
        pelanggan,
        status=Pesanan.Status.DIBAYAR,
        items=[(varian, 1, 50_000, 0)],
        dibuat=waktu,
        nomor="MK-TANPA-HPP",
    )
    # Belum dibayar dengan HPP kosong tidak dihitung sebagai kekurangan laporan.
    _online(
        pelanggan,
        status=Pesanan.Status.MENUNGGU,
        items=[(varian, 1, 40_000, 0)],
        dibuat=waktu,
        nomor="MK-BELUM",
    )

    data = verified.get(f"{GABUNGAN}?{Q}").json()
    r = data["ringkasan"]
    assert r["omzet_produk"] == 250_000
    assert r["total_hpp"] == 60_000
    assert r["laba_kotor"] == 190_000
    assert r["margin_persen"] == "76.00"
    assert r["hpp_lengkap"] is False
    assert r["item_tanpa_hpp"] == 1
    assert r["transaksi_tanpa_hpp"] == 1
    assert isinstance(Decimal(r["margin_persen"]), Decimal)

    baris = {b["nomor"]: b for b in data["results"]}
    assert baris["POS-SNAPSHOT"]["hpp_lengkap"] is True
    assert baris["MK-TANPA-HPP"]["hpp_lengkap"] is False
    assert pos.item.get().unit_cost == 30_000


def test_metode_pembayaran_memisahkan_pos_dan_online(
    verified, kasir, pelanggan, shift, varian
):
    waktu = _lokal(HARI, 8)
    _pos(
        kasir,
        shift,
        metode=Pesanan.Metode.TUNAI,
        cash_received=120_000,
        items=[(varian, 1, 100_000, 50_000)],
        dibuat=waktu,
    )
    _pos(
        kasir,
        shift,
        metode=Pesanan.Metode.QRIS,
        items=[(varian, 1, 50_000, 25_000)],
        dibuat=waktu,
    )
    _pos(
        kasir,
        shift,
        metode=Pesanan.Metode.TRANSFER,
        items=[(varian, 1, 40_000, 20_000)],
        dibuat=waktu,
    )
    _pos(
        kasir,
        shift,
        status=Pesanan.Status.MENUNGGU,
        metode=Pesanan.Metode.QRIS,
        items=[(varian, 1, 25_000, 10_000)],
        dibuat=waktu,
    )
    _pos(
        kasir,
        shift,
        status=Pesanan.Status.BATAL,
        metode=Pesanan.Metode.TRANSFER,
        items=[(varian, 1, 10_000, 0)],
        dibuat=waktu,
    )
    _online(
        pelanggan,
        status=Pesanan.Status.DIBAYAR,
        items=[(varian, 1, 80_000, 40_000)],
        metode=Pesanan.Metode.QRIS,
        dibuat=waktu,
    )
    _online(
        pelanggan,
        status=Pesanan.Status.DIBAYAR,
        items=[(varian, 1, 70_000, 35_000)],
        metode=Pesanan.Metode.TRANSFER,
        dibuat=waktu,
    )
    _online(
        pelanggan,
        status=Pesanan.Status.MENUNGGU,
        items=[(varian, 1, 60_000, 0)],
        metode="",
        dibuat=waktu,
    )
    _online(
        pelanggan,
        status=Pesanan.Status.BATAL,
        items=[(varian, 1, 30_000, 0)],
        metode="",
        dibuat=waktu,
    )

    data = verified.get(f"{GABUNGAN}?{Q}").json()
    metode = {m["label"]: m for m in data["metode_pembayaran"]}
    assert set(metode) == {
        "Tunai POS",
        "QRIS POS",
        "Transfer Bank POS",
        "Online (Midtrans)",
    }
    assert metode["Tunai POS"]["jumlah_berhasil"] == 1
    assert metode["Tunai POS"]["total_nominal"] == 100_000
    assert metode["Tunai POS"]["jumlah_belum_dibayar"] == 0
    assert metode["Tunai POS"]["jumlah_dibatalkan"] == 0

    assert metode["QRIS POS"]["jumlah_berhasil"] == 1
    assert metode["QRIS POS"]["total_nominal"] == 50_000
    assert metode["QRIS POS"]["jumlah_belum_dibayar"] == 1
    assert metode["QRIS POS"]["jumlah_dibatalkan"] == 0

    assert metode["Transfer Bank POS"]["jumlah_berhasil"] == 1
    assert metode["Transfer Bank POS"]["total_nominal"] == 40_000
    assert metode["Transfer Bank POS"]["jumlah_dibatalkan"] == 1

    online = metode["Online (Midtrans)"]
    assert online["channel"] == "ONLINE"
    assert online["jumlah_berhasil"] == 2
    assert online["total_nominal"] == 150_000
    assert online["jumlah_belum_dibayar"] == 1
    assert online["jumlah_dibatalkan"] == 1
    assert online["total_nominal"] != 100_000 + 50_000 + 40_000


def test_rekonsiliasi_shift_kas_tunai_dan_online_tidak_masuk(
    verified, kasir, pelanggan, karyawan, shift, varian
):
    waktu = _lokal(HARI, 8)
    _pos(
        kasir,
        shift,
        metode=Pesanan.Metode.TUNAI,
        cash_received=150_000,
        items=[(varian, 1, 120_000, 60_000)],
        dibuat=waktu,
        nomor="POS-CASH",
    )
    _pos(
        kasir,
        shift,
        metode=Pesanan.Metode.QRIS,
        items=[(varian, 1, 80_000, 40_000)],
        dibuat=waktu,
        nomor="POS-QRIS-S",
    )
    _pos(
        kasir,
        shift,
        metode=Pesanan.Metode.TRANSFER,
        items=[(varian, 1, 50_000, 25_000)],
        dibuat=waktu,
        nomor="POS-TF-S",
    )
    _pos(
        kasir,
        shift,
        status=Pesanan.Status.BATAL,
        metode=Pesanan.Metode.QRIS,
        items=[(varian, 1, 999_000, 0)],
        dibuat=waktu,
        nomor="POS-BATAL-S",
    )
    # Transaksi online besar tidak boleh masuk rekonsiliasi shift POS.
    _online(
        pelanggan,
        status=Pesanan.Status.DIBAYAR,
        items=[(varian, 1, 500_000, 250_000)],
        metode=Pesanan.Metode.QRIS,
        dibuat=waktu,
        nomor="MK-ONLINE-SHIFT",
    )
    CashExpense.objects.create(
        shift=shift, amount=30_000, description="plastik", recorded_by=kasir
    )
    CashExpense.objects.create(
        shift=shift, amount=20_000, description="parkir", recorded_by=kasir
    )
    CashShift.objects.filter(pk=shift.pk).update(
        is_open=False,
        counted_cash=560_000,
        closed_at=_lokal(HARI, 17),
        closed_by=kasir,
    )

    data = verified.get(f"{SHIFT}?{Q}").json()
    assert data["count"] == 1
    row = data["results"][0]
    assert row["kasir"] == "Sari"
    assert row["status"] == "tertutup"
    assert row["saldo_awal"] == 500_000
    assert row["jumlah_transaksi"] == 3
    assert row["total_tunai"] == 120_000
    assert row["total_qris"] == 80_000
    assert row["total_transfer"] == 50_000
    assert row["total_penjualan"] == 250_000
    assert row["pengeluaran_kas"] == 50_000
    # Kas seharusnya = kas awal + tunai - pengeluaran (QRIS/transfer bukan uang laci).
    assert row["kas_seharusnya"] == 500_000 + 120_000 - 50_000
    assert row["kas_aktual"] == 560_000
    assert row["selisih"] == 560_000 - 570_000
    assert row["dibuka"] and row["ditutup"]

    detail = verified.get(f"{SHIFT}{shift.pk}/").json()
    assert [t["nomor"] for t in detail["transaksi"]] == [
        "POS-CASH",
        "POS-QRIS-S",
        "POS-TF-S",
    ]
    assert len(detail["pengeluaran"]) == 2
    assert detail["selisih"] == -10_000

    # Shift tertutup tidak bisa diubah atau menerima transaksi baru.
    kasir_client = APIClient()
    kasir_client.force_login(kasir)
    tutup_lagi = kasir_client.post(
        f"/api/v1/kasir/shift/{shift.pk}/tutup/", {"uang_aktual": 1}, format="json"
    )
    assert tutup_lagi.status_code == 409
    ubah = kasir_client.patch(
        f"/api/v1/kasir/shift/{shift.pk}/", {"saldo_awal": 1}, format="json"
    )
    assert ubah.status_code == 409
    transaksi_baru = kasir_client.post(
        "/api/v1/kasir/transaksi/",
        {
            "item": [{"varian_id": varian.pk, "jumlah": 1}],
            "metode_bayar": "qris",
        },
        format="json",
        headers={"Idempotency-Key": "setelah-tutup"},
    )
    assert transaksi_baru.status_code == 409
    assert transaksi_baru.json()["code"] == "SHIFT_TIDAK_AKTIF"
    ulang = verified.get(f"{SHIFT}?{Q}").json()["results"][0]
    assert ulang == row


def test_rekonsiliasi_shift_terbuka_status_dan_filter_tanggal(
    verified, kasir, karyawan, varian
):
    shift = CashShift.objects.create(
        employee=karyawan, holder_name="Sari", opening_cash=100_000, opened_by=kasir
    )
    _pos(
        kasir,
        shift,
        metode=Pesanan.Metode.TUNAI,
        items=[(varian, 1, 50_000, 20_000)],
        dibuat=_lokal(HARI, 9),
    )
    CashShift.objects.filter(pk=shift.pk).update(opened_at=_lokal(HARI, 8))

    row = verified.get(f"{SHIFT}?{Q}&status=terbuka").json()["results"][0]
    assert row["status"] == "terbuka"
    assert row["kas_aktual"] is None
    assert row["selisih"] is None
    assert row["kas_seharusnya"] == 150_000
    assert verified.get(f"{SHIFT}?{Q}&status=tertutup").json()["count"] == 0
    assert (
        verified.get(
            f"{SHIFT}?periode=custom&dari={HARI}&sampai={HARI}&status=terbuka"
        ).json()["count"]
        == 1
    )
    assert (
        verified.get(
            f"{SHIFT}?periode=custom&dari={(HARI - timedelta(days=10)).isoformat()}"
            f"&sampai={(HARI - timedelta(days=5)).isoformat()}"
        ).json()["count"]
        == 0
    )
    assert verified.get(f"{SHIFT}?{Q}&status=salah").status_code == 400


def test_keuangan_memuat_pos_dan_laba_kotor_snapshot(
    verified, kasir, pelanggan, shift, varian
):
    waktu = _lokal(HARI, 10)
    _pos(
        kasir,
        shift,
        items=[(varian, 2, 100_000, 30_000)],
        dibuat=waktu,
    )
    _online(
        pelanggan,
        status=Pesanan.Status.DIBAYAR,
        items=[(varian, 1, 80_000, 20_000)],
        ongkir=10_000,
        dibuat=waktu,
    )
    _online(
        pelanggan,
        status=Pesanan.Status.MENUNGGU,
        items=[(varian, 1, 70_000, 0)],
        dibuat=waktu,
    )

    data = verified.get(f"{KEUANGAN}?{Q}&pecahan=harian").json()
    assert data["penjualan_pos"] == 200_000
    assert data["penjualan_online"] == 90_000
    assert data["penjualan"] == 290_000
    assert data["omzet_produk"] == 280_000
    assert data["total_hpp"] == 80_000
    assert data["laba_kotor"] == 200_000
    assert data["margin_persen"] == "71.43"
    assert data["hpp_lengkap"] is True
    assert data["arus_kas"] is None
    assert sum(b["penjualan_pos"] for b in data["grafik"]) == 200_000
    assert sum(b["penjualan_online"] for b in data["grafik"]) == 90_000


def test_laporan_baru_hanya_admin_2fa(admin, kasir, pelanggan, shift):
    for url in (GABUNGAN, SHIFT, f"{SHIFT}{shift.pk}/"):
        assert APIClient().get(url).status_code == 401, url

        tanpa_2fa = APIClient()
        tanpa_2fa.force_login(admin)
        assert tanpa_2fa.get(url).status_code == 403, url

        for akun in (kasir, pelanggan):
            lain = APIClient()
            lain.force_login(akun)
            assert lain.get(url).status_code == 403, url

    client = APIClient()
    client.force_login(admin)
    session = client.session
    session[ADMIN_2FA_SESSION_KEY] = admin.pk
    session[ADMIN_2FA_AT_SESSION_KEY] = int(time.time())
    session.save()
    for url in (GABUNGAN, SHIFT, f"{SHIFT}{shift.pk}/"):
        assert client.get(url).status_code == 200, url
        for method in ("post", "put", "patch", "delete"):
            assert getattr(client, method)(url, {}, format="json").status_code == 405
    assert client.get(f"{SHIFT}999999/").status_code == 404
