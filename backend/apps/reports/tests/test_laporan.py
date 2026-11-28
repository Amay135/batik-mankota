import time
from datetime import datetime, time as jam, timedelta

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.accounts.permissions import ADMIN_2FA_AT_SESSION_KEY, ADMIN_2FA_SESSION_KEY
from apps.catalog.models import Kategori, Motif, Produk, Varian
from apps.inventory.models import Stock, StockMovement
from apps.inventory.services import add_stock, reserve
from apps.orders.models import ItemPesanan, Pesanan

PASSWORD = "rahasia-kuat-1"
PENJUALAN = "/api/v1/laporan/penjualan/"
TERLARIS = "/api/v1/laporan/produk-terlaris/"
NILAI_STOK = "/api/v1/laporan/nilai-stok/"
MENIPIS = "/api/v1/laporan/stok-menipis/"
_nomor = 0


@pytest.fixture
def admin(db):
    return User.objects.create_user(
        email="admin-laporan@mankota.test",
        password=PASSWORD,
        nama_lengkap="Admin",
        role=User.Role.ADMIN,
        otp_enabled=True,
        otp_secret="JBSWY3DPEHPK3PXP",
    )


@pytest.fixture
def kasir(db):
    return User.objects.create_user(
        email="kasir-laporan@mankota.test",
        password=PASSWORD,
        nama_lengkap="Kasir",
        role=User.Role.KASIR,
    )


@pytest.fixture
def user(db):
    return User.objects.create_user(
        email="user-laporan@mankota.test",
        password=PASSWORD,
        nama_lengkap="Pelanggan",
    )


@pytest.fixture
def kategori(db):
    return Kategori.objects.create(nama="Pria", slug="pria", label_pendek="Pria")


@pytest.fixture
def kategori_lain(db):
    return Kategori.objects.create(nama="Wanita", slug="wanita", label_pendek="Wanita")


@pytest.fixture
def motif(db):
    return Motif.objects.create(nama="Parang", slug="parang")


@pytest.fixture
def produk(db, kategori, motif):
    return Produk.objects.create(
        nama="Kemeja Parang",
        slug="kemeja-parang",
        kategori=kategori,
        teknik="cap",
        motif=motif,
        bentuk="kemeja",
        warna_utama="indigo",
        harga=50_000,
    )


@pytest.fixture
def varian_a(db, produk):
    v = Varian.objects.create(
        produk=produk, warna="indigo", ukuran="L", sku="LAP-A", harga_beli=20_000
    )
    add_stock(v.pk, 10)
    return v


@pytest.fixture
def varian_b(db, produk):
    v = Varian.objects.create(
        produk=produk, warna="soga", ukuran="M", sku="LAP-B", harga_beli=0
    )
    add_stock(v.pk, 3)
    return v


@pytest.fixture
def varian_c(db, produk):
    # Stok 0: sinyal varian membuat baris Stock tanpa mutasi.
    return Varian.objects.create(
        produk=produk, warna="krem", ukuran="S", sku="LAP-C", harga_beli=15_000
    )


def _verified(user):
    client = APIClient()
    client.force_login(user)
    session = client.session
    session[ADMIN_2FA_SESSION_KEY] = user.pk
    session[ADMIN_2FA_AT_SESSION_KEY] = int(time.time())
    session.save()
    return client


def _local(hari, pukul, menit=0):
    return timezone.make_aware(
        datetime.combine(hari, jam(pukul, menit)), timezone.get_current_timezone()
    )


def _pesanan(user, status, total, items=(), dibuat=None):
    global _nomor
    _nomor += 1
    pesanan = Pesanan.objects.create(
        nomor=f"MK-LAP-{_nomor:04d}",
        user=user,
        status=status,
        nama_lengkap="Pelanggan",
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
    if dibuat is not None:
        Pesanan.objects.filter(pk=pesanan.pk).update(dibuat=dibuat)
    for varian, jumlah, harga in items:
        ItemPesanan.objects.create(
            pesanan=pesanan,
            varian=varian,
            nama=varian.produk.nama,
            slug=varian.produk.slug,
            motif=varian.produk.motif.slug,
            bentuk=varian.produk.bentuk,
            warna=varian.warna,
            ukuran=varian.ukuran,
            sku=varian.sku,
            harga=harga,
            jumlah=jumlah,
        )
    return pesanan


def test_penjualan_hanya_status_terjual(admin, user, varian_a, varian_b):
    _pesanan(user, Pesanan.Status.DIBAYAR, 100_000, [(varian_a, 2, 50_000)])
    _pesanan(user, Pesanan.Status.SELESAI, 50_000, [(varian_b, 1, 50_000)])
    _pesanan(user, Pesanan.Status.MENUNGGU, 75_000, [(varian_a, 1, 75_000)])
    _pesanan(user, Pesanan.Status.BATAL, 30_000, [(varian_a, 4, 7_500)])

    data = _verified(admin).get(f"{PENJUALAN}?periode=30-hari").json()

    assert data["omzet"] == 150_000
    assert data["jumlah_transaksi"] == 2
    assert data["rata_rata_transaksi"] == 75_000
    assert data["total_item"] == 3
    assert sum(b["omzet"] for b in data["grafik"]) == 150_000
    assert sum(b["jumlah_transaksi"] for b in data["grafik"]) == 2


def test_penjualan_memakai_batas_hari_jakarta(admin, user):
    hari = timezone.localdate()
    pagi = _pesanan(user, Pesanan.Status.DIBAYAR, 10_000)
    Pesanan.objects.filter(pk=pagi.pk).update(dibuat=_local(hari, 0, 1))
    kemarin = _pesanan(user, Pesanan.Status.DIBAYAR, 20_000)
    Pesanan.objects.filter(pk=kemarin.pk).update(
        dibuat=_local(hari - timedelta(days=1), 23, 59)
    )

    data = _verified(admin).get(f"{PENJUALAN}?periode=hari-ini").json()
    assert data["omzet"] == 10_000
    assert data["jumlah_transaksi"] == 1


def test_penjualan_custom_dan_validasi_rentang(admin, user):
    hari = timezone.localdate()
    dalam = _pesanan(user, Pesanan.Status.DIBAYAR, 10_000)
    Pesanan.objects.filter(pk=dalam.pk).update(
        dibuat=_local(hari - timedelta(days=3), 12)
    )
    luar = _pesanan(user, Pesanan.Status.DIBAYAR, 20_000)
    Pesanan.objects.filter(pk=luar.pk).update(dibuat=_local(hari, 12))

    awal = (hari - timedelta(days=5)).isoformat()
    akhir = (hari - timedelta(days=2)).isoformat()
    data = (
        _verified(admin)
        .get(f"{PENJUALAN}?periode=custom&dari={awal}&sampai={akhir}")
        .json()
    )
    assert data["omzet"] == 10_000
    assert data["dari"] == awal
    assert data["sampai"] == akhir

    client = _verified(admin)
    assert (
        client.get(f"{PENJUALAN}?periode=custom&dari={akhir}&sampai={awal}").status_code
        == 400
    )
    assert client.get(f"{PENJUALAN}?periode=custom&dari={awal}").status_code == 400
    assert client.get(f"{PENJUALAN}?periode=tidak-ada").status_code == 400


def test_produk_terlaris_urut_jumlah_omzet_dan_paginasi(
    admin, user, varian_a, varian_b
):
    _pesanan(user, Pesanan.Status.DIBAYAR, 100_000, [(varian_a, 5, 20_000)])
    _pesanan(user, Pesanan.Status.SELESAI, 120_000, [(varian_b, 2, 60_000)])
    _pesanan(user, Pesanan.Status.BATAL, 1_000_000, [(varian_a, 100, 10_000)])

    client = _verified(admin)
    per_jumlah = client.get(f"{TERLARIS}?periode=30-hari").json()
    assert [b["sku"] for b in per_jumlah["results"]] == ["LAP-A", "LAP-B"]
    assert per_jumlah["count"] == 2
    assert per_jumlah["results"][0]["jumlah_terjual"] == 5
    assert per_jumlah["results"][0]["omzet"] == 100_000
    assert per_jumlah["results"][0]["kontribusi_persen"] == 45
    assert per_jumlah["results"][0]["produk"] == "Kemeja Parang"
    assert per_jumlah["results"][0]["gambar"] is None

    per_omzet = client.get(f"{TERLARIS}?periode=30-hari&urut=omzet").json()
    assert [b["sku"] for b in per_omzet["results"]] == ["LAP-B", "LAP-A"]

    halaman = client.get(f"{TERLARIS}?periode=30-hari&per_halaman=1&page=2").json()
    assert halaman["count"] == 2
    assert len(halaman["results"]) == 1
    assert halaman["results"][0]["sku"] == "LAP-B"


def test_produk_terlaris_filter_kategori(
    admin, user, produk, varian_a, kategori_lain, motif
):
    produk_lain = Produk.objects.create(
        nama="Blus Kawung",
        slug="blus-kawung",
        kategori=kategori_lain,
        teknik="tulis",
        motif=motif,
        bentuk="blus",
        warna_utama="soga",
        harga=80_000,
    )
    varian_lain = Varian.objects.create(
        produk=produk_lain, warna="soga", ukuran="M", sku="LAP-W", harga_beli=40_000
    )
    _pesanan(user, Pesanan.Status.DIBAYAR, 100_000, [(varian_a, 1, 100_000)])
    _pesanan(user, Pesanan.Status.DIBAYAR, 90_000, [(varian_lain, 2, 45_000)])

    data = _verified(admin).get(f"{TERLARIS}?periode=30-hari&kategori=wanita").json()
    assert [b["sku"] for b in data["results"]] == ["LAP-W"]


def test_nilai_stok_fisik_reserved_dan_harga_modal(
    admin, user, varian_a, varian_b, varian_c
):
    reserve([(varian_a.pk, 2)], order_ref="RES-LAP")

    data = _verified(admin).get(NILAI_STOK).json()
    baris = {b["sku"]: b for b in data["results"]}

    assert baris["LAP-A"]["stok_fisik"] == 10
    assert baris["LAP-A"]["stok_terpesan"] == 2
    assert baris["LAP-A"]["stok_tersedia"] == 8
    assert baris["LAP-A"]["harga_beli"] == 20_000
    assert baris["LAP-A"]["nilai_stok"] == 200_000
    # Harga modal 0 tetap tampil apa adanya; tidak diganti harga jual.
    assert baris["LAP-B"]["nilai_stok"] == 0
    assert "LAP-C" not in baris

    assert data["ringkasan"] == {
        "jumlah_sku": 2,
        "total_unit": 13,
        "total_nilai": 200_000,
        "varian_tanpa_harga_modal": 1,
    }

    cari = _verified(admin).get(f"{NILAI_STOK}?q=LAP-B").json()
    assert cari["count"] == 1

    halaman = _verified(admin).get(f"{NILAI_STOK}?per_halaman=1&page=2").json()
    assert halaman["count"] == 2
    assert len(halaman["results"]) == 1


def test_stok_menipis_status_filter_dan_urut(admin, varian_b, varian_c):
    varian_d = Varian.objects.create(
        produk=varian_b.produk,
        warna="hitam",
        ukuran="XL",
        sku="LAP-D",
        harga_beli=10_000,
    )
    add_stock(varian_d.pk, 4)
    reserve([(varian_d.pk, 4)], order_ref="RES-KRITIS")

    client = _verified(admin)
    data = client.get(MENIPIS).json()
    status_per_sku = {b["sku"]: b["status"] for b in data["results"]}
    assert status_per_sku == {
        "LAP-B": "menipis",
        "LAP-C": "habis",
        "LAP-D": "kritis",
    }
    # Urut tersedia terendah: LAP-C dan LAP-D (0) lalu LAP-B (3).
    assert [b["stok_tersedia"] for b in data["results"]] == [0, 0, 3]

    kritis = client.get(f"{MENIPIS}?status=kritis").json()
    assert [b["sku"] for b in kritis["results"]] == ["LAP-D"]
    assert kritis["results"][0]["stok_fisik"] == 4
    assert kritis["results"][0]["stok_terpesan"] == 4

    cari = client.get(f"{MENIPIS}?q=LAP-C").json()
    assert [b["sku"] for b in cari["results"]] == ["LAP-C"]

    halaman = client.get(f"{MENIPIS}?per_halaman=1&page=2").json()
    assert halaman["count"] == 3
    assert len(halaman["results"]) == 1


def test_laporan_read_only(admin, user, varian_a, varian_b):
    _pesanan(user, Pesanan.Status.DIBAYAR, 100_000, [(varian_a, 1, 100_000)])
    sebelum = (
        Pesanan.objects.count(),
        ItemPesanan.objects.count(),
        StockMovement.objects.count(),
        list(Stock.objects.values_list("variant_id", "qty_on_hand", "qty_reserved")),
    )

    client = _verified(admin)
    for url in (PENJUALAN, TERLARIS, NILAI_STOK, MENIPIS):
        assert client.get(url).status_code == 200
        for method in ("post", "put", "patch", "delete"):
            assert getattr(client, method)(url, {}, format="json").status_code == 405

    sesudah = (
        Pesanan.objects.count(),
        ItemPesanan.objects.count(),
        StockMovement.objects.count(),
        list(Stock.objects.values_list("variant_id", "qty_on_hand", "qty_reserved")),
    )
    assert sesudah == sebelum


def test_laporan_hanya_admin_dengan_2fa(admin, kasir, user):
    client = _verified(admin)
    for url in (
        PENJUALAN,
        TERLARIS,
        NILAI_STOK,
        MENIPIS,
        "/api/v1/laporan/penjualan/ekspor/",
    ):
        assert client.get(url).status_code == 200, url

    tanpa_2fa = APIClient()
    tanpa_2fa.force_login(admin)
    for akun in (kasir, user):
        lain = APIClient()
        lain.force_login(akun)
        assert lain.get(PENJUALAN).status_code == 403
    assert tanpa_2fa.get(PENJUALAN).status_code == 403
    assert APIClient().get(PENJUALAN).status_code == 401


def test_ekspor_csv_mengikuti_filter(admin, user, varian_a, varian_b):
    _pesanan(user, Pesanan.Status.DIBAYAR, 100_000, [(varian_a, 2, 50_000)])
    _pesanan(user, Pesanan.Status.BATAL, 90_000, [(varian_b, 3, 30_000)])

    client = _verified(admin)
    penjualan = client.get(f"{PENJUALAN}ekspor/?periode=30-hari")
    assert penjualan.status_code == 200
    assert penjualan["Content-Type"].startswith("text/csv")
    isi = penjualan.content.decode("utf-8-sig")
    assert "Tanggal,Omzet,Jumlah Transaksi" in isi
    assert "100000" in isi

    terlaris = client.get(f"{TERLARIS}ekspor/?periode=30-hari").content.decode(
        "utf-8-sig"
    )
    assert "LAP-A" in terlaris
    assert "LAP-B" not in terlaris

    nilai = client.get(f"{NILAI_STOK}ekspor/").content.decode("utf-8-sig")
    assert "LAP-A" in nilai
    assert "200000" in nilai

    menipis = client.get(f"{MENIPIS}ekspor/").content.decode("utf-8-sig")
    assert "LAP-B" in menipis
    assert "menipis" in menipis

    assert client.get("/api/v1/laporan/tidak-ada/ekspor/").status_code == 404
